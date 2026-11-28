#!/usr/bin/env python3
"""
📦 GitHub catalog generator for the Second Brain.

Pulls all public repos for a GitHub user, fetches each original repo's README,
extracts a short summary, and writes a single Markdown catalog so an AI (or you)
can quickly understand every project.

Usage:
  python scripts/gh_catalog.py [username]      # default: Sudeeparyan

Output: 03-resources/github-projects.md   (raw data cached in .index/)
Stdlib only. README fetches go to raw.githubusercontent.com (not API-rate-limited).
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / ".index"
OUT = ROOT / "03-resources" / "github-projects.md"
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
UA = {"User-Agent": "second-brain-catalog"}
if TOKEN:
    UA["Authorization"] = f"Bearer {TOKEN}"

# Files whose presence tells you what a project is
SIGNAL_FILES = {
    "requirements.txt", "pyproject.toml", "setup.py", "environment.yml", "Pipfile",
    "package.json", "tsconfig.json", "vite.config.js", "next.config.js", "angular.json",
    "Dockerfile", "docker-compose.yml", "Makefile", ".github", "manage.py", "app.py",
    "main.py", "streamlit_app.py", "index.html", "platformio.ini", "CMakeLists.txt",
    "build.gradle", "pubspec.yaml", "Cargo.toml", "go.mod", "pom.xml",
}
EXT_LANG = {".py": "Python", ".ipynb": "Jupyter", ".js": "JS", ".ts": "TS", ".jsx": "React",
            ".tsx": "React", ".html": "HTML", ".css": "CSS", ".java": "Java", ".cpp": "C++",
            ".c": "C", ".ino": "Arduino", ".cs": "C#", ".go": "Go", ".rs": "Rust",
            ".dart": "Dart", ".kt": "Kotlin", ".swift": "Swift", ".tex": "LaTeX",
            ".sql": "SQL", ".sh": "Shell", ".php": "PHP", ".rb": "Ruby"}


def get_json(url: str):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_tree(user: str, repo: dict) -> str:
    """One API call → a compact 'what's in this repo' summary from its file tree."""
    branch = repo.get("default_branch") or "main"
    try:
        data = get_json(f"https://api.github.com/repos/{user}/{repo['name']}"
                        f"/git/trees/{branch}?recursive=1")
    except Exception:  # noqa: BLE001
        return ""
    paths = [t["path"] for t in data.get("tree", []) if t.get("type") == "blob"]
    if not paths:
        return ""
    top_dirs = sorted({p.split("/")[0] for p in paths if "/" in p})[:8]
    signals = sorted({Path(p).name for p in paths if Path(p).name in SIGNAL_FILES}
                     | {p.split("/")[0] for p in paths if p.split("/")[0] in SIGNAL_FILES})
    exts = Counter(EXT_LANG[Path(p).suffix] for p in paths if Path(p).suffix in EXT_LANG)
    parts = []
    if exts:
        parts.append("Stack: " + ", ".join(f"{l}×{c}" for l, c in exts.most_common(5)))
    if signals:
        parts.append("Key files: " + ", ".join(signals[:8]))
    if top_dirs:
        parts.append("Dirs: " + ", ".join(d + "/" for d in top_dirs))
    parts.append(f"{len(paths)} files")
    return " · ".join(parts)


def fetch_repos(user: str) -> list[dict]:
    repos, page = [], 1
    while True:
        batch = get_json(f"https://api.github.com/users/{user}/repos"
                         f"?per_page=100&page={page}&sort=updated")
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return repos


def fetch_readme(user: str, repo: dict) -> str | None:
    branch = repo.get("default_branch") or "main"
    names = ["README.md", "readme.md", "Readme.md", "README.MD", "README.rst", "README.txt"]
    branches = [branch] + [b for b in ("main", "master") if b != branch]
    for br in branches:
        for nm in names:
            url = f"https://raw.githubusercontent.com/{user}/{repo['name']}/{br}/{nm}"
            try:
                req = urllib.request.Request(url, headers=UA)
                with urllib.request.urlopen(req, timeout=12) as r:
                    if r.status == 200:
                        return r.read().decode("utf-8", "replace")
            except Exception:  # noqa: BLE001
                continue
    return None


BADGE = re.compile(r"!\[[^\]]*\]\([^)]*\)|\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)")
HTMLTAG = re.compile(r"<[^>]+>")
LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
TITLE = re.compile(r"^#\s+(.+)$", re.MULTILINE)


def summarize(readme: str | None, limit: int = 320) -> tuple[str, str]:
    """Return (title, summary) extracted from a README."""
    if not readme:
        return "", ""
    tmatch = TITLE.search(readme)
    title = tmatch.group(1).strip() if tmatch else ""
    title = LINK.sub(r"\1", BADGE.sub("", title)).strip(" #*`")

    lines = readme.splitlines()
    out, started = [], False
    for ln in lines:
        s = ln.strip()
        if not s:
            if started:
                break
            continue
        if s.startswith("#") or s.startswith("---") or s.startswith("==="):
            started = True
            continue
        s = BADGE.sub("", s)
        s = HTMLTAG.sub("", s)
        s = LINK.sub(r"\1", s)
        s = s.strip("*_> `-")
        if len(s) < 3 or s.lower().startswith(("table of contents", "toc")):
            continue
        out.append(s)
        if sum(len(x) for x in out) > limit:
            break
    summary = " ".join(out)
    summary = re.sub(r"\s+", " ", summary).strip()
    if len(summary) > limit:
        summary = summary[:limit].rsplit(" ", 1)[0] + "…"
    return title, summary


RULES = [
    ("🤖 AI / ML / GenAI", ("llm", "gpt", "rag", "genai", "machine learning", "ml", "mlops",
                             "deep learning", "neural", "ai", "chatbot", "langchain",
                             "openai", "transformer", "nlp", "agent", "tensorflow",
                             "pytorch", "diffusion", "yolo", "ollama", "streamlit")),
    ("📟 IoT / Embedded / Hardware", ("esp32", "arduino", "raspberry", "iot", "embedded",
                                      "sensor", "stm32", "microcontroller", "robot",
                                      "labview", "firmware", "edge")),
    ("📱 Mobile", ("android", "flutter", "react native", "ios", "kotlin", "swift")),
    ("📊 Data / Notebooks", ("data", "analysis", "pandas", "notebook", "jupyter",
                              "visualization", "dataset", "etl", "powerbi")),
    ("🌐 Web / Full-Stack", ("react", "next", "node", "express", "website", "web app",
                              "frontend", "backend", "fullstack", "full-stack", "html",
                              "css", "tailwind", "vite", "django", "flask", "api", "spa")),
    ("🎓 Learning / Practice", ("learn", "practice", "tutorial", "course", "assignment",
                                 "hackerrank", "leetcode", "dsa", "interview", "demo",
                                 "example", "hello-world")),
]
_RULE_RE = [(cat, re.compile(r"\b(?:" + "|".join(re.escape(k) for k in kws) + r")\b"))
            for cat, kws in RULES]


def categorize(repo: dict, summary: str) -> str:
    """Best-effort category from name + description + README/tree keywords (word-boundary)."""
    text = " ".join(filter(None, [repo["name"].replace("-", " ").replace("_", " "),
                                  repo.get("description") or "", summary])).lower()
    for cat, rx in _RULE_RE:
        if rx.search(text):
            return cat
    return "🗂️ Other / Misc"


def main():
    user = sys.argv[1] if len(sys.argv) > 1 else "Sudeeparyan"
    print(f"📦 Fetching repos for {user}…")
    repos = fetch_repos(user)
    INDEX.mkdir(exist_ok=True)
    (INDEX / "gh_repos.json").write_text(json.dumps(repos, ensure_ascii=False, indent=2),
                                         encoding="utf-8")
    originals = [r for r in repos if not r["fork"]]
    forks = [r for r in repos if r["fork"]]
    print(f"   {len(repos)} repos ({len(originals)} original, {len(forks)} forks). "
          f"Fetching READMEs for originals…")

    # Cache enrichment so re-runs are cheap & idempotent (READMEs + trees persist).
    cache_path = INDEX / "gh_enrich.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}

    summaries: dict[str, tuple[str, str]] = {}

    def work(r):
        c = cache.get(r["name"], {})
        if c.get("title") is not None and c.get("summary") is not None:
            summaries[r["name"]] = (c["title"], c["summary"])
        else:
            t, s = summarize(fetch_readme(user, r))
            summaries[r["name"]] = (t, s)
            cache.setdefault(r["name"], {}).update(title=t, summary=s)

    with ThreadPoolExecutor(max_workers=12) as ex:
        list(ex.map(work, originals))
    got = sum(1 for v in summaries.values() if v[1])
    print(f"   READMEs summarized: {got}/{len(originals)}")

    # Enrich repos with no description AND no README using their file tree.
    trees: dict[str, str] = {n: c["tree"] for n, c in cache.items() if c.get("tree")}
    needs = [r for r in originals
             if not (r.get("description") or "").strip()
             and not summaries.get(r["name"], ("", ""))[1]
             and not trees.get(r["name"])
             and r.get("size", 0) > 0]
    needs.sort(key=lambda r: r.get("size", 0), reverse=True)
    if not TOKEN:
        try:
            rem = get_json("https://api.github.com/rate_limit")["resources"]["core"]["remaining"]
        except Exception:  # noqa: BLE001
            rem = 50
        budget = max(0, rem - 4)
        if len(needs) > budget:
            print(f"   ⚠️  {len(needs)} repos need a file-tree lookup but only {budget} API "
                  f"calls left (no token). Enriching the {budget} largest; set GITHUB_TOKEN "
                  f"to do all of them.")
        needs = needs[:budget]
    if needs:
        print(f"   Fetching file trees for {len(needs)} README-less repos…")
        new = 0
        with ThreadPoolExecutor(max_workers=8) as ex:
            for r, t in zip(needs, ex.map(lambda x: fetch_tree(user, x), needs)):
                if t:
                    trees[r["name"]] = t
                    cache.setdefault(r["name"], {})["tree"] = t
                    new += 1
        print(f"   File trees fetched this run: {new} (total cached: {len(trees)})")
    cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")

    # group originals by category
    cats: dict[str, list] = defaultdict(list)
    langs = Counter(r.get("language") or "—" for r in originals)
    for r in originals:
        _, summ = summaries.get(r["name"], ("", ""))
        cats[categorize(r, summ + " " + trees.get(r["name"], ""))].append(r)

    md = []
    md.append("---")
    md.append("title: GitHub Projects — Sudeeparyan")
    md.append("type: resource")
    md.append("status: active")
    md.append("tags: [github, projects, portfolio]")
    md.append(f"created: {date.today()}")
    md.append(f"updated: {date.today()}")
    md.append(f"source: https://github.com/{user}")
    md.append("---\n")
    md.append("# 🐙 GitHub Projects — Sudeeparyan\n")
    md.append(f"Auto-generated catalog of all public repos for "
              f"[@{user}](https://github.com/{user}) so AI (and future-you) can understand "
              f"the projects at a glance. Regenerate with `python scripts/gh_catalog.py`.\n")
    md.append(f"**{len(repos)} repos** · {len(originals)} original · {len(forks)} forks · "
              f"generated {date.today()}\n")
    md.append("**Languages (originals):** " +
              ", ".join(f"{l} ({c})" for l, c in langs.most_common() if l != "—") + "\n")

    cat_order = ["🤖 AI / ML / GenAI", "🌐 Web / Full-Stack",
                 "📟 IoT / Embedded / Hardware", "📱 Mobile", "📊 Data / Notebooks",
                 "🎓 Learning / Practice", "🗂️ Other / Misc"]
    md.append("## 📇 Original projects\n")
    for cat in cat_order:
        rows = cats.get(cat)
        if not rows:
            continue
        md.append(f"### {cat}  ({len(rows)})\n")
        for r in sorted(rows, key=lambda x: (x.get("stargazers_count", 0),
                                             x.get("updated_at", "")), reverse=True):
            title, summ = summaries.get(r["name"], ("", ""))
            tree = trees.get(r["name"], "")
            desc = (r.get("description") or "").strip()
            blurb = desc or summ or title or (tree and "see contents below") or \
                "_no description / README_"
            meta = []
            if r.get("language"):
                meta.append(r["language"])
            if r.get("stargazers_count"):
                meta.append(f"⭐{r['stargazers_count']}")
            if r.get("homepage"):
                meta.append(f"[demo]({r['homepage']})")
            meta.append((r.get("updated_at") or "")[:7])
            md.append(f"- **[{r['name']}]({r['html_url']})** — {blurb}")
            md.append(f"  <br>`{' · '.join(m for m in meta if m)}`")
            if desc and summ and summ.lower() not in desc.lower() and len(summ) > len(desc):
                md.append(f"  <br>↳ {summ}")
            if tree:
                md.append(f"  <br>📂 {tree}")
        md.append("")

    # forks — brief
    md.append("## 🍴 Forks (external projects referenced)\n")
    md.append("_Repos forked from others — kept for reference, not original work._\n")
    for r in sorted(forks, key=lambda x: x.get("updated_at", ""), reverse=True):
        desc = (r.get("description") or "").strip()
        md.append(f"- [{r['name']}]({r['html_url']})" + (f" — {desc}" if desc else ""))
    md.append("")

    OUT.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"✅ Wrote {OUT.relative_to(ROOT).as_posix()} "
          f"({len(originals)} originals in {sum(1 for c in cats.values() if c)} categories)")


if __name__ == "__main__":
    main()
