#!/usr/bin/env python3
"""Brag Studio 4-gate safety, fact-grounding, and self-watch verifier (SDT-GEN-004, R25).

Gates:
  1. authorship_gate  - Refuses forks, anonymous repos, private repos, or non-Sudeeparyan owners.
  2. privacy_gate     - Runs `node scripts/privacy-scan.mjs` on scripts, storyboard, captions & metadata.
  3. fact_gate        - Verifies every claimed metric, language, star, fork, and file against repos.json.
  4. self_watch_gate  - Extracts 4 keyframe PNGs via ffmpeg, verifies dimensions, duration (18..24s),
                        non-blank luma variance & Shannon entropy, WebP poster cap (<=120 KB), and
                        writes `self-watch-report.json` with `owner_approved: false` until approved.

Standard library + ffmpeg/ffprobe + node only (zero third-party Python dependencies).
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REPOS_JSON = REPO_ROOT / "packages" / "world-data" / "repos" / "repos.json"
DEFAULT_PRIVACY_SCAN = REPO_ROOT / "scripts" / "privacy-scan.mjs"
DEFAULT_OWNER = "Sudeeparyan"

ALLOWED_LICENCES: frozenset[str] = frozenset(
    {"CC0", "CC BY 4.0", "MIT", "Apache-2.0", "OFL-1.1", "own-work"}
)

MIN_DURATION_S = 18.0
MAX_DURATION_S = 24.0
MAX_POSTER_BYTES = 122_880  # 120 KiB (trailer-manifest.schema.json)
MIN_KEYFRAME_LUMA_STD = 8.0
MIN_KEYFRAME_LUMA_VAR = MIN_KEYFRAME_LUMA_STD * MIN_KEYFRAME_LUMA_STD
MIN_KEYFRAME_ENTROPY_BITS = 1.0
KEYFRAME_FRACTIONS: tuple[float, float, float, float] = (0.10, 0.35, 0.65, 0.90)

_REPO_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_GITHUB_URL_RE = re.compile(
    r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)

# Known programming/markup languages for detecting ungrounded language claims in prose.
_KNOWN_LANG_VOCAB: frozenset[str] = frozenset(
    {
        "python",
        "typescript",
        "javascript",
        "rust",
        "go",
        "golang",
        "java",
        "kotlin",
        "swift",
        "ruby",
        "php",
        "c",
        "c++",
        "cpp",
        "c#",
        "csharp",
        "dart",
        "scala",
        "elixir",
        "haskell",
        "zig",
        "lua",
        "perl",
        "r",
        "matlab",
        "shell",
        "bash",
        "powershell",
        "html",
        "css",
        "scss",
        "sass",
        "vue",
        "svelte",
        "dockerfile",
        "hcl",
        "terraform",
        "solidity",
        "assembly",
        "fortran",
        "clojure",
        "erlang",
        "ocaml",
        "julia",
        "groovy",
        "objective-c",
        "batchfile",
        "jupyter notebook",
        "cuda",
        "glsl",
        "wgsl",
        "sql",
    }
)

_LANG_ALIASES: dict[str, str] = {
    "golang": "go",
    "cpp": "c++",
    "csharp": "c#",
    "bash": "shell",
}


@dataclass
class GateResult:
    """Structured outcome of a single Brag Studio gate."""

    gate: str
    passed: bool
    reasons: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "gate": self.gate,
            "passed": self.passed,
            "reasons": list(self.reasons),
            "details": dict(self.details),
        }


def expected_owner_login(override: str | None = None) -> str:
    if override is not None:
        return override.strip()
    return (os.environ.get("SDT_OWNER_LOGIN") or DEFAULT_OWNER).strip()


def to_posix_relative(path: Path, base: Path | None = None) -> str:
    """Return a repo- or base-relative POSIX path without leaking local home/drive paths."""
    resolved = path.resolve()
    for anchor in ([base.resolve()] if base is not None else []) + [REPO_ROOT.resolve()]:
        try:
            return resolved.relative_to(anchor).as_posix()
        except ValueError:
            continue
    return resolved.name


def load_repos_catalog(repos_json: Path | None = None) -> dict[str, Any]:
    path = Path(repos_json) if repos_json is not None else DEFAULT_REPOS_JSON
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or not isinstance(data.get("repos"), list):
        raise ValueError(f"Invalid repos catalog format: {path.name}")
    return data


def normalize_repo_query(raw: str) -> tuple[str | None, str]:
    """Parse '<repo>', '<owner>/<repo>', or 'https://github.com/<owner>/<repo>'."""
    text = raw.strip()
    m = _GITHUB_URL_RE.match(text)
    if m:
        return m.group(1), m.group(2)
    text = text.removesuffix(".git").strip("/")
    if "/" in text:
        parts = text.split("/", 1)
        return parts[0].strip(), parts[1].strip()
    return None, text


def find_repo_entry(
    repo_name: str,
    repos_json: Path | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Look up a repository entry in repos.json. Returns (entry, catalog_owner)."""
    catalog = load_repos_catalog(repos_json)
    catalog_owner = catalog.get("owner")
    req_owner, bare_name = normalize_repo_query(repo_name)
    for entry in catalog["repos"]:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "")
        if name.lower() == bare_name.lower():
            if req_owner is not None:
                entry_with_owner = dict(entry)
                if "owner" not in entry_with_owner:
                    url_owner = _owner_from_url(entry.get("url"))
                    entry_with_owner["owner"] = (
                        req_owner if url_owner is None or req_owner.lower() != url_owner.lower() else url_owner
                    )
                return entry_with_owner, catalog_owner
            return entry, catalog_owner
    return None, catalog_owner


def _owner_from_url(url: Any) -> str | None:
    if not isinstance(url, str):
        return None
    m = _GITHUB_URL_RE.match(url.strip())
    return m.group(1) if m else None


def resolve_entry_owner(
    entry: dict[str, Any],
    catalog_owner: str | None = None,
) -> str | None:
    """Extract the repository owner login from an entry without guessing on anonymous records."""
    raw_owner = entry.get("owner")
    if isinstance(raw_owner, str) and raw_owner.strip():
        return raw_owner.strip()
    if isinstance(raw_owner, dict):
        login = raw_owner.get("login")
        if isinstance(login, str) and login.strip():
            return login.strip()

    full_name = entry.get("full_name")
    if isinstance(full_name, str) and "/" in full_name:
        candidate = full_name.split("/", 1)[0].strip()
        if candidate:
            return candidate

    url_owner = _owner_from_url(entry.get("url"))
    if url_owner:
        return url_owner

    if catalog_owner and entry.get("url"):
        return catalog_owner.strip()
    return None


# ---------------------------------------------------------------------------
# Gate 1: Authorship & Visibility Gate (R25)
# ---------------------------------------------------------------------------


def authorship_gate(
    entry: dict[str, Any] | None,
    *,
    expected_owner: str | None = None,
    catalog_owner: str | None = None,
) -> GateResult:
    """Gate 1: Refuse forks, anonymous repos, private repos, or non-Sudeeparyan repos."""
    owner_target = expected_owner_login(expected_owner)
    reasons: list[str] = []

    if not isinstance(entry, dict) or not entry:
        return GateResult(
            gate="authorship_gate",
            passed=False,
            reasons=["Refused: anonymous or missing repository entry."],
            details={"expected_owner": owner_target},
        )

    name = entry.get("name")
    if not isinstance(name, str) or not name.strip() or not _REPO_NAME_RE.match(name.strip()):
        reasons.append("Refused: anonymous repository (missing or invalid repo name).")

    # Fork checks (handles repos.json schema + GitHub API schema)
    is_fork = (
        entry.get("fork") is True
        or entry.get("isFork") is True
        or str(entry.get("kind") or "").strip().lower() == "fork"
        or bool(entry.get("upstream"))
    )
    if is_fork:
        upstream = entry.get("upstream")
        suffix = f" (upstream: {upstream})" if upstream else ""
        reasons.append(f"Refused: repository is a fork{suffix}; Brag Studio only covers original repos (R25).")

    # Visibility / private checks
    visibility = str(entry.get("visibility") or "").strip().lower()
    is_private = (
        entry.get("private") is True
        or entry.get("isPrivate") is True
        or (visibility != "public")
    )
    if is_private:
        vis_label = visibility or ("private" if (entry.get("private") or entry.get("isPrivate")) else "unspecified")
        reasons.append(
            f"Refused: repository visibility is '{vis_label}'; Brag Studio requires public repos only (R25)."
        )

    # URL & owner checks
    url = entry.get("url")
    url_owner = _owner_from_url(url)
    resolved_owner = resolve_entry_owner(entry, catalog_owner=catalog_owner)

    if not url or not isinstance(url, str) or not _GITHUB_URL_RE.match(url.strip()):
        reasons.append("Refused: anonymous repository (missing valid public GitHub URL).")

    if not resolved_owner:
        reasons.append("Refused: anonymous repository (missing owner login).")
    elif resolved_owner.lower() != owner_target.lower():
        reasons.append(
            f"Refused: repository owner is '{resolved_owner}', not '{owner_target}' (R25)."
        )

    if url_owner and url_owner.lower() != owner_target.lower():
        msg = f"Refused: repository URL owner is '{url_owner}', not '{owner_target}' (R25)."
        if msg not in reasons:
            reasons.append(msg)

    return GateResult(
        gate="authorship_gate",
        passed=len(reasons) == 0,
        reasons=reasons,
        details={
            "repo": name if isinstance(name, str) else None,
            "owner": resolved_owner,
            "expected_owner": owner_target,
            "visibility": visibility or None,
            "kind": entry.get("kind"),
            "fork": is_fork,
            "url": url if isinstance(url, str) else None,
        },
    )


# ---------------------------------------------------------------------------
# Gate 2: Privacy Scan Gate (R16 / R21 / R25)
# ---------------------------------------------------------------------------


def _sanitize_scan_line(line: str, target_roots: Sequence[Path]) -> str:
    """Replace local filesystem prefixes in privacy-scan output with relative paths."""
    cleaned = line.strip()
    for root in list(target_roots) + [REPO_ROOT]:
        root_str = str(root.resolve())
        for variant in (root_str, root_str.replace("\\", "/")):
            if variant and variant in cleaned:
                cleaned = cleaned.replace(variant + "\\", "").replace(variant + "/", "").replace(variant, ".")
    # Strip any lingering Windows drive-letter user path prefix
    cleaned = re.sub(r"[A-Za-z]:[\\/](?:Users|Documents and Settings)[\\/][^:\\/\s]+", "<local>", cleaned)
    return cleaned


def privacy_gate(
    targets: Sequence[Path | str],
    *,
    repo_root: Path | None = None,
) -> GateResult:
    """Gate 2: Run `node scripts/privacy-scan.mjs` on scripts, storyboard, captions & metadata."""
    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    scan_script = root / "scripts" / "privacy-scan.mjs"

    if not scan_script.is_file():
        return GateResult(
            gate="privacy_gate",
            passed=False,
            reasons=["Privacy scanner scripts/privacy-scan.mjs not found; failing closed."],
            details={"exit_code": 2},
        )

    node_bin = shutil.which("node")
    if not node_bin:
        return GateResult(
            gate="privacy_gate",
            passed=False,
            reasons=["Node.js runtime not found; cannot execute scripts/privacy-scan.mjs."],
            details={"exit_code": 2},
        )

    resolved_targets: list[Path] = []
    missing: list[str] = []
    for t in targets:
        p = Path(t)
        if p.exists():
            resolved_targets.append(p.resolve())
        else:
            missing.append(p.name)

    if missing:
        return GateResult(
            gate="privacy_gate",
            passed=False,
            reasons=[f"Privacy scan target missing: {', '.join(missing)}"],
            details={"exit_code": 2, "missing": missing},
        )

    if not resolved_targets:
        return GateResult(
            gate="privacy_gate",
            passed=False,
            reasons=["No targets supplied to privacy_gate; failing closed."],
            details={"exit_code": 2},
        )

    cmd = [node_bin, str(scan_script), *[str(p) for p in resolved_targets]]
    proc = subprocess.run(
        cmd,
        cwd=str(root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    combined = [ln for ln in (proc.stdout + "\n" + proc.stderr).splitlines() if ln.strip()]
    sanitized = [_sanitize_scan_line(ln, resolved_targets) for ln in combined]

    if proc.returncode == 0:
        return GateResult(
            gate="privacy_gate",
            passed=True,
            reasons=[],
            details={
                "exit_code": 0,
                "targets_scanned": [to_posix_relative(p) for p in resolved_targets],
                "summary": sanitized[-1] if sanitized else "PASS",
            },
        )

    finding_lines = [
        ln for ln in sanitized if not ln.startswith("privacy-scan:")
    ] or sanitized
    reasons = [
        f"privacy-scan failed (exit {proc.returncode}): {ln}" for ln in finding_lines[:20]
    ]
    return GateResult(
        gate="privacy_gate",
        passed=False,
        reasons=reasons,
        details={
            "exit_code": proc.returncode,
            "targets_scanned": [to_posix_relative(p) for p in resolved_targets],
            "finding_count": len(finding_lines),
            "findings": finding_lines[:50],
        },
    )


# ---------------------------------------------------------------------------
# Gate 3: Fact-Grounding Gate (R19)
# ---------------------------------------------------------------------------


def _parse_int_str(raw: str) -> int:
    return int(raw.replace(",", "").strip())


def _canonical_lang(lang: str) -> str:
    low = lang.strip().lower()
    return _LANG_ALIASES.get(low, low)


def _known_languages_for_entry(entry: dict[str, Any]) -> set[str]:
    langs: set[str] = set()
    primary = entry.get("language")
    if isinstance(primary, str) and primary.strip():
        langs.add(_canonical_lang(primary))
    lang_map = entry.get("languages")
    if isinstance(lang_map, dict):
        for k in lang_map:
            if isinstance(k, str) and k.strip():
                langs.add(_canonical_lang(k))
    return langs


def validate_credits(credits: Sequence[dict[str, Any]] | None) -> list[str]:
    """Verify licence manifest entries conform to allowed licences (R19, doc 14 §5.4)."""
    if credits is None:
        return []
    errors: list[str] = []
    if not isinstance(credits, Sequence) or isinstance(credits, (str, bytes)):
        return ["Credits manifest must be a list of credit entries."]
    for idx, item in enumerate(credits):
        if not isinstance(item, dict):
            errors.append(f"Credit entry #{idx} is not an object.")
            continue
        lic = item.get("licence")
        if lic not in ALLOWED_LICENCES:
            errors.append(
                f"Credit entry #{idx} ({item.get('what', 'unknown')}) has disallowed licence '{lic}'."
            )
        if not item.get("what") or not item.get("author"):
            errors.append(f"Credit entry #{idx} is missing required 'what' or 'author' field.")
    return errors


def fact_gate(
    entry: dict[str, Any],
    *,
    storyboard: dict[str, Any] | None = None,
    narration: str = "",
    captions: str = "",
    share_copy: str = "",
    metadata: dict[str, Any] | None = None,
    credits: Sequence[dict[str, Any]] | None = None,
) -> GateResult:
    """Gate 3: Verify all claimed metrics, languages, stars, forks, and files match repos.json."""
    reasons: list[str] = []
    checks_run: list[str] = []

    expected_name = str(entry.get("name") or "")
    expected_stars = int(entry.get("stars", 0))
    expected_forks = int(entry.get("forks", 0))
    expected_primary_lang = entry.get("language")
    expected_lang_map = entry.get("languages") if isinstance(entry.get("languages"), dict) else {}
    known_langs = _known_languages_for_entry(entry)
    tree = entry.get("tree") if isinstance(entry.get("tree"), dict) else {}
    expected_key_files = [str(f) for f in (tree.get("key_files") or [])]
    expected_key_files_low = {f.lower() for f in expected_key_files}
    expected_dirs = [str(d) for d in (tree.get("dirs") or [])]
    expected_dirs_low = {d.lower() for d in expected_dirs}
    grounded_corpus = " ".join(
        str(x) for x in (entry.get("description") or "", entry.get("readme_excerpt") or "")
    ).lower()

    # 1. Structured claims check (storyboard + metadata)
    structured_sources: list[tuple[str, dict[str, Any]]] = []
    if isinstance(storyboard, dict):
        structured_sources.append(("storyboard", storyboard))
        if isinstance(storyboard.get("claims"), dict):
            structured_sources.append(("storyboard.claims", storyboard["claims"]))
    if isinstance(metadata, dict):
        structured_sources.append(("metadata", metadata))
        if isinstance(metadata.get("claims"), dict):
            structured_sources.append(("metadata.claims", metadata["claims"]))

    for src_name, obj in structured_sources:
        checks_run.append(f"structured:{src_name}")
        if "repo" in obj and obj["repo"] is not None:
            if str(obj["repo"]).lower() != expected_name.lower():
                reasons.append(
                    f"{src_name}.repo '{obj['repo']}' does not match repos.json '{expected_name}'."
                )
        if "name" in obj and obj["name"] is not None:
            if str(obj["name"]).lower() != expected_name.lower():
                reasons.append(
                    f"{src_name}.name '{obj['name']}' does not match repos.json '{expected_name}'."
                )
        if "stars" in obj and obj["stars"] is not None:
            if int(obj["stars"]) != expected_stars:
                reasons.append(
                    f"{src_name}.stars={obj['stars']} does not match repos.json stars={expected_stars}."
                )
        if "forks" in obj and obj["forks"] is not None:
            if int(obj["forks"]) != expected_forks:
                reasons.append(
                    f"{src_name}.forks={obj['forks']} does not match repos.json forks={expected_forks}."
                )
        if "language" in obj and obj["language"] is not None:
            claimed_lang = str(obj["language"])
            if expected_primary_lang is None or _canonical_lang(claimed_lang) != _canonical_lang(
                str(expected_primary_lang)
            ):
                reasons.append(
                    f"{src_name}.language '{claimed_lang}' does not match repos.json language '{expected_primary_lang}'."
                )
        if "languages" in obj and obj["languages"] is not None:
            langs_obj = obj["languages"]
            if isinstance(langs_obj, dict):
                for lang_k, byte_v in langs_obj.items():
                    if _canonical_lang(str(lang_k)) not in known_langs:
                        reasons.append(
                            f"{src_name}.languages contains ungrounded language '{lang_k}'."
                        )
                    elif lang_k in expected_lang_map and int(byte_v) != int(expected_lang_map[lang_k]):
                        reasons.append(
                            f"{src_name}.languages['{lang_k}']={byte_v} != repos.json {expected_lang_map[lang_k]}."
                        )
            elif isinstance(langs_obj, list):
                for lang_item in langs_obj:
                    lang_label = (
                        lang_item.get("name") if isinstance(lang_item, dict) else str(lang_item)
                    )
                    if lang_label and _canonical_lang(str(lang_label)) not in known_langs:
                        reasons.append(
                            f"{src_name}.languages contains ungrounded language '{lang_label}'."
                        )
                    if isinstance(lang_item, dict) and "bytes" in lang_item and lang_label in expected_lang_map:
                        if int(lang_item["bytes"]) != int(expected_lang_map[lang_label]):
                            reasons.append(
                                f"{src_name}.languages['{lang_label}'].bytes={lang_item['bytes']} "
                                f"!= repos.json {expected_lang_map[lang_label]}."
                            )
        for file_key in ("key_files", "files"):
            if file_key in obj and isinstance(obj[file_key], list):
                for claimed_file in obj[file_key]:
                    if str(claimed_file).lower() not in expected_key_files_low:
                        reasons.append(
                            f"{src_name}.{file_key} claims '{claimed_file}' which is not in repos.json tree.key_files."
                        )
        if "dirs" in obj and isinstance(obj["dirs"], list):
            for claimed_dir in obj["dirs"]:
                if str(claimed_dir).lower() not in expected_dirs_low:
                    reasons.append(
                        f"{src_name}.dirs claims '{claimed_dir}' which is not in repos.json tree.dirs."
                    )
        if "url" in obj and obj["url"] is not None:
            if str(obj["url"]).rstrip("/") != str(entry.get("url") or "").rstrip("/"):
                reasons.append(
                    f"{src_name}.url '{obj['url']}' does not match repos.json url '{entry.get('url')}'."
                )
        if "homepage" in obj and obj["homepage"] is not None:
            if str(obj["homepage"]).rstrip("/") != str(entry.get("homepage") or "").rstrip("/"):
                reasons.append(
                    f"{src_name}.homepage '{obj['homepage']}' does not match repos.json homepage '{entry.get('homepage')}'."
                )

    # 2. Free-text verification across narration, captions, share_copy, and storyboard scene text
    scene_texts: list[str] = []
    if isinstance(storyboard, dict):
        for scene in storyboard.get("scenes") or []:
            if isinstance(scene, dict):
                for fld in ("title", "headline", "subtitle", "body", "footer"):
                    val = scene.get(fld)
                    if isinstance(val, str):
                        scene_texts.append(val)
                for line in scene.get("lines") or []:
                    if isinstance(line, str):
                        scene_texts.append(line)

    text_blocks = [
        ("narration", narration or ""),
        ("captions", captions or ""),
        ("share_copy", share_copy or ""),
        ("storyboard_scenes", "\n".join(scene_texts)),
    ]

    for label, text in text_blocks:
        if not text.strip():
            continue
        checks_run.append(f"text:{label}")

        # 2a. Star count claims ("500 stars", "stars: 42", "1.2k stars")
        for m in re.finditer(r"\b(\d[\d,]*)\s*\+?\s*stars?\b", text, re.IGNORECASE):
            val = _parse_int_str(m.group(1))
            if val != expected_stars:
                reasons.append(
                    f"Fabricated star count in {label}: claimed {val} stars, repos.json has {expected_stars}."
                )
        for m in re.finditer(r"\bstars?\s*[:=]\s*(\d[\d,]*)\b", text, re.IGNORECASE):
            val = _parse_int_str(m.group(1))
            if val != expected_stars:
                reasons.append(
                    f"Fabricated star count in {label}: claimed stars={val}, repos.json has {expected_stars}."
                )
        for m in re.finditer(r"\b(\d+(?:\.\d+)?)\s*([kKmM])\+?\s*stars?\b", text):
            mult = 1_000 if m.group(2).lower() == "k" else 1_000_000
            approx = int(float(m.group(1)) * mult)
            if approx != expected_stars:
                reasons.append(
                    f"Fabricated scaled star count in {label}: claimed '{m.group(0)}', repos.json has {expected_stars}."
                )

        # 2b. Fork count claims
        for m in re.finditer(r"\b(\d[\d,]*)\s*\+?\s*forks?\b", text, re.IGNORECASE):
            val = _parse_int_str(m.group(1))
            if val != expected_forks:
                reasons.append(
                    f"Fabricated fork count in {label}: claimed {val} forks, repos.json has {expected_forks}."
                )
        for m in re.finditer(r"\bforks?\s*[:=]\s*(\d[\d,]*)\b", text, re.IGNORECASE):
            val = _parse_int_str(m.group(1))
            if val != expected_forks:
                reasons.append(
                    f"Fabricated fork count in {label}: claimed forks={val}, repos.json has {expected_forks}."
                )

        # 2c. Language count claims
        for m in re.finditer(r"\b(\d[\d,]*)\s+languages?\b", text, re.IGNORECASE):
            val = _parse_int_str(m.group(1))
            if val != len(expected_lang_map):
                reasons.append(
                    f"Fabricated language count in {label}: claimed {val}, repos.json has {len(expected_lang_map)}."
                )

        # 2d. Key-file and directory count claims
        for m in re.finditer(r"\b(\d[\d,]*)\s+key\s+files?\b", text, re.IGNORECASE):
            val = _parse_int_str(m.group(1))
            if val != len(expected_key_files):
                reasons.append(
                    f"Fabricated key file count in {label}: claimed {val}, repos.json has {len(expected_key_files)}."
                )
        for m in re.finditer(r"\b(\d[\d,]*)\s+(?:top-level\s+)?(?:dirs|directories)\b", text, re.IGNORECASE):
            val = _parse_int_str(m.group(1))
            if val != len(expected_dirs):
                reasons.append(
                    f"Fabricated directory count in {label}: claimed {val}, repos.json has {len(expected_dirs)}."
                )

        # 2e. Explicit programming language claims ("built in Rust", "primary language: Go", "written with C++")
        for m in re.finditer(
            r"\b(?:built|written|coded|implemented|powered)\s+(?:in|with|using)\s+([A-Za-z][A-Za-z0-9+#.-]{0,24})\b",
            text,
            re.IGNORECASE,
        ):
            raw_lang = m.group(1).rstrip(".,;:")
            canon = _canonical_lang(raw_lang)
            if canon in _KNOWN_LANG_VOCAB and canon not in known_langs and raw_lang.lower() not in grounded_corpus:
                reasons.append(
                    f"Ungrounded language claim in {label}: '{raw_lang}' is not in repos.json languages {sorted(expected_lang_map.keys())}."
                )
        for m in re.finditer(
            r"\bprimary\s+language\s*[:=-]\s*([A-Za-z][A-Za-z0-9+#.-]{0,24})\b",
            text,
            re.IGNORECASE,
        ):
            raw_lang = m.group(1).rstrip(".,;:")
            canon = _canonical_lang(raw_lang)
            if expected_primary_lang is None or canon != _canonical_lang(str(expected_primary_lang)):
                reasons.append(
                    f"Primary language mismatch in {label}: claimed '{raw_lang}', repos.json has '{expected_primary_lang}'."
                )

        # 2f. Explicit key-file claims ("key file: foo.rs", "file `bar.py`")
        for m in re.finditer(
            r"\b(?:key\s+file|source\s+file|entry\s*point)\s*[:=]\s*`?([A-Za-z0-9_.-]+\.[A-Za-z0-9]{1,8})`?",
            text,
            re.IGNORECASE,
        ):
            fname = m.group(1)
            if fname.lower() not in expected_key_files_low and fname.lower() not in grounded_corpus:
                reasons.append(
                    f"Ungrounded file claim in {label}: '{fname}' is not in repos.json tree.key_files."
                )

    # 3. Licence manifest check (if credits supplied)
    licence_errors = validate_credits(credits)
    reasons.extend(licence_errors)

    # Deduplicate reasons while preserving order
    dedup_reasons = list(dict.fromkeys(reasons))

    return GateResult(
        gate="fact_gate",
        passed=len(dedup_reasons) == 0,
        reasons=dedup_reasons,
        details={
            "repo": expected_name,
            "checks_run": checks_run,
            "expected_stars": expected_stars,
            "expected_forks": expected_forks,
            "expected_language": expected_primary_lang,
            "expected_languages": sorted(expected_lang_map.keys()),
            "expected_key_files_count": len(expected_key_files),
            "expected_dirs_count": len(expected_dirs),
            "licences_ok": len(licence_errors) == 0,
        },
    )


# ---------------------------------------------------------------------------
# Gate 4: Self-Watch & Media Verification Gate (R25, doc 14 §5.4)
# ---------------------------------------------------------------------------


def _ffprobe_json(media_path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe not found on PATH.")
    proc = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(media_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {media_path.name}: {proc.stderr.strip()[:200]}")
    return json.loads(proc.stdout)


def _parse_fps(rate_str: str | None) -> float:
    if not rate_str:
        return 0.0
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        d = float(den)
        return float(num) / d if d > 0 else 0.0
    return float(rate_str)


def _analyze_png_luma(png_path: Path) -> dict[str, Any]:
    """Decode PNG to 8-bit grayscale via ffmpeg and compute dimensions, luma variance, and Shannon entropy."""
    probe = _ffprobe_json(png_path)
    streams = [s for s in probe.get("streams", []) if s.get("codec_type") == "video"]
    if not streams:
        raise RuntimeError(f"Keyframe {png_path.name} has no image stream.")
    width = int(streams[0].get("width", 0))
    height = int(streams[0].get("height", 0))
    if width <= 0 or height <= 0:
        raise RuntimeError(f"Keyframe {png_path.name} has invalid dimensions {width}x{height}.")

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found on PATH.")

    proc = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(png_path),
            "-f",
            "rawvideo",
            "-pix_fmt",
            "gray",
            "-",
        ],
        capture_output=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Failed decoding grayscale luma for {png_path.name}.")

    raw = proc.stdout
    n = len(raw)
    if n == 0:
        raise RuntimeError(f"Empty pixel buffer for {png_path.name}.")

    hist = [0] * 256
    for byte_val in raw:
        hist[byte_val] += 1

    mean = sum(val * count for val, count in enumerate(hist)) / n
    variance = sum(((val - mean) ** 2) * count for val, count in enumerate(hist)) / n
    std = math.sqrt(variance)

    entropy = 0.0
    for count in hist:
        if count > 0:
            p = count / n
            entropy -= p * math.log2(p)

    return {
        "width": width,
        "height": height,
        "mean_luma": round(mean, 3),
        "luma_variance": round(variance, 3),
        "luma_std": round(std, 3),
        "entropy_bits": round(entropy, 3),
    }


def self_watch_gate(
    video_path: Path | str,
    *,
    out_dir: Path | str | None = None,
    repo: str = "",
    poster_path: Path | str | None = None,
    expected_width: int | None = None,
    expected_height: int | None = None,
    expected_format: str = "landscape",
    prior_gates: dict[str, GateResult] | None = None,
    credits: Sequence[dict[str, Any]] | None = None,
    write_report: bool = True,
) -> GateResult:
    """Gate 4: Extract 4 keyframe PNGs via ffmpeg, verify dimensions/entropy/duration, emit self-watch-report.json."""
    vid = Path(video_path)
    target_dir = Path(out_dir) if out_dir is not None else vid.parent
    target_dir.mkdir(parents=True, exist_ok=True)
    keyframes_dir = target_dir / "keyframes"
    keyframes_dir.mkdir(parents=True, exist_ok=True)

    reasons: list[str] = []
    keyframes_info: list[dict[str, Any]] = []
    width = 0
    height = 0
    fps = 0.0
    frame_count = 0
    duration_s = 0.0

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        reasons.append("ffmpeg not found on PATH; cannot run self_watch_gate.")
    if not vid.is_file() or vid.stat().st_size == 0:
        reasons.append(f"Rendered video missing or empty: {vid.name}")

    if not reasons:
        try:
            probe = _ffprobe_json(vid)
            vstreams = [s for s in probe.get("streams", []) if s.get("codec_type") == "video"]
            if not vstreams:
                reasons.append("Video container has no video stream.")
            else:
                vs = vstreams[0]
                width = int(vs.get("width", 0))
                height = int(vs.get("height", 0))
                fps = round(_parse_fps(vs.get("avg_frame_rate") or vs.get("r_frame_rate")), 3)
                fmt_info = probe.get("format") or {}
                raw_dur = fmt_info.get("duration") or vs.get("duration") or "0"
                duration_s = round(float(raw_dur), 3)
                nb_frames = vs.get("nb_frames")
                frame_count = int(nb_frames) if nb_frames and str(nb_frames).isdigit() else int(round(duration_s * fps))

                if width < 360 or height < 360:
                    reasons.append(f"Video dimensions too small: {width}x{height}.")
                if expected_width is not None and width != expected_width:
                    reasons.append(f"Video width {width} != expected {expected_width}.")
                if expected_height is not None and height != expected_height:
                    reasons.append(f"Video height {height} != expected {expected_height}.")
                if not (MIN_DURATION_S <= duration_s <= MAX_DURATION_S):
                    reasons.append(
                        f"Video duration {duration_s}s out of allowed range [{MIN_DURATION_S}s, {MAX_DURATION_S}s]."
                    )
        except Exception as exc:
            reasons.append(f"Video probe failed: {exc}")

    # Extract 4 keyframe PNGs and evaluate luma variance + entropy
    if ffmpeg and vid.is_file() and vid.stat().st_size > 0 and duration_s > 0:
        for idx, frac in enumerate(KEYFRAME_FRACTIONS, start=1):
            ts = round(max(0.2, min(duration_s - 0.2, duration_s * frac)), 3)
            kf_path = keyframes_dir / f"keyframe_{idx:02d}.png"
            proc = subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-ss",
                    f"{ts:.3f}",
                    "-i",
                    str(vid),
                    "-frames:v",
                    "1",
                    str(kf_path),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if proc.returncode != 0 or not kf_path.is_file() or kf_path.stat().st_size == 0:
                reasons.append(f"Failed to extract keyframe {idx} at t={ts}s.")
                continue
            try:
                stats = _analyze_png_luma(kf_path)
            except Exception as exc:
                reasons.append(f"Keyframe {idx} analysis failed: {exc}")
                continue

            dims_ok = stats["width"] == width and stats["height"] == height
            if not dims_ok:
                reasons.append(
                    f"Keyframe {idx} dimensions {stats['width']}x{stats['height']} != video {width}x{height}."
                )

            non_blank = (
                stats["luma_std"] >= MIN_KEYFRAME_LUMA_STD
                and stats["entropy_bits"] >= MIN_KEYFRAME_ENTROPY_BITS
            )
            if not non_blank:
                reasons.append(
                    f"Keyframe {idx} at t={ts}s appears blank/corrupt "
                    f"(luma_std={stats['luma_std']} < {MIN_KEYFRAME_LUMA_STD}, "
                    f"entropy={stats['entropy_bits']} < {MIN_KEYFRAME_ENTROPY_BITS})."
                )

            keyframes_info.append(
                {
                    "index": idx,
                    "timestamp_s": ts,
                    "file": f"keyframes/keyframe_{idx:02d}.png",
                    "width": stats["width"],
                    "height": stats["height"],
                    "mean_luma": stats["mean_luma"],
                    "luma_variance": stats["luma_variance"],
                    "luma_std": stats["luma_std"],
                    "entropy_bits": stats["entropy_bits"],
                    "non_blank": non_blank,
                }
            )

        if len(keyframes_info) < 4:
            reasons.append(f"Expected 4 extracted keyframes, got {len(keyframes_info)}.")

    # Poster check (if present or explicitly supplied)
    poster_file_rel: str | None = None
    poster_bytes = 0
    resolved_poster: Path | None = None
    if poster_path is not None:
        resolved_poster = Path(poster_path)
    elif (target_dir / "poster.webp").exists():
        resolved_poster = target_dir / "poster.webp"

    if resolved_poster is not None:
        poster_file_rel = resolved_poster.name
        if not resolved_poster.is_file() or resolved_poster.stat().st_size == 0:
            reasons.append(f"WebP poster missing or empty: {resolved_poster.name}")
        else:
            poster_bytes = resolved_poster.stat().st_size
            if poster_bytes > MAX_POSTER_BYTES:
                reasons.append(
                    f"WebP poster {poster_bytes} bytes exceeds 120 KB cap ({MAX_POSTER_BYTES} bytes)."
                )
            try:
                p_probe = _ffprobe_json(resolved_poster)
                p_streams = [s for s in p_probe.get("streams", []) if s.get("codec_type") == "video"]
                if not p_streams:
                    reasons.append(f"WebP poster {resolved_poster.name} is not a valid image.")
            except Exception as exc:
                reasons.append(f"WebP poster probe failed: {exc}")

    # Licence check
    licence_errors = validate_credits(credits)
    reasons.extend(licence_errors)
    licences_ok = len(licence_errors) == 0

    self_watch_passed = len(reasons) == 0

    gate_summary: dict[str, bool] = {
        "authorship_gate": prior_gates["authorship_gate"].passed if prior_gates and "authorship_gate" in prior_gates else True,
        "privacy_gate": prior_gates["privacy_gate"].passed if prior_gates and "privacy_gate" in prior_gates else True,
        "fact_gate": prior_gates["fact_gate"].passed if prior_gates and "fact_gate" in prior_gates else True,
        "self_watch_gate": self_watch_passed,
        "licences_ok": licences_ok,
    }
    all_auto_passed = all(gate_summary.values())

    report_payload: dict[str, Any] = {
        "schema": "sdt.brag-self-watch/1",
        "repo": repo,
        "format": expected_format,
        "video_file": vid.name,
        "poster_file": poster_file_rel,
        "poster_bytes": poster_bytes,
        "duration_s": duration_s,
        "width": width,
        "height": height,
        "fps": fps,
        "frame_count": frame_count,
        "keyframes": keyframes_info,
        "gates": gate_summary,
        "all_automated_gates_passed": all_auto_passed,
        "owner_approved": False,
        "status": "waiting_for_owner_approval" if all_auto_passed else "failed",
        "reasons": reasons,
    }

    report_path = target_dir / "self-watch-report.json"
    if write_report:
        report_path.write_text(json.dumps(report_payload, indent=2) + "\n", encoding="utf-8")

    return GateResult(
        gate="self_watch_gate",
        passed=self_watch_passed,
        reasons=reasons,
        details={
            "report_file": report_path.name,
            "duration_s": duration_s,
            "width": width,
            "height": height,
            "fps": fps,
            "frame_count": frame_count,
            "poster_bytes": poster_bytes,
            "keyframes_count": len(keyframes_info),
            "owner_approved": False,
            "all_automated_gates_passed": all_auto_passed,
        },
    )


# ---------------------------------------------------------------------------
# Combined 4-Gate Runner
# ---------------------------------------------------------------------------


def collect_privacy_targets(out_dir: Path) -> list[Path]:
    """Collect text/JSON deliverables in a render output folder for Gate 2 privacy scanning."""
    candidates = [
        "storyboard.json",
        "brag-plan.md",
        "narration.txt",
        "captions.srt",
        "share-copy.txt",
        "credits.json",
        "metadata.json",
    ]
    found = [out_dir / name for name in candidates if (out_dir / name).is_file()]
    return found


def run_all_gates(
    repo_name: str,
    out_dir: Path | str,
    *,
    repos_json: Path | None = None,
    expected_owner: str | None = None,
    preserve_owner_approval: bool = False,
) -> dict[str, Any]:
    """Run all 4 mandatory Brag Studio gates on a rendered output directory."""
    target_dir = Path(out_dir)
    entry, catalog_owner = find_repo_entry(repo_name, repos_json=repos_json)

    # Preserve existing owner_approved flag only when explicitly requested (e.g. publish re-check)
    existing_approved = False
    existing_report_path = target_dir / "self-watch-report.json"
    if preserve_owner_approval and existing_report_path.is_file():
        try:
            prev = json.loads(existing_report_path.read_text(encoding="utf-8"))
            existing_approved = prev.get("owner_approved") is True
        except Exception:
            existing_approved = False

    # Gate 1: Authorship
    g1 = authorship_gate(entry, expected_owner=expected_owner, catalog_owner=catalog_owner)

    # Gate 2: Privacy scan
    privacy_targets = collect_privacy_targets(target_dir)
    g2 = privacy_gate(privacy_targets)

    # Load artifacts for Gate 3
    storyboard = _read_json_optional(target_dir / "storyboard.json")
    metadata = _read_json_optional(target_dir / "metadata.json")
    credits = _read_json_optional(target_dir / "credits.json")
    narration = _read_text_optional(target_dir / "narration.txt")
    captions = _read_text_optional(target_dir / "captions.srt")
    share_copy = _read_text_optional(target_dir / "share-copy.txt")

    if entry is not None:
        g3 = fact_gate(
            entry,
            storyboard=storyboard if isinstance(storyboard, dict) else None,
            narration=narration,
            captions=captions,
            share_copy=share_copy,
            metadata=metadata if isinstance(metadata, dict) else None,
            credits=credits if isinstance(credits, list) else None,
        )
    else:
        g3 = GateResult(
            gate="fact_gate",
            passed=False,
            reasons=[f"Repository '{repo_name}' not found in repos.json; cannot verify facts."],
        )

    # Gate 4: Self-watch
    exp_w = metadata.get("width") if isinstance(metadata, dict) else None
    exp_h = metadata.get("height") if isinstance(metadata, dict) else None
    exp_fmt = str(metadata.get("format") or "landscape") if isinstance(metadata, dict) else "landscape"
    video_name = str(metadata.get("video_file") or "brag.mp4") if isinstance(metadata, dict) else "brag.mp4"
    poster_name = str(metadata.get("poster_file") or "poster.webp") if isinstance(metadata, dict) else "poster.webp"

    g4 = self_watch_gate(
        target_dir / video_name,
        out_dir=target_dir,
        repo=entry["name"] if isinstance(entry, dict) and entry.get("name") else repo_name,
        poster_path=target_dir / poster_name,
        expected_width=int(exp_w) if isinstance(exp_w, int) else None,
        expected_height=int(exp_h) if isinstance(exp_h, int) else None,
        expected_format=exp_fmt,
        prior_gates={"authorship_gate": g1, "privacy_gate": g2, "fact_gate": g3},
        credits=credits if isinstance(credits, list) else None,
        write_report=True,
    )

    # Restore owner_approved if requested AND all 4 automated gates still passed
    all_passed = g1.passed and g2.passed and g3.passed and g4.passed
    if preserve_owner_approval and existing_approved and all_passed and existing_report_path.is_file():
        report_data = json.loads(existing_report_path.read_text(encoding="utf-8"))
        report_data["owner_approved"] = True
        report_data["status"] = "owner_approved"
        existing_report_path.write_text(json.dumps(report_data, indent=2) + "\n", encoding="utf-8")

    return {
        "ok": all_passed,
        "repo": entry["name"] if isinstance(entry, dict) and entry.get("name") else repo_name,
        "gates": {
            "authorship_gate": g1.to_dict(),
            "privacy_gate": g2.to_dict(),
            "fact_gate": g3.to_dict(),
            "self_watch_gate": g4.to_dict(),
        },
        "self_watch_report": "self-watch-report.json",
    }


def _read_json_optional(path: Path) -> Any:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _read_text_optional(path: Path) -> str:
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")
