"""Video Memory Service: Skim/Watch/Deep pipeline, vault writer, queue, Takeout import, timestamped recall (SDT-JRV-011).

Ported and adapted from ``claude-watch`` (MIT, © 2026 Bradley Bonanno & Taoufik) and
``.claude/skills/watch/scripts/{download,report,vault,watch}.py`` for Sudeep-DigitalTwin
(doc 14 §4, AGENTS.md R16/R18/R20/R25).

Privacy invariants (R16, R25):
- Watch notes are written ONLY to ``00-inbox/watched/<slug>-YYYY-MM-DD/`` inside the
  git-ignored owner vault, with ``visibility: "owner"`` (NEVER ``"public"``).
- Frontmatter is validated strictly against the generated ``WatchNote`` Pydantic contract
  (``packages/world-data/generated/py/watch_note.py``, R20) before writing to disk.
- Recall checks ``caller.owner``: owner searches ``owner_index``; visitors search ONLY
  ``public_index`` and NEVER see unpromoted watch notes.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import ipaddress
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Literal, Sequence
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse
from zoneinfo import ZoneInfo

from ..core.budget import DailyLedger
from ..core.owner import VISITOR, Caller
from ..core.settings import REPO_ROOT, Settings
from ..memory.index import query_terms
from ..memory.notes import OWNER
from ..memory.service import Memory, PublicMemory
from ..memory.vault import Vault
from .frames import (
    MAX_DEEP_FRAMES,
    MAX_HERO_FRAMES,
    MAX_WATCH_FRAMES,
    analyse_hook,
    auto_fps_focus,
    compute_pacing,
    detect_scenes,
    extract_scene_change,
    extract_uniform,
    format_duration,
    parse_time,
    probe_video,
    save_hero_webp,
    select_hero_frames,
)
from .transcriber import (
    Transcriber,
    TranscriptResult,
    filter_range,
    format_timestamp,
    format_transcript,
)

Depth = Literal["skim", "watch", "deep"]
WATCHED_INBOX = Path("00-inbox") / "watched"
WATCHED_FILED = Path("03-resources") / "watched"
YTDLP_PIN = "2026.11.23"
SUB_LANGS = "en,en-US,en-GB,en-orig"
VIDEO_EXTS = {".mp4", ".mkv", ".webm", ".mov", ".m4v", ".avi", ".flv", ".wmv"}

_YT_ID_RE = re.compile(
    r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})"
)
_YT_BARE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_TRANSCRIPT_LINE_RE = re.compile(r"^\[(?:(\d{1,2}):)?(\d{2}):(\d{2})\]\s*(.+)$")
_YAML_UNSAFE_START = set("-?:,[]{}#&*!|>'\"%@`")
_YAML_WORDS = {"true", "false", "yes", "no", "on", "off", "null", "~"}
_WATCH_NOTE_MODEL_PATH = REPO_ROOT / "packages" / "world-data" / "generated" / "py" / "watch_note.py"

MediaFetcher = Callable[[str, Path, Depth], dict[str, Any]]


@lru_cache(maxsize=1)
def watch_note_model() -> type[Any]:
    """Load the generated Pydantic ``WatchNote`` contract (R20) without duplicating it."""
    mod_name = "sdt_generated_watch_note"
    if mod_name in sys.modules:
        return sys.modules[mod_name].WatchNote
    spec = importlib.util.spec_from_file_location(mod_name, _WATCH_NOTE_MODEL_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"WatchNote model not found at {_WATCH_NOTE_MODEL_PATH}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod  # required for Pydantic v2 forward-annotation resolution
    spec.loader.exec_module(mod)
    return mod.WatchNote


_URI_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]{1,}:")
_CGNAT_NET = ipaddress.ip_network("100.64.0.0/10")
_BLOCKED_HOSTS = frozenset({
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "ip6-loopback",
    "metadata",
    "metadata.google.internal",
    "metadata.goog",
})
_BLOCKED_HOST_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa")


def _has_uri_scheme(source: str) -> bool:
    return bool(_URI_SCHEME_RE.match((source or "").strip()))


def _parse_ipv4_obfuscated(host: str) -> ipaddress.IPv4Address | None:
    """Detect decimal/hex/octal/shorthand IPv4 literals used in SSRF bypasses."""
    if not host:
        return None
    parts = host.split(".")
    if len(parts) > 4:
        return None
    nums: list[int] = []
    for part in parts:
        if not part:
            return None
        try:
            if part.startswith(("0x", "0X")):
                val = int(part, 16)
            elif part.startswith("0") and len(part) > 1 and all(c in "01234567" for c in part):
                val = int(part, 8)
            elif part.isdigit():
                val = int(part, 10)
            else:
                return None
        except ValueError:
            return None
        if val < 0:
            return None
        nums.append(val)
    if len(nums) == 1:
        ip_int = nums[0]
    elif len(nums) == 2:
        if nums[0] > 0xFF or nums[1] > 0xFFFFFF:
            return None
        ip_int = (nums[0] << 24) | nums[1]
    elif len(nums) == 3:
        if nums[0] > 0xFF or nums[1] > 0xFF or nums[2] > 0xFFFF:
            return None
        ip_int = (nums[0] << 24) | (nums[1] << 16) | nums[2]
    else:
        if any(n > 0xFF for n in nums):
            return None
        ip_int = (nums[0] << 24) | (nums[1] << 16) | (nums[2] << 8) | nums[3]
    if 0 <= ip_int <= 0xFFFFFFFF:
        return ipaddress.IPv4Address(ip_int)
    return None


def _parse_ip_literal(host: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    clean = host.strip("[]").split("%", 1)[0]
    try:
        return ipaddress.ip_address(clean)
    except ValueError:
        return _parse_ipv4_obfuscated(clean)


def _is_blocked_ip(addr: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        if _is_blocked_ip(addr.ipv4_mapped):
            return True
    if (
        addr.is_loopback
        or addr.is_private
        or addr.is_link_local
        or addr.is_unspecified
        or addr.is_multicast
        or addr.is_reserved
        or not addr.is_global
    ):
        return True
    if isinstance(addr, ipaddress.IPv4Address) and addr in _CGNAT_NET:
        return True
    return False


def validate_video_url(url: str) -> str:
    """Validate an external video URL, rejecting non-http(s), embedded creds, and SSRF targets."""
    cleaned = (url or "").strip()
    if not cleaned or cleaned.startswith("-"):
        raise ValueError(f"video URL must be a valid http(s) URL, got {url!r}")
    if any(ord(ch) < 32 or ch.isspace() for ch in cleaned):
        raise ValueError("video URL must not contain whitespace or control characters")
    parsed = urlparse(cleaned)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        raise ValueError(f"unsupported video URL scheme {scheme!r}; only http and https are allowed")
    if parsed.username is not None or parsed.password is not None or "@" in (parsed.netloc or ""):
        raise ValueError("video URL must not contain embedded credentials")
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise ValueError("video URL is missing a valid hostname")
    if host in _BLOCKED_HOSTS or any(host.endswith(suf) for suf in _BLOCKED_HOST_SUFFIXES):
        raise ValueError(f"video URL host {host!r} is blocked (SSRF protection)")
    ip = _parse_ip_literal(host)
    if ip is not None and _is_blocked_ip(ip):
        raise ValueError(f"video URL IP {host!r} is private or non-global (SSRF protection)")
    return cleaned


def is_url(source: str) -> bool:
    try:
        validate_video_url(source)
        return True
    except ValueError:
        return False


def youtube_id(source: str | None) -> str | None:
    if not source:
        return None
    m = _YT_ID_RE.search(source)
    return m.group(1) if m else None


def video_id_for(source: str, info: dict[str, Any] | None = None) -> str:
    """Stable dedupe key matching ``watch-note.schema.json``."""
    info = info or {}
    yid = youtube_id(source) or (
        info.get("id")
        if (str(info.get("extractor") or "").lower() == "youtube" and _YT_BARE_ID_RE.match(str(info.get("id") or "")))
        else None
    )
    if yid:
        return str(yid)
    if is_url(source):
        if info.get("id"):
            ext = re.sub(r"[^a-z0-9]+", "", str(info.get("extractor") or "web").lower()) or "web"
            raw_id = re.sub(r"[^A-Za-z0-9_.:-]+", "_", str(info["id"]))
            return f"{ext}:{raw_id}"
        return "url:" + hashlib.sha256(source.encode("utf-8")).hexdigest()[:12]
    p = Path(source).expanduser()
    if p.is_file():
        h = hashlib.sha256(str(p.stat().st_size).encode("utf-8"))
        with p.open("rb") as fh:
            h.update(fh.read(4 * 1024 * 1024))
        return "local:" + h.hexdigest()[:12]
    return "local:" + hashlib.sha256(str(source).encode("utf-8")).hexdigest()[:12]


def timestamp_url(video_id: str, seconds: int | float, source_url: str = "") -> str:
    """Build a clickable deep link at ``seconds`` (``https://youtu.be/<id>?t=<sec>`` for YouTube)."""
    sec = max(0, int(round(seconds)))
    if _YT_BARE_ID_RE.match(video_id):
        return f"https://youtu.be/{video_id}?t={sec}"
    if is_url(source_url):
        parsed = urlparse(source_url)
        qs = parse_qs(parsed.query, keep_blank_values=True)
        qs["t"] = [str(sec)]
        return urlunparse(parsed._replace(query=urlencode(qs, doseq=True)))
    return f"{video_id}?t={sec}"


def slugify_watch_dir(title: str, day: str) -> str:
    ascii_title = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")[:60].strip("-")
    return f"{slug or 'video'}-{day}"


def _yaml_scalar(value: Any) -> str:
    s = "" if value is None else str(value)
    if (
        not s
        or s[0] in _YAML_UNSAFE_START
        or s[0].isspace()
        or s[-1].isspace()
        or ": " in s
        or " #" in s
        or s.endswith(":")
        or "\n" in s
        or "\r" in s
        or s.lower() in _YAML_WORDS
        or re.fullmatch(r"[-+]?[0-9][0-9_.:]*", s)
    ):
        return json.dumps(s, ensure_ascii=False)
    return s


def _yaml_list(items: Sequence[str]) -> str:
    if not items:
        return "[]"
    return "[" + ", ".join(_yaml_scalar(i) for i in items) + "]"


def _unquote(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        try:
            return str(json.loads(v))
        except json.JSONDecodeError:
            return v[1:-1]
    if len(v) >= 2 and v[0] == "'" and v[-1] == "'":
        return v[1:-1]
    return v


def parse_watch_frontmatter(text_or_path: str | Path) -> tuple[dict[str, Any], list[str], str]:
    """Parse YAML frontmatter keeping ISO dates/timestamps as strings (matching ``WatchNote``)."""
    text = text_or_path.read_text(encoding="utf-8") if isinstance(text_or_path, Path) else str(text_or_path)
    if not text.startswith("---"):
        return {}, [], text
    lines = text.split("\n")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return {}, [], text
    fm_lines = lines[1:end]
    body = "\n".join(lines[end + 1 :])

    try:
        import yaml  # type: ignore[import-untyped]

        class _NoTimestamps(yaml.SafeLoader):
            pass

        _NoTimestamps.yaml_implicit_resolvers = {
            k: [r for r in v if r[0] != "tag:yaml.org,2002:timestamp"]
            for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
        }
        parsed = yaml.load("\n".join(fm_lines), Loader=_NoTimestamps)
        if isinstance(parsed, dict):
            return parsed, fm_lines, body
    except Exception:  # noqa: BLE001 - fallback to flat parser if yaml absent or malformed
        pass

    fields: dict[str, Any] = {}
    for line in fm_lines:
        key, sep, val = line.partition(":")
        if not sep or not key or key.startswith(" "):
            continue
        k, raw = key.strip(), val.strip()
        if raw.startswith("[") and raw.endswith("]"):
            inner = raw[1:-1].strip()
            fields[k] = [_unquote(x) for x in inner.split(",") if x.strip()] if inner else []
        elif k == "duration_s" and raw.isdigit():
            fields[k] = int(raw)
        else:
            fields[k] = _unquote(raw)
    return fields, fm_lines, body


def _render_frontmatter(fm: dict[str, Any]) -> str:
    lines = [
        "---",
        f"title: {_yaml_scalar(fm['title'])}",
        f"type: {fm['type']}",
        f"status: {fm['status']}",
        f"tags: {_yaml_list(fm['tags'])}",
        f"created: {fm['created']}",
        f"updated: {fm['updated']}",
        f"source: {_yaml_scalar(fm['source'])}",
        f"source_url: {_yaml_scalar(fm['source_url'])}",
        f"video_id: {_yaml_scalar(fm['video_id'])}",
        f"channel: {_yaml_scalar(fm['channel'])}",
        f"duration: {_yaml_scalar(fm['duration'])}",
        f"duration_s: {int(fm['duration_s'])}",
        f"watched_at: {fm['watched_at']}",
        f"intent: {_yaml_scalar(fm['intent'])}",
        f"depth: {fm['depth']}",
        f"hero_frames: {_yaml_list(fm['hero_frames'])}",
        f"transcript_source: {_yaml_scalar(fm['transcript_source'])}",
        "---",
    ]
    return "\n".join(lines)


def _set_fm_line(fm_lines: list[str], key: str, value: str) -> list[str]:
    out, replaced = [], False
    for line in fm_lines:
        if line.startswith(f"{key}:"):
            out.append(f"{key}: {value}")
            replaced = True
        else:
            out.append(line)
    if not replaced:
        out.append(f"{key}: {value}")
    return out


def _clean_tags(extra: Sequence[str] = ()) -> list[str]:
    out = ["watched", "video"]
    for t in extra:
        norm = re.sub(r"[^a-z0-9_-]+", "-", str(t).lower()).strip("-")[:40]
        if norm and norm not in out:
            out.append(norm)
    return out[:20]


def _build_tldr(segments: list[dict[str, Any]], *, title: str, intent: str) -> list[str]:
    if not segments:
        return [f"Captured metadata for **{title}** (no transcript available)."]
    # Pick up to 4 representative, distinct moments spread across the transcript.
    count = min(4, len(segments))
    if count == len(segments):
        picked = segments
    else:
        step = max(1, (len(segments) - 1) // max(1, count - 1))
        picked = [segments[min(i * step, len(segments) - 1)] for i in range(count)]
    bullets: list[str] = []
    seen: set[str] = set()
    for seg in picked:
        txt = str(seg.get("text", "")).strip()
        if not txt or txt in seen:
            continue
        seen.add(txt)
        stamp = format_timestamp(float(seg.get("start", 0.0)))
        bullets.append(f"- [{stamp}] {txt}")
    if intent and intent != "(none)":
        bullets.insert(0, f"- Focus ({intent}): {len(segments)} transcript segments indexed.")
    return bullets[:5]


def _build_key_moments(
    segments: list[dict[str, Any]],
    *,
    video_id: str,
    source_url: str,
    limit: int = 8,
) -> list[str]:
    if not segments:
        return ["_No timestamped moments extracted._"]
    step = max(1, len(segments) // limit)
    picked = segments[::step][:limit]
    lines: list[str] = []
    for seg in picked:
        start_s = int(round(float(seg.get("start", 0.0))))
        stamp = format_timestamp(start_s)
        link = timestamp_url(video_id, start_s, source_url)
        snippet = str(seg.get("text", "")).strip()[:180]
        lines.append(f"- **[{stamp}]({link})** — {snippet}")
    return lines


def _extract_concepts(title: str, segments: list[dict[str, Any]], limit: int = 6) -> list[str]:
    counts: dict[str, int] = {}
    corpus = title + " " + " ".join(str(s.get("text", "")) for s in segments)
    for tok in query_terms(corpus):
        if len(tok) >= 4 and not tok.isdigit():
            counts[tok] = counts.get(tok, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    return [k for k, _ in ranked]


def _ytdlp_cmd() -> list[str]:
    if shutil.which("yt-dlp"):
        base = ["yt-dlp"]
    elif shutil.which("uvx"):
        base = ["uvx", "--from", f"yt-dlp[default]=={YTDLP_PIN}", "yt-dlp"]
    else:
        raise RuntimeError("yt-dlp is not available and neither is uvx")
    if shutil.which("node") and not shutil.which("deno"):
        base += ["--js-runtimes", "node"]
    return base


def default_media_fetcher(source: str, work_dir: Path, depth: Depth) -> dict[str, Any]:
    """Fetch captions+metadata (skim) or video+captions (watch/deep) via yt-dlp."""
    dl_dir = work_dir / "download"
    dl_dir.mkdir(parents=True, exist_ok=True)
    cmd = _ytdlp_cmd()
    if depth == "skim":
        cmd += ["--skip-download"]
    else:
        cmd += ["-N", "4", "-f", "bv*[height<=720]+ba/b[height<=720]/bv+ba/b", "--merge-output-format", "mp4"]
    cmd += [
        "--write-info-json", "--write-subs", "--write-auto-subs",
        "--sub-langs", SUB_LANGS, "--sub-format", "vtt", "--convert-subs", "vtt",
        "--no-playlist", "--ignore-errors", "-o", str(dl_dir / "video.%(ext)s"), "--", source,
    ]
    kwargs: dict[str, Any] = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kwargs)

    info_path = dl_dir / "video.info.json"
    info: dict[str, Any] = {"url": source}
    if info_path.is_file():
        try:
            raw = json.loads(info_path.read_text(encoding="utf-8"))
            info = {
                "title": raw.get("title"),
                "channel": raw.get("channel") or raw.get("uploader"),
                "duration": raw.get("duration"),
                "url": raw.get("webpage_url") or source,
                "id": raw.get("id"),
                "extractor": raw.get("extractor_key") or raw.get("extractor"),
            }
        except (OSError, json.JSONDecodeError):
            pass

    subs = sorted(dl_dir.glob("video*.vtt")) + sorted(dl_dir.glob("video*.srt"))
    preferred = [c for c in subs if ".en" in c.name]
    subtitle = preferred[0] if preferred else (subs[0] if subs else None)

    video: Path | None = None
    if depth != "skim":
        for ext in (".mp4", ".mkv", ".webm", ".mov"):
            hits = list(dl_dir.glob(f"video*{ext}"))
            if hits:
                video = hits[0]
                break
        if video is None:
            raise RuntimeError(f"yt-dlp did not produce a video file (exit {res.returncode})")
    elif res.returncode != 0 and not info_path.is_file() and subtitle is None:
        raise RuntimeError(f"yt-dlp could not fetch metadata/captions (exit {res.returncode})")

    return {
        "video_path": str(video) if video else None,
        "subtitle_path": str(subtitle) if subtitle else None,
        "info": info,
    }


# ------------------------------------------------------------------ Queue (video_url)

@dataclass(frozen=True)
class QueueItem:
    id: int
    capture_type: str
    url: str
    video_id: str
    title: str
    channel: str
    intent: str
    depth: Depth
    status: str
    note_path: str
    error: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "capture_type": self.capture_type,
            "url": self.url,
            "video_id": self.video_id,
            "title": self.title,
            "channel": self.channel,
            "intent": self.intent,
            "depth": self.depth,
            "status": self.status,
            "note_path": self.note_path,
            "error": self.error,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class VideoQueue:
    """Persistent SQLite queue for ``video_url`` captures (kept in Jarvis home, outside repo)."""

    def __init__(self, db_path: Path, *, timezone: str = "Europe/Dublin") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.tz = ZoneInfo(timezone)
        with self._db() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS video_queue (
                    id           INTEGER PRIMARY KEY AUTOINCREMENT,
                    capture_type TEXT NOT NULL DEFAULT 'video_url',
                    url          TEXT NOT NULL,
                    video_id     TEXT NOT NULL,
                    title        TEXT NOT NULL DEFAULT '',
                    channel      TEXT NOT NULL DEFAULT '',
                    intent       TEXT NOT NULL DEFAULT '',
                    depth        TEXT NOT NULL DEFAULT 'skim',
                    status       TEXT NOT NULL DEFAULT 'queued',
                    note_path    TEXT NOT NULL DEFAULT '',
                    error        TEXT NOT NULL DEFAULT '',
                    created_at   TEXT NOT NULL,
                    updated_at   TEXT NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_vq_video_id ON video_queue(video_id)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_vq_status ON video_queue(status)")

    @contextlib.contextmanager
    def _db(self):
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _now_iso(self) -> str:
        return datetime.now(self.tz).isoformat(timespec="seconds")

    @staticmethod
    def _row_to_item(row: sqlite3.Row) -> QueueItem:
        return QueueItem(
            id=int(row["id"]),
            capture_type=str(row["capture_type"]),
            url=str(row["url"]),
            video_id=str(row["video_id"]),
            title=str(row["title"]),
            channel=str(row["channel"]),
            intent=str(row["intent"]),
            depth=row["depth"],
            status=str(row["status"]),
            note_path=str(row["note_path"]),
            error=str(row["error"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def enqueue(
        self,
        url: str,
        *,
        intent: str = "",
        depth: Depth = "skim",
        title: str = "",
        channel: str = "",
    ) -> QueueItem:
        url = validate_video_url(url)
        if depth not in ("skim", "watch", "deep"):
            raise ValueError(f"depth must be skim, watch, or deep; got {depth!r}")
        vid = video_id_for(url, {})
        now = self._now_iso()
        with self._db() as db:
            existing = db.execute(
                "SELECT * FROM video_queue WHERE video_id = ? AND status IN ('queued', 'processing') ORDER BY id DESC LIMIT 1",
                (vid,),
            ).fetchone()
            if existing is not None:
                new_intent = intent.strip() or str(existing["intent"])
                new_title = title.strip() or str(existing["title"])
                new_channel = channel.strip() or str(existing["channel"])
                db.execute(
                    "UPDATE video_queue SET intent = ?, depth = ?, title = ?, channel = ?, updated_at = ? WHERE id = ?",
                    (new_intent, depth, new_title, new_channel, now, existing["id"]),
                )
                row = db.execute("SELECT * FROM video_queue WHERE id = ?", (existing["id"],)).fetchone()
                return self._row_to_item(row)
            cur = db.execute(
                """INSERT INTO video_queue (capture_type, url, video_id, title, channel, intent, depth, status, created_at, updated_at)
                   VALUES ('video_url', ?, ?, ?, ?, ?, ?, 'queued', ?, ?)""",
                (url, vid, title.strip()[:300], channel.strip()[:200], intent.strip()[:500], depth, now, now),
            )
            row = db.execute("SELECT * FROM video_queue WHERE id = ?", (cur.lastrowid,)).fetchone()
            return self._row_to_item(row)

    def list(self, *, status: str | None = None, limit: int = 100) -> list[QueueItem]:
        with self._db() as db:
            if status:
                rows = db.execute(
                    "SELECT * FROM video_queue WHERE status = ? ORDER BY id DESC LIMIT ?", (status, limit)
                ).fetchall()
            else:
                rows = db.execute("SELECT * FROM video_queue ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [self._row_to_item(r) for r in rows]

    def get(self, item_id: int) -> QueueItem | None:
        with self._db() as db:
            row = db.execute("SELECT * FROM video_queue WHERE id = ?", (item_id,)).fetchone()
        return self._row_to_item(row) if row is not None else None

    def mark(self, item_id: int, status: str, *, note_path: str = "", error: str = "") -> QueueItem | None:
        now = self._now_iso()
        with self._db() as db:
            db.execute(
                "UPDATE video_queue SET status = ?, note_path = ?, error = ?, updated_at = ? WHERE id = ?",
                (status, note_path, error[:500], now, item_id),
            )
            row = db.execute("SELECT * FROM video_queue WHERE id = ?", (item_id,)).fetchone()
        return self._row_to_item(row) if row is not None else None


# ------------------------------------------------------------------ Takeout selective parser

def parse_takeout(path: Path | str) -> list[dict[str, str]]:
    """Parse Google Takeout ``watch-history.json`` into deduplicated YouTube entries."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("Google Takeout watch-history.json must be a JSON array")
    seen: dict[str, dict[str, str]] = {}
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        url = str(entry.get("titleUrl") or "").strip()
        yid = youtube_id(url)
        if not yid:
            continue
        title = str(entry.get("title") or "").strip()
        if title.lower().startswith("watched "):
            title = title[8:].strip()
        subs = entry.get("subtitles") or []
        channel = ""
        if isinstance(subs, list) and subs and isinstance(subs[0], dict):
            channel = str(subs[0].get("name") or "").strip()
        watched_at = str(entry.get("time") or "").strip()
        if yid not in seen:
            seen[yid] = {
                "video_id": yid,
                "url": f"https://www.youtube.com/watch?v={yid}",
                "title": title or yid,
                "channel": channel,
                "watched_at": watched_at,
            }
    return list(seen.values())


# ------------------------------------------------------------------ Recall & Results

@dataclass(frozen=True)
class WatchResult:
    video_id: str
    title: str
    note_path: str
    transcript_path: str
    visibility: Literal["owner"]
    depth: Depth
    deduped: bool
    transcript_source: str
    segment_count: int
    frame_count: int
    hero_frames: list[str]
    pacing: dict[str, Any]
    hook: dict[str, Any]
    frontmatter: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "video_id": self.video_id,
            "title": self.title,
            "note_path": self.note_path,
            "transcript_path": self.transcript_path,
            "visibility": self.visibility,
            "depth": self.depth,
            "deduped": self.deduped,
            "transcript_source": self.transcript_source,
            "segment_count": self.segment_count,
            "frame_count": self.frame_count,
            "hero_frames": list(self.hero_frames),
            "pacing": self.pacing,
            "hook": self.hook,
            "frontmatter": self.frontmatter,
        }


@dataclass(frozen=True)
class RecallMoment:
    video_id: str
    title: str
    channel: str
    note_path: str
    timestamp_s: int
    timestamp: str
    url: str
    snippet: str
    score: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "video_id": self.video_id,
            "title": self.title,
            "channel": self.channel,
            "note_path": self.note_path,
            "timestamp_s": self.timestamp_s,
            "timestamp": self.timestamp,
            "url": self.url,
            "snippet": self.snippet,
            "score": round(self.score, 5),
        }


def _parse_transcript_lines(text: str) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    for line in text.splitlines():
        m = _TRANSCRIPT_LINE_RE.match(line.strip())
        if not m:
            continue
        h, mins, secs, body = m.groups()
        total = (int(h) if h else 0) * 3600 + int(mins) * 60 + int(secs)
        out.append((total, body.strip()))
    return out


def _stem(word: str) -> str:
    w = word.lower()
    for suffix in ("ingly", "edly", "ation", "ments", "ment", "ness", "ing", "ies", "ied", "ers", "ed", "es", "s"):
        if len(w) > len(suffix) + 3 and w.endswith(suffix):
            return w[: -len(suffix)]
    return w


def _score_segment(terms: list[str], stemmed_terms: list[str], text: str, idf: dict[str, float]) -> float:
    words = re.findall(r"\w+", text.lower())
    if not words:
        return 0.0
    word_set = set(words)
    stem_set = {_stem(w) for w in words}
    score = 0.0
    matched = 0
    for term, st in zip(terms, stemmed_terms):
        w = idf.get(st, 1.0)
        if term in word_set:
            score += 2.0 * w
            matched += 1
        elif st in stem_set or any(wd.startswith(st) and len(st) >= 4 for wd in word_set):
            score += 1.4 * w
            matched += 1
    if matched == 0:
        return 0.0
    # Coverage bonus rewards a single segment answering multiple query terms together.
    coverage = matched / max(1, len(terms))
    lower = text.lower()
    phrase_bonus = 0.0
    for i in range(len(terms) - 1):
        if f"{terms[i]} {terms[i + 1]}" in lower:
            phrase_bonus += 1.5
    return score * (1.0 + coverage) + phrase_bonus


def _best_moment(query: str, lines: list[tuple[int, str]]) -> tuple[int, str, float] | None:
    if not lines:
        return None
    terms = query_terms(query)
    if not terms:
        return (lines[0][0], lines[0][1], 0.1)
    stemmed = [_stem(t) for t in terms]
    # Segment-level inverse document frequency so rare keywords outweigh repeated topic words.
    n = len(lines)
    df: dict[str, int] = {}
    for _, txt in lines:
        stems_in_line = {_stem(w) for w in re.findall(r"\w+", txt.lower())}
        for st in set(stemmed):
            if st in stems_in_line or any(s.startswith(st) and len(st) >= 4 for s in stems_in_line):
                df[st] = df.get(st, 0) + 1
    idf = {st: 1.0 + (n / (df.get(st, 0) + 1.0)) ** 0.5 for st in set(stemmed)}

    best_score = 0.0
    best_ts = lines[0][0]
    best_snippet = lines[0][1]

    for idx, (ts, txt) in enumerate(lines):
        s_single = _score_segment(terms, stemmed, txt, idf)
        if s_single > best_score:
            best_score, best_ts, best_snippet = s_single, ts, txt
        # Also evaluate 2-line adjacent window for facts split across consecutive cues.
        if idx + 1 < n:
            next_ts, next_txt = lines[idx + 1]
            if next_ts - ts <= 15:
                combined = f"{txt} {next_txt}"
                s_pair = _score_segment(terms, stemmed, combined, idf) * 0.92
                if s_pair > best_score:
                    best_score, best_ts, best_snippet = s_pair, ts, combined

    if best_score <= 0.0:
        return None
    return best_ts, best_snippet[:260], best_score


# ------------------------------------------------------------------ Service

class VideoMemoryService:
    """End-to-end Watch-Memory service wired to Jarvis's Vault, Memory indexes, and Budget ledger."""

    def __init__(
        self,
        settings: Settings,
        *,
        memory: Memory | None = None,
        public_memory: PublicMemory | None = None,
        ledger: DailyLedger | None = None,
        transcriber: Transcriber | None = None,
        media_fetcher: MediaFetcher | None = None,
    ) -> None:
        self.settings = settings
        self.memory = memory
        self.public_memory = public_memory or (memory.public_view if memory is not None else None)
        self.vault = memory.vault if memory is not None else Vault(settings.vault, timezone=settings.timezone)
        self.ledger = ledger
        self.transcriber = transcriber or Transcriber(settings=settings, ledger=ledger)
        self.media_fetcher = media_fetcher or default_media_fetcher
        self.tz = ZoneInfo(settings.timezone)
        self.queue = VideoQueue(settings.home.resolve() / "video_queue.sqlite3", timezone=settings.timezone)

    # -------------------------------------------------------------- lookup / dedupe

    def find_note_by_video_id(self, video_id: str) -> Path | None:
        """Locate the existing primary watch note for ``video_id`` (in inbox or filed resources)."""
        key = youtube_id(video_id) or video_id.strip()
        for sub in (WATCHED_INBOX, WATCHED_FILED):
            root = self.vault.root / sub
            if not root.is_dir():
                continue
            for note in sorted(root.rglob("*.md")):
                if note.name.lower() == "transcript.md":
                    continue
                try:
                    head = note.read_text(encoding="utf-8")[:4000]
                except OSError:
                    continue
                fields, _, _ = parse_watch_frontmatter(head + "\n")
                if str(fields.get("video_id") or "") == key:
                    return note
        return None

    # -------------------------------------------------------------- queue & takeout

    def capture_url(
        self,
        url: str,
        *,
        intent: str = "",
        depth: Depth = "skim",
        title: str = "",
        channel: str = "",
        caller: Caller = VISITOR,
    ) -> QueueItem:
        if not caller.owner:
            raise PermissionError("video_url capture is owner-only (R25)")
        return self.queue.enqueue(url, intent=intent, depth=depth, title=title, channel=channel)

    def list_queue(self, *, status: str | None = None, limit: int = 100, caller: Caller = VISITOR) -> list[QueueItem]:
        if not caller.owner:
            raise PermissionError("video queue is owner-only (R25)")
        return self.queue.list(status=status, limit=limit)

    def import_takeout(
        self,
        path: Path | str,
        include_ids: Sequence[str] | None,
        *,
        depth: Depth = "skim",
        intent: str = "",
        caller: Caller = VISITOR,
    ) -> dict[str, Any]:
        """Selectively enqueue specific video IDs from Google Takeout ``watch-history.json``.

        NEVER imports all automatically: ``include_ids`` must name the exact video IDs to keep.
        """
        if not caller.owner:
            raise PermissionError("Takeout import is owner-only (R25)")
        entries = parse_takeout(path)
        by_id = {e["video_id"]: e for e in entries}

        # Reject wildcards or empty selection: never auto-import whole history.
        selected = [
            youtube_id(str(raw)) or str(raw).strip()
            for raw in (include_ids or [])
            if str(raw).strip() and str(raw).strip().lower() not in ("*", "all")
        ]
        selected_unique = list(dict.fromkeys(selected))

        imported: list[dict[str, Any]] = []
        missing: list[str] = []
        for vid in selected_unique:
            entry = by_id.get(vid)
            if entry is None:
                missing.append(vid)
                continue
            item = self.queue.enqueue(
                entry["url"],
                intent=intent or f"Takeout import ({entry['watched_at'][:10] or 'history'})",
                depth=depth,
                title=entry["title"],
                channel=entry["channel"],
            )
            imported.append(item.to_dict())

        return {
            "total_in_file": len(entries),
            "queued_count": len(imported),
            "skipped_count": len(entries) - len(imported),
            "imported": imported,
            "missing_ids": missing,
        }

    # -------------------------------------------------------------- watch pipeline

    def _index_note_files(self, *paths: Path) -> None:
        if self.memory is None:
            return
        with self.memory._lock:
            for p in paths:
                if p.is_file():
                    note = self.vault.read(p)
                    # Defense in depth: watch notes NEVER enter public_index.
                    assert note.visibility == OWNER, "watch note must be owner-only (R25)"
                    self.memory.owner.upsert(note)

    def watch(
        self,
        source: str,
        *,
        depth: Depth | None = None,
        intent: str = "",
        start: str | float | int | None = None,
        end: str | float | int | None = None,
        title: str | None = None,
        channel: str | None = None,
        captions_path: Path | str | None = None,
        captions_text: str | None = None,
        captions_format: str = "vtt",
        duration_s: float | None = None,
        max_frames: int | None = None,
        resolution: int | None = None,
        allow_cloud_whisper: bool = False,
        allow_local_whisper: bool = True,
        cloud_backend: str | None = None,
        cloud_api_key: str | None = None,
        tags: Sequence[str] = (),
        caller: Caller = VISITOR,
        now: datetime | None = None,
    ) -> WatchResult:
        """Run Skim, Watch, or Deep on a URL or local video and stage a schema-valid WatchNote."""
        if not caller.owner:
            raise PermissionError("video watch pipeline is owner-only (R25)")

        stripped_source = (source or "").strip()
        if _has_uri_scheme(stripped_source):
            source = validate_video_url(stripped_source)
            source_is_url = True
        else:
            source_is_url = False
        chosen_depth: Depth = depth or ("skim" if source_is_url else "watch")
        if chosen_depth not in ("skim", "watch", "deep"):
            raise ValueError(f"depth must be skim, watch, or deep; got {chosen_depth!r}")

        start_sec = parse_time(start)
        end_sec = parse_time(end)
        if start_sec is not None and start_sec < 0:
            raise ValueError("start must be non-negative")
        if start_sec is not None and end_sec is not None and end_sec <= start_sec:
            raise ValueError("end must be greater than start")
        focused = start_sec is not None or end_sec is not None

        watched_dt = (now or datetime.now(self.tz)).astimezone(self.tz)
        day = watched_dt.date().isoformat()
        watched_at_iso = watched_dt.isoformat(timespec="seconds")

        work_dir = Path(tempfile.mkdtemp(prefix="sdt-video-"))
        try:
            video_path: Path | None = None
            fetched_sub: Path | None = None
            info: dict[str, Any] = {}

            if source_is_url:
                info["url"] = source
                offline_skim = chosen_depth == "skim" and (captions_path is not None or bool(captions_text))
                if not offline_skim:
                    fetched = self.media_fetcher(source, work_dir, chosen_depth)
                    info.update(fetched.get("info") or {})
                    if fetched.get("video_path"):
                        video_path = Path(fetched["video_path"])
                    if fetched.get("subtitle_path"):
                        fetched_sub = Path(fetched["subtitle_path"])
            else:
                local_path = Path(source).expanduser().resolve()
                if not local_path.is_file():
                    raise FileNotFoundError(f"local video not found: {source}")
                video_path = local_path
                info["title"] = local_path.stem

            resolved_title = (title or str(info.get("title") or "") or Path(source).stem or "Untitled video").strip()[:300]
            resolved_channel = (channel or str(info.get("channel") or "")).strip()[:200]
            resolved_url = (str(info.get("url") or source) if source_is_url else "")[:1000]
            vid = video_id_for(source, info)

            # Determine duration (probe local/downloaded video, else metadata, else caption end).
            probe_meta: dict[str, Any] = {}
            if video_path is not None and chosen_depth != "skim":
                probe_meta = probe_video(video_path)
            full_duration = float(
                duration_s
                if duration_s is not None
                else (probe_meta.get("duration_seconds") or info.get("duration") or 0.0)
            )

            # Transcribe: captions-first -> local faster-whisper -> strictly gated cloud Whisper.
            tr_result: TranscriptResult = self.transcriber.transcribe(
                captions_path=captions_path or fetched_sub,
                captions_text=captions_text,
                captions_format=captions_format,
                video_path=video_path if chosen_depth != "skim" else None,
                work_dir=work_dir,
                duration_s=full_duration,
                allow_cloud_whisper=allow_cloud_whisper,
                allow_local_whisper=allow_local_whisper and chosen_depth != "skim",
                caller=caller,
                cloud_backend=cloud_backend,
                cloud_api_key=cloud_api_key,
            )
            all_segments = tr_result.segments
            if full_duration <= 0 and all_segments:
                full_duration = max(float(s.get("end", 0.0)) for s in all_segments)
            segments = filter_range(all_segments, start_sec, end_sec) if focused else all_segments

            eff_start = start_sec if start_sec is not None else 0.0
            eff_end = end_sec if end_sec is not None else full_duration
            eff_duration = max(0.0, eff_end - eff_start)

            # Frames, pacing, hero frames, hook microscope.
            frames: list[dict[str, Any]] = []
            cuts: list[float] | None = None
            pacing: dict[str, Any] = {
                "shot_count": 0, "cuts_per_minute": 0.0, "mean_shot_length": 0.0, "median_shot_length": 0.0, "shots": []
            }
            hook: dict[str, Any] = {"ran": False, "skipped_reason": f"{chosen_depth} depth"}
            selected_heroes: list[dict[str, Any]] = []

            if chosen_depth in ("watch", "deep") and video_path is not None:
                default_max = MAX_WATCH_FRAMES if chosen_depth == "watch" else MAX_DEEP_FRAMES
                frame_cap = min(max_frames or default_max, MAX_WATCH_FRAMES)
                res_px = resolution or (512 if chosen_depth == "watch" else 1024)

                cuts = detect_scenes(video_path, scene_threshold=0.3, start_seconds=start_sec, end_seconds=end_sec)
                if focused:
                    fps, _ = auto_fps_focus(max(0.1, eff_duration), max_frames=frame_cap)
                    frames = extract_uniform(
                        video_path, work_dir / "frames",
                        fps=fps, resolution=res_px, max_frames=frame_cap,
                        start_seconds=start_sec, end_seconds=end_sec,
                    )
                else:
                    frames = extract_scene_change(
                        video_path, work_dir / "frames",
                        scene_threshold=0.3, resolution=res_px, max_frames=frame_cap,
                        start_seconds=start_sec, end_seconds=end_sec, cuts=cuts,
                        duration_seconds=full_duration,
                    )

                scene_times = [0.0] + [c - eff_start for c in cuts if c > eff_start]
                pacing = compute_pacing(scene_times, eff_duration or full_duration)
                for shot in pacing["shots"]:
                    shot["start_seconds"] = round(shot["start_seconds"] + eff_start, 2)
                selected_heroes = select_hero_frames(frames, pacing=pacing, max_hero=MAX_HERO_FRAMES)

                if chosen_depth == "deep":
                    full_cuts = cuts if not focused else detect_scenes(
                        video_path, scene_threshold=0.3, start_seconds=0.0, end_seconds=min(10.0, full_duration or 10.0)
                    )
                    hook = analyse_hook(
                        video_path, work_dir,
                        duration_seconds=full_duration,
                        cuts=full_cuts,
                        transcript_segments=all_segments,
                    )

            clean_intent = (intent or "").strip()[:500] or "(none)"

            # Dedupe by video_id: append an `## Angle: <intent>` section to the existing note!
            existing = self.find_note_by_video_id(vid)
            if existing is not None:
                return self._append_angle(
                    existing=existing,
                    video_id=vid,
                    source_url=resolved_url,
                    intent=clean_intent,
                    depth=chosen_depth,
                    day=day,
                    segments=segments,
                    transcript_source=tr_result.source,
                    frame_count=len(frames),
                    pacing=pacing,
                    hook=hook,
                )

            # Create new vault note folder: 00-inbox/watched/<slug>-YYYY-MM-DD/
            slug = slugify_watch_dir(resolved_title, day)
            dest_dir = self.vault.root / WATCHED_INBOX / slug
            n = 2
            while dest_dir.exists():
                dest_dir = self.vault.root / WATCHED_INBOX / f"{slug}-{n}"
                n += 1
            dest_dir.mkdir(parents=True, exist_ok=True)

            # Save at most 6 WebP hero thumbnails into the note folder.
            hero_names: list[str] = []
            for idx, frame in enumerate(selected_heroes[:MAX_HERO_FRAMES], start=1):
                src_frame = Path(frame["path"])
                if src_frame.is_file():
                    hero_names.append(save_hero_webp(src_frame, dest_dir / f"hero-{idx:02d}"))

            # Build and strictly validate WatchNote frontmatter (R20).
            duration_int = max(0, int(round(full_duration)))
            frontmatter: dict[str, Any] = {
                "title": resolved_title,
                "type": "resource",
                "status": "active",
                "tags": _clean_tags(tags),
                "created": day,
                "updated": day,
                "source": (source if source_is_url else Path(source).name)[:1000],
                "source_url": resolved_url,
                "video_id": vid,
                "channel": resolved_channel,
                "duration": format_duration(duration_int),
                "duration_s": duration_int,
                "watched_at": watched_at_iso,
                "intent": clean_intent,
                "depth": chosen_depth,
                "hero_frames": hero_names,
                "transcript_source": (tr_result.source or "none")[:80],
            }
            WatchNote = watch_note_model()
            WatchNote.model_validate(frontmatter)

            note_body = self._render_note_body(
                title=resolved_title,
                video_id=vid,
                source_url=resolved_url,
                intent=clean_intent,
                depth=chosen_depth,
                segments=segments,
                transcript_source=tr_result.source,
                pacing=pacing,
                hook=hook,
                hero_names=hero_names,
                focus=(eff_start, eff_end) if focused else None,
            )
            note_path = dest_dir / f"{dest_dir.name}.md"
            note_path.write_text(_render_frontmatter(frontmatter) + "\n\n" + note_body, encoding="utf-8")

            transcript_path = dest_dir / "transcript.md"
            transcript_md = self._render_transcript_file(
                title=resolved_title,
                video_id=vid,
                source_url=resolved_url,
                day=day,
                transcript_source=tr_result.source,
                segments=all_segments,
            )
            transcript_path.write_text(transcript_md, encoding="utf-8")

            self._index_note_files(note_path, transcript_path)

            return WatchResult(
                video_id=vid,
                title=resolved_title,
                note_path=note_path.relative_to(self.vault.root).as_posix(),
                transcript_path=transcript_path.relative_to(self.vault.root).as_posix(),
                visibility=OWNER,
                depth=chosen_depth,
                deduped=False,
                transcript_source=tr_result.source,
                segment_count=len(segments),
                frame_count=len(frames),
                hero_frames=hero_names,
                pacing=pacing,
                hook={k: v for k, v in hook.items() if k != "frames"},
                frontmatter=frontmatter,
            )
        finally:
            # Delete temporary video downloads and all non-hero frames immediately (doc 14 §4.3, §8).
            shutil.rmtree(work_dir, ignore_errors=True)

    def _render_note_body(
        self,
        *,
        title: str,
        video_id: str,
        source_url: str,
        intent: str,
        depth: Depth,
        segments: list[dict[str, Any]],
        transcript_source: str,
        pacing: dict[str, Any],
        hook: dict[str, Any],
        hero_names: list[str],
        focus: tuple[float, float] | None,
    ) -> str:
        lines: list[str] = [
            "<!-- visibility: owner -->",
            f"# {title}",
            "",
        ]
        if focus is not None:
            lines += [f"_Focus range: {format_timestamp(focus[0])} -> {format_timestamp(focus[1])}_", ""]

        lines += ["## TL;DR", ""]
        lines += _build_tldr(segments, title=title, intent=intent)
        lines += ["", "## Key moments", ""]
        lines += _build_key_moments(segments, video_id=video_id, source_url=source_url)
        lines += ["", "## Hook microscope (0-10s)", ""]
        if hook.get("ran"):
            lines += [
                f"- Window: 0.0s–{hook['window_s']}s ({hook['frame_count']} frames at 2 fps)",
                f"- Hook pattern: {hook['hook_pattern']}",
                f"- Cuts in hook: {hook['cuts_in_hook']} ({hook['hook_cuts_per_min']} cuts/min)",
                f"- Words in hook: {hook['word_count']} ({hook['words_per_sec']} words/s)",
            ]
            if hook.get("opening_text"):
                lines.append(f"- Opening line: \"{hook['opening_text'][:200]}\"")
        else:
            lines.append(f"_Skipped: {hook.get('skipped_reason', depth)}._")

        lines += ["", "## Editorial profile", ""]
        if pacing.get("shot_count", 0) > 0:
            lines += [
                f"- Shots: {pacing['shot_count']}",
                f"- Cuts/min: {pacing['cuts_per_minute']}",
                f"- Mean shot length: {pacing['mean_shot_length']}s",
                f"- Median shot length: {pacing['median_shot_length']}s",
            ]
        elif depth == "skim":
            lines.append("_Not seen: skim reads captions only._")
        else:
            lines.append("_No scene-change cuts detected._")

        concepts = _extract_concepts(title, segments)
        lines += ["", "## Concepts & links", ""]
        if concepts:
            lines.append("- " + ", ".join(f"[[{c}]]" for c in concepts))
        else:
            lines.append("_None extracted._")

        lines += ["", "## Transcript", ""]
        if segments:
            lines += [f"_Source: {transcript_source}._", "", format_transcript(segments)]
        else:
            lines.append("_No transcript available._")

        if hero_names:
            lines += ["", "## Hero frames", ""]
            lines += [f"![[{name}]]" for name in hero_names]

        return "\n".join(lines).rstrip() + "\n"

    def _render_transcript_file(
        self,
        *,
        title: str,
        video_id: str,
        source_url: str,
        day: str,
        transcript_source: str,
        segments: list[dict[str, Any]],
    ) -> str:
        header = [
            "---",
            f"title: {_yaml_scalar(f'{title} — Transcript')}",
            "type: resource",
            "status: active",
            "tags: [watched, video, transcript]",
            f"created: {day}",
            f"updated: {day}",
            f"video_id: {_yaml_scalar(video_id)}",
            f"source_url: {_yaml_scalar(source_url)}",
            "---",
            "",
            "<!-- visibility: owner -->",
            f"# {title} — Transcript",
            "",
            f"_Source: {transcript_source}._",
            "",
        ]
        if segments:
            header.append(format_transcript(segments))
        else:
            header.append("_No transcript available._")
        return "\n".join(header).rstrip() + "\n"

    def _append_angle(
        self,
        *,
        existing: Path,
        video_id: str,
        source_url: str,
        intent: str,
        depth: Depth,
        day: str,
        segments: list[dict[str, Any]],
        transcript_source: str,
        frame_count: int,
        pacing: dict[str, Any],
        hook: dict[str, Any],
    ) -> WatchResult:
        old_text = existing.read_text(encoding="utf-8")
        fm, fm_lines, body = parse_watch_frontmatter(old_text)
        fm["updated"] = day
        watch_note_model().model_validate(fm)

        fm_lines = _set_fm_line(fm_lines, "updated", day)
        angle_lines = [
            f"## Angle: {intent}",
            "",
            f"_Re-watched {day} at `{depth}` depth._",
            "",
            "### TL;DR",
            "",
            *_build_tldr(segments, title=str(fm.get("title") or video_id), intent=intent),
            "",
            "### Key moments",
            "",
            *_build_key_moments(segments, video_id=video_id, source_url=source_url or str(fm.get("source_url") or "")),
        ]
        if hook.get("ran"):
            angle_lines += [
                "",
                "### Hook microscope (0-10s)",
                "",
                f"- Hook pattern: {hook['hook_pattern']}",
                f"- Cuts in hook: {hook['cuts_in_hook']} ({hook['hook_cuts_per_min']} cuts/min)",
                f"- Words in hook: {hook['word_count']} ({hook['words_per_sec']} words/s)",
            ]

        updated = "---\n" + "\n".join(fm_lines) + "\n---\n" + body.rstrip() + "\n\n" + "\n".join(angle_lines) + "\n"
        existing.write_text(updated, encoding="utf-8")
        self._index_note_files(existing)

        transcript_file = existing.parent / "transcript.md"
        transcript_rel = (
            transcript_file.relative_to(self.vault.root).as_posix() if transcript_file.is_file() else ""
        )
        return WatchResult(
            video_id=video_id,
            title=str(fm.get("title") or video_id),
            note_path=existing.relative_to(self.vault.root).as_posix(),
            transcript_path=transcript_rel,
            visibility=OWNER,
            depth=depth,
            deduped=True,
            transcript_source=transcript_source or str(fm.get("transcript_source") or "none"),
            segment_count=len(segments),
            frame_count=frame_count,
            hero_frames=list(fm.get("hero_frames") or []),
            pacing=pacing,
            hook={k: v for k, v in hook.items() if k != "frames"},
            frontmatter=fm,
        )

    # -------------------------------------------------------------- timestamped recall

    def _resolve_primary_watch_note(self, rel: str) -> Path | None:
        p = self.vault.root / rel
        if not p.is_file():
            return None
        if p.name.lower() == "transcript.md":
            sibling = p.parent / f"{p.parent.name}.md"
            if sibling.is_file():
                return sibling
            candidates = [c for c in sorted(p.parent.glob("*.md")) if c.name.lower() != "transcript.md"]
            return candidates[0] if candidates else None
        return p

    def recall(self, query: str, *, caller: Caller = VISITOR, k: int = 5) -> list[RecallMoment]:
        """Return timestamped watch-note moments from the caller's own memory index.

        Owner searches ``owner_index``; visitors search ONLY ``public_index`` and NEVER see
        unpromoted watch notes.
        """
        if not query or not query.strip():
            return []

        if caller.owner:
            if self.memory is None:
                return []
            raw_hits = self.memory.search(query, max(20, k * 4))
        else:
            if self.public_memory is None:
                return []
            # Visitors touch ONLY public_index (never memory.owner, never vault inbox).
            raw_hits = self.public_memory.search(query, max(10, k * 2))

        moments_by_video: dict[str, RecallMoment] = {}
        for hit in raw_hits:
            if not caller.owner:
                # Public hits cannot read private inbox files; only extract if a promoted public note carries video_id.
                if hit.rel.startswith("00-inbox/"):
                    continue
            primary = self._resolve_primary_watch_note(hit.rel)
            if primary is None:
                continue
            try:
                note_text = primary.read_text(encoding="utf-8")
            except OSError:
                continue
            fm, _, body = parse_watch_frontmatter(note_text)
            vid = str(fm.get("video_id") or "").strip()
            if not vid:
                continue

            # Gather timestamped lines from companion transcript.md first, else from the note body.
            lines: list[tuple[int, str]] = []
            tr_file = primary.parent / "transcript.md"
            if tr_file.is_file():
                try:
                    lines = _parse_transcript_lines(tr_file.read_text(encoding="utf-8"))
                except OSError:
                    lines = []
            if not lines:
                lines = _parse_transcript_lines(body)
            if not lines:
                continue

            match = _best_moment(query, lines)
            if match is None:
                continue
            ts_sec, snippet, seg_score = match
            combined_score = float(hit.score) + seg_score * 0.25
            prev = moments_by_video.get(vid)
            if prev is not None and prev.score >= combined_score:
                continue

            source_url = str(fm.get("source_url") or "")
            moments_by_video[vid] = RecallMoment(
                video_id=vid,
                title=str(fm.get("title") or hit.title),
                channel=str(fm.get("channel") or ""),
                note_path=primary.relative_to(self.vault.root).as_posix(),
                timestamp_s=ts_sec,
                timestamp=format_timestamp(ts_sec),
                url=timestamp_url(vid, ts_sec, source_url),
                snippet=snippet,
                score=combined_score,
            )

        ranked = sorted(moments_by_video.values(), key=lambda m: -m.score)
        return ranked[:k]
