#!/usr/bin/env python3
"""
🧠 Second Brain engine — the tooling behind Levels 2-5.

Pure standard-library by default (zero install). Semantic search will transparently
upgrade to real embeddings if `sentence-transformers` is installed (see requirements.txt).

Usage:
  python scripts/brain.py reindex        # L2  rebuild MEMORY.md index from notes
  python scripts/brain.py links          # L2/L4  report broken wiki-links + orphans
  python scripts/brain.py index          # L3  build the search index
  python scripts/brain.py search "query" # L3  semantic / keyword search
  python scripts/brain.py graph          # L4  build knowledge graph + Mermaid map
  python scripts/brain.py digest         # L5  daily digest (recent notes, open tasks)
  python scripts/brain.py sync           # L5  run reindex + index + graph + links

Run from the vault root (the folder containing CLAUDE.md).
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

# Windows consoles default to cp1252 and choke on emoji — force UTF-8 output.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass

# ---------------------------------------------------------------------------
# Paths & config
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent          # vault root
INDEX_DIR = ROOT / ".index"                            # generated machine artifacts (gitignored)
MAPS_DIR = ROOT / "maps"                               # human-readable artifacts (committed)

# Folders that hold real notes (PARA + journal + people + curated maps)
NOTE_DIRS = ["00-inbox", "01-projects", "02-areas", "03-resources",
             "04-archive", "daily", "people", "maps"]

# Files that are structure or auto-generated, not notes
SKIP_NAMES = {"README.md", "CLAUDE.md", "MEMORY.md", "LEVELS.md",
              "SCHEDULING.md", "knowledge-graph.md"}

WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:[#|][^\]]*)?\]\]")
FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
TASK_RE = re.compile(r"^\s*[-*]\s+\[ \]\s+(.*)$", re.MULTILINE)
WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]{2,}")

STOPWORDS = set("""the a an and or but for to of in on at by with from into is are was were be been
this that these those it its as if then than so such not no yes you your i me my we our they them their
he she his her will would can could should may might must do does did have has had get got make made
about above after again all am any because before being below between both during each few further here
how more most other own same some too very what which who whom why""".split())


# ---------------------------------------------------------------------------
# Note model
# ---------------------------------------------------------------------------
class Note:
    def __init__(self, path: Path):
        self.path = path
        self.slug = path.stem
        self.rel = path.relative_to(ROOT).as_posix()
        self.folder = path.relative_to(ROOT).parts[0]
        self.raw = path.read_text(encoding="utf-8", errors="replace")
        self.meta = parse_frontmatter(self.raw)
        self.body = FRONTMATTER_RE.sub("", self.raw, count=1).strip()
        self.links = [normalize_slug(m) for m in WIKILINK_RE.findall(self.raw)]

    @property
    def title(self) -> str:
        return self.meta.get("title") or first_heading(self.body) or self.slug

    @property
    def type(self) -> str:
        return self.meta.get("type") or {
            "01-projects": "project", "02-areas": "area", "03-resources": "resource",
            "04-archive": "archived", "daily": "daily", "people": "person",
            "00-inbox": "capture",
        }.get(self.folder, "note")

    @property
    def tags(self) -> list[str]:
        t = self.meta.get("tags")
        return t if isinstance(t, list) else ([t] if t else [])

    @property
    def hook(self) -> str:
        """A one-line description for the index."""
        for line in self.body.splitlines():
            s = line.strip()
            if s and not s.startswith("#") and not s.startswith("<!--") and not s.startswith("---"):
                s = re.sub(r"^\*\*.*?:\*\*\s*", "", s)        # drop "**Label:** " prefixes
                return (s[:117] + "…") if len(s) > 118 else s
        return self.title

    def mtime(self) -> float:
        u = self.meta.get("updated") or self.meta.get("created")
        if u:
            try:
                return datetime.strptime(str(u), "%Y-%m-%d").timestamp()
            except ValueError:
                pass
        return self.path.stat().st_mtime


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def normalize_slug(s: str) -> str:
    return s.strip().lower().replace(" ", "-")


def first_heading(body: str) -> str | None:
    for line in body.splitlines():
        if line.startswith("#"):
            return line.lstrip("#").strip().lstrip("🧠📚🎯🔄📦📥👥📅🤝👤📋🗂️ ").strip()
    return None


def parse_frontmatter(raw: str) -> dict:
    """Tiny YAML-subset parser: key: value, inline [a, b] lists, and - item lists."""
    m = FRONTMATTER_RE.match(raw)
    if not m:
        return {}
    meta: dict = {}
    key = None
    for line in m.group(1).splitlines():
        if not line.strip():
            continue
        if re.match(r"^\s*-\s+", line) and key:                 # block list item
            meta.setdefault(key, [])
            if isinstance(meta[key], list):
                meta[key].append(line.strip()[2:].strip().strip("'\""))
            continue
        if ":" in line:
            k, _, v = line.partition(":")
            key = k.strip()
            v = v.strip()
            if v.startswith("[") and v.endswith("]"):
                items = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
                meta[key] = items
            elif v == "":
                meta[key] = []                                  # may be filled by block list
            else:
                meta[key] = v.strip("'\"")
    return meta


def load_notes() -> list[Note]:
    notes: list[Note] = []
    for d in NOTE_DIRS:
        folder = ROOT / d
        if not folder.exists():
            continue
        for p in sorted(folder.rglob("*.md")):
            if p.name in SKIP_NAMES:
                continue
            try:
                notes.append(Note(p))
            except Exception as e:                              # noqa: BLE001
                print(f"  ! skipped {p.name}: {e}", file=sys.stderr)
    return notes


def tokenize(text: str) -> list[str]:
    return [w.lower() for w in WORD_RE.findall(text) if w.lower() not in STOPWORDS]


# ---------------------------------------------------------------------------
# L2 — reindex MEMORY.md
# ---------------------------------------------------------------------------
SECTIONS = [
    ("## 🎯 Projects (active, with a deadline)", lambda n: n.folder == "01-projects"),
    ("## 🔄 Areas (ongoing responsibilities)", lambda n: n.folder == "02-areas"),
    ("## 📚 Resources (topics & reference)", lambda n: n.folder == "03-resources"),
    ("## 👥 People", lambda n: n.folder == "people"),
    ("## 📦 Archive", lambda n: n.folder == "04-archive"),
]


def cmd_reindex(_args):
    notes = load_notes()
    out = ["# 🗂️ MEMORY — Master Index", "",
           "_Auto-generated by `python scripts/brain.py reindex`. "
           "The wiki/context layer (Level 2): one line per note so recall has a map._", ""]
    for header, pred in SECTIONS:
        out.append(header)
        rows = [n for n in notes if pred(n)]
        if rows:
            for n in sorted(rows, key=lambda x: x.title.lower()):
                out.append(f"- [[{n.slug}]] — {n.hook}")
        else:
            out.append("_None yet._")
        out.append("")
    inbox = [n for n in notes if n.folder == "00-inbox"]
    out += ["---", "",
            f"**Inbox:** {len(inbox)} unfiled item(s) — run `organize-inbox`." if inbox
            else "**Inbox:** empty ✅", "",
            f"_Indexed {len(notes)} notes on {date.today()}._"]
    (ROOT / "MEMORY.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"🗂️  Reindexed {len(notes)} notes → MEMORY.md")


# ---------------------------------------------------------------------------
# L2/L4 — link check
# ---------------------------------------------------------------------------
def cmd_links(_args):
    notes = load_notes()
    slugs = {n.slug for n in notes}
    inbound = defaultdict(set)
    broken = defaultdict(set)
    for n in notes:
        for link in n.links:
            if link in slugs:
                inbound[link].add(n.slug)
            elif link != n.slug:
                broken[link].add(n.slug)
    orphans = [n.slug for n in notes
               if not inbound[n.slug] and not n.links and n.folder not in ("daily", "00-inbox")]

    print("🔗 Link report")
    print(f"   notes: {len(notes)}   links resolved: {sum(len(v) for v in inbound.values())}")
    if broken:
        print(f"\n   ⚠️  Broken / unwritten links ({len(broken)}) — referenced but no note exists:")
        for target, srcs in sorted(broken.items()):
            print(f"      [[{target}]]  ← {', '.join(sorted(srcs))}")
    else:
        print("   ✅ No broken links.")
    if orphans:
        print(f"\n   🝙 Orphans ({len(orphans)}) — no links in or out, consider connecting:")
        for o in sorted(orphans):
            print(f"      {o}")
    return {"broken": {k: sorted(v) for k, v in broken.items()}, "orphans": sorted(orphans)}


# ---------------------------------------------------------------------------
# L3 — search index + query
# ---------------------------------------------------------------------------
_EMBEDDER = None


def _get_embedder():
    """Return a sentence-transformers model if installed, else None (→ TF-IDF)."""
    global _EMBEDDER
    if _EMBEDDER == "missing":
        return None
    if _EMBEDDER is None:
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore
            _EMBEDDER = SentenceTransformer("all-MiniLM-L6-v2")
        except Exception:  # noqa: BLE001  (not installed / offline)
            _EMBEDDER = "missing"
            return None
    return _EMBEDDER


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))  # vectors are pre-normalized


def _build_tfidf(notes):
    docs = []
    df = Counter()
    for n in notes:
        toks = tokenize(n.title + " " + " ".join(n.tags) + " " + n.body)
        tf = Counter(toks)
        docs.append((n, tf))
        df.update(tf.keys())
    N = max(len(docs), 1)
    idf = {t: math.log((N + 1) / (c + 1)) + 1 for t, c in df.items()}
    vectors = []
    for n, tf in docs:
        vec = {t: (1 + math.log(c)) * idf.get(t, 0) for t, c in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        vectors.append({"slug": n.slug, "rel": n.rel, "title": n.title,
                        "vec": {t: v / norm for t, v in vec.items()}})
    return idf, vectors


def _norm(vec: list[float]) -> list[float]:
    n = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / n for v in vec]


def cmd_index(_args):
    notes = load_notes()
    INDEX_DIR.mkdir(exist_ok=True)
    model = _get_embedder()
    if model is not None:                                   # true semantic embeddings
        texts = [f"{n.title}\n{n.body[:2000]}" for n in notes]
        embs = model.encode(texts, normalize_embeddings=True)
        docs = [{"slug": n.slug, "rel": n.rel, "title": n.title, "emb": e.tolist()}
                for n, e in zip(notes, embs)]
        (INDEX_DIR / "index.json").write_text(
            json.dumps({"engine": "embeddings", "model": "all-MiniLM-L6-v2",
                        "built": str(datetime.now()), "docs": docs}, ensure_ascii=False),
            encoding="utf-8")
        print(f"🔎 Indexed {len(docs)} notes (semantic embeddings) → .index/index.json")
        return
    idf, vectors = _build_tfidf(notes)                     # zero-dependency fallback
    (INDEX_DIR / "index.json").write_text(
        json.dumps({"engine": "tfidf", "built": str(datetime.now()),
                    "idf": idf, "docs": vectors}, ensure_ascii=False),
        encoding="utf-8")
    print(f"🔎 Indexed {len(vectors)} notes (tfidf keyword engine) → .index/index.json")
    print("   Tip: `pip install -r requirements.txt` to upgrade to semantic embeddings.")


def cmd_search(args):
    if not args:
        print('Usage: python scripts/brain.py search "your query"')
        return
    query = " ".join(args)
    idx_path = INDEX_DIR / "index.json"
    if not idx_path.exists():
        print("No index yet — building one…")
        cmd_index(None)
    data = json.loads(idx_path.read_text(encoding="utf-8"))
    scored = []
    if data.get("engine") == "embeddings":                 # semantic
        model = _get_embedder()
        if model is None:
            print("Index was built with embeddings but sentence-transformers is gone; "
                  "rebuild with `index`."); return
        q = model.encode([query], normalize_embeddings=True)[0].tolist()
        for doc in data["docs"]:
            scored.append((_cosine(q, doc["emb"]), doc))
    else:                                                   # tfidf keyword
        idf = data["idf"]
        qtf = Counter(tokenize(query))
        qvec = {t: (1 + math.log(c)) * idf.get(t, 0) for t, c in qtf.items()}
        qnorm = math.sqrt(sum(v * v for v in qvec.values())) or 1.0
        qvec = {t: v / qnorm for t, v in qvec.items()}
        for doc in data["docs"]:
            s = sum(qvec.get(t, 0) * w for t, w in doc["vec"].items())
            if s > 0:
                scored.append((s, doc))
    scored.sort(key=lambda x: x[0], reverse=True)

    print(f'🔎 Top matches for "{query}"  ({data.get("engine")} engine):\n')
    if not scored:
        print("   (nothing found — try `reindex`/`index`, or different words)")
        return
    for score, doc in scored[:8]:
        print(f"   {score:.3f}  {doc['title']}")
        print(f"          {doc['rel']}")


# ---------------------------------------------------------------------------
# L4 — knowledge graph
# ---------------------------------------------------------------------------
def cmd_graph(_args):
    notes = load_notes()
    slugs = {n.slug for n in notes}
    nodes, edges = [], []
    deg = Counter()
    for n in notes:
        nodes.append({"id": n.slug, "title": n.title, "type": n.type,
                      "folder": n.folder, "tags": n.tags})
        for link in n.links:
            if link in slugs and link != n.slug:
                edges.append({"from": n.slug, "to": link, "kind": "wiki-link"})
                deg[n.slug] += 1
                deg[link] += 1
        for tag in n.tags:
            edges.append({"from": n.slug, "to": f"tag:{tag}", "kind": "tag"})

    INDEX_DIR.mkdir(exist_ok=True)
    (INDEX_DIR / "graph.json").write_text(
        json.dumps({"nodes": nodes, "edges": edges, "built": str(datetime.now())},
                   ensure_ascii=False, indent=2), encoding="utf-8")

    # Human-readable Mermaid map (wiki-links only, capped for readability)
    MAPS_DIR.mkdir(exist_ok=True)
    wl = [e for e in edges if e["kind"] == "wiki-link"][:120]
    lines = ["# 🕸️ Knowledge Graph", "",
             f"_Auto-generated by `python scripts/brain.py graph` on {date.today()}._",
             f"_{len(nodes)} notes · {len(wl)} connections shown._", "",
             "```mermaid", "graph LR"]
    for e in wl:
        lines.append(f'  {e["from"].replace("-", "_")}["{e["from"]}"] --> '
                     f'{e["to"].replace("-", "_")}["{e["to"]}"]')
    lines.append("```")
    hubs = deg.most_common(10)
    if hubs:
        lines += ["", "## 🌟 Most-connected notes (hubs)", ""]
        lines += [f"- **{s}** — {c} connections" for s, c in hubs]
    (MAPS_DIR / "knowledge-graph.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"🕸️  Graph: {len(nodes)} nodes, {len(edges)} edges "
          f"→ .index/graph.json + maps/knowledge-graph.md")


# ---------------------------------------------------------------------------
# L5 — digest & sync
# ---------------------------------------------------------------------------
def cmd_digest(_args):
    notes = load_notes()
    now = datetime.now().timestamp()
    recent = sorted([n for n in notes if (now - n.mtime()) < 7 * 86400],
                    key=lambda n: n.mtime(), reverse=True)
    tasks = []
    for n in notes:
        for t in TASK_RE.findall(n.raw):
            tasks.append((n.slug, t.strip()))
    inbox = [n for n in notes if n.folder == "00-inbox"]

    print(f"📰 Daily digest — {date.today()}\n")
    print(f"   📥 Inbox: {len(inbox)} unfiled")
    print(f"   🆕 Touched in last 7 days: {len(recent)}")
    for n in recent[:8]:
        print(f"      · {n.title}  ({n.rel})")
    print(f"\n   ✅ Open tasks: {len(tasks)}")
    for slug, t in tasks[:12]:
        print(f"      [ ] {t}   ({slug})")
    if len(tasks) > 12:
        print(f"      … +{len(tasks) - 12} more")


def cmd_sync(_args):
    print("🔄 Syncing second brain…\n")
    cmd_reindex(None); print()
    cmd_index(None); print()
    cmd_graph(None); print()
    cmd_links(None)
    print("\n✅ Sync complete.")


# ---------------------------------------------------------------------------
COMMANDS = {
    "reindex": cmd_reindex, "links": cmd_links, "index": cmd_index,
    "search": cmd_search, "graph": cmd_graph, "digest": cmd_digest, "sync": cmd_sync,
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(0 if len(sys.argv) < 2 else 2)
    COMMANDS[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    main()
