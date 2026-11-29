"""One physical search index: OpenJarvis's ``KnowledgeStore`` + ``HybridSearch``, plus notes and graph links.

Each index is its own SQLite file (RES-001 B-12): the owner index holds every note, the public index only public
notes, so a visitor's search cannot reach an owner chunk however its query is written. Chunks come from OpenJarvis's
fence-aware ``chunk_markdown``; search is BM25 (FTS5, porter stemming) and, once an embedder answers, dense cosine
fused with Reciprocal Rank Fusion (``HybridSearch``).

Deleting is thorough: ``secure_delete`` zeroes freed pages, and :meth:`MemoryIndex.compact` merges the full-text index
and vacuums the file, so a note taken out of an index leaves none of its words behind in it.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .notes import VaultNote, brain

SOURCE = "vault"
CHUNK_CHARS = 1500
CONTEXT_CHARS = 1500
GENERIC_TAGS = frozenset({"daily", "capture", "idea", "link", "moc", "watched", "video"})
_EXTRA_STOPWORDS = {"did", "does", "what", "whats", "when", "where", "which", "who", "how", "why", "my", "mine", "i",
                    "me", "much", "many", "long", "tell", "remind", "know", "about", "anything", "something"}

_DDL = """
CREATE TABLE IF NOT EXISTS vault_notes (
    rel           TEXT PRIMARY KEY,
    slug          TEXT NOT NULL,
    title         TEXT NOT NULL,
    folder        TEXT NOT NULL,
    type          TEXT NOT NULL,
    tags          TEXT NOT NULL,
    created       TEXT NOT NULL,
    digest        TEXT NOT NULL,
    embed_version TEXT NOT NULL,
    chunks        INTEGER NOT NULL,
    indexed_at    REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_vn_slug ON vault_notes(slug);
CREATE TABLE IF NOT EXISTS vault_links (src TEXT NOT NULL, dst_slug TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_vl_src ON vault_links(src);
CREATE INDEX IF NOT EXISTS idx_vl_dst ON vault_links(dst_slug);
CREATE TABLE IF NOT EXISTS vault_tags (rel TEXT NOT NULL, tag TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_vt_rel ON vault_tags(rel);
CREATE INDEX IF NOT EXISTS idx_vt_tag ON vault_tags(tag);
"""


def query_terms(query: str) -> list[str]:
    """Words worth matching: SecondBrain's stopwords and question words dropped, numbers kept."""
    stop = brain().STOPWORDS | _EXTRA_STOPWORDS
    words = [w.lower() for w in re.findall(r"\w+", query)]
    return list(dict.fromkeys(w for w in words if w not in stop and (len(w) > 1 or w.isdigit())))


@dataclass
class NoteHit:
    rel: str
    title: str
    folder: str
    score: float
    snippet: str
    text: str                       # the best-matching chunk, for an answer's context
    related: dict[str, list[dict[str, str]]] = field(default_factory=dict)

    def to_dict(self, *, with_text: bool = False) -> dict[str, Any]:
        d = {"path": self.rel, "title": self.title, "folder": self.folder, "score": round(self.score, 5),
             "snippet": self.snippet, "related": self.related}
        if with_text:
            d["text"] = self.text
        return d


class MemoryIndex:
    def __init__(self, path: Path, *, scope: str, embedder: Any = None) -> None:
        from openjarvis.connectors.store import KnowledgeStore

        self.path = Path(path)
        self.scope = scope
        self.store = KnowledgeStore(self.path)
        self._conn = self.store._conn  # KnowledgeStore keeps one connection; HybridSearch reads it the same way
        self._conn.execute("PRAGMA secure_delete=ON")
        self._conn.executescript(_DDL)
        self._conn.commit()
        self.embedder = None
        self.set_embedder(embedder)

    # ------------------------------------------------------------------ setup
    def set_embedder(self, embedder: Any) -> None:
        from openjarvis.connectors.hybrid_search import HybridSearch

        self.embedder = embedder
        self.search_engine = HybridSearch(self.store, embedder)

    @property
    def embed_version(self) -> str:
        return getattr(self.embedder, "model_version", "") if self.embedder is not None else ""

    def close(self) -> None:
        self.store.close()

    # ------------------------------------------------------------------ writing
    def known(self) -> dict[str, tuple[str, str]]:
        """``{rel: (digest, embed_version)}`` for every indexed note."""
        rows = self._conn.execute("SELECT rel, digest, embed_version FROM vault_notes").fetchall()
        return {r[0]: (r[1], r[2]) for r in rows}

    def upsert(self, note: VaultNote) -> int:
        """(Re)index one note; returns its chunk count. The notes row is written last, so a crash means a redo."""
        from openjarvis.tools.storage.dense import chunk_markdown

        self.remove(note.rel, compact=False)
        tag_line = f"\n\nTags: {', '.join(note.tags)}" if note.tags else ""
        pieces = [c.content for c in chunk_markdown(note.body, source=note.rel, max_section_chars=CHUNK_CHARS)]
        if not pieces:
            pieces = [note.title]
        meta = {"folder": note.folder, "tags": list(note.tags), "visibility": note.visibility, "scope": self.scope}
        version = self.embed_version
        for i, piece in enumerate(pieces):
            content = piece + tag_line
            blob = self.embedder.embed(f"{note.title}\n{content}") if self.embedder is not None else None
            self.store.store(content, source=SOURCE, source_id=note.rel, doc_id=note.rel, doc_type=note.type,
                             title=note.title, timestamp=note.created, url=note.rel, metadata=meta, chunk_index=i,
                             content_hash=hashlib.sha256(content.encode("utf-8")).hexdigest(), embedding=blob,
                             embedding_model_version=version if blob else "")
        with self._conn:
            self._conn.executemany("INSERT INTO vault_links (src, dst_slug) VALUES (?, ?)",
                                   [(note.rel, s) for s in note.links if s != note.slug])
            self._conn.executemany("INSERT INTO vault_tags (rel, tag) VALUES (?, ?)", [(note.rel, t) for t in note.tags])
            self._conn.execute(
                "INSERT INTO vault_notes (rel, slug, title, folder, type, tags, created, digest, embed_version, chunks,"
                " indexed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (note.rel, note.slug, note.title, note.folder, note.type, json.dumps(list(note.tags)), note.created,
                 note.digest, version, len(pieces), time.time()))
        return len(pieces)

    def remove(self, rel: str, *, compact: bool = True) -> bool:
        existed = self.store.delete(rel)
        with self._conn:
            cur = self._conn.execute("DELETE FROM vault_notes WHERE rel = ?", (rel,))
            self._conn.execute("DELETE FROM vault_links WHERE src = ?", (rel,))
            self._conn.execute("DELETE FROM vault_tags WHERE rel = ?", (rel,))
        if compact and (existed or cur.rowcount):
            self.compact()
        return bool(existed or cur.rowcount)

    def compact(self) -> None:
        """Leave no trace of removed text: merge the FTS segments, then rewrite the file and its write-ahead log."""
        self._conn.execute("INSERT INTO knowledge_fts(knowledge_fts) VALUES('optimize')")
        self._conn.commit()
        self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        self._conn.execute("VACUUM")
        self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    # ------------------------------------------------------------------ reading
    def search(self, query: str, k: int = 5) -> list[NoteHit]:
        terms = query_terms(query)
        if not terms:
            return []
        raw = self.search_engine.search(" ".join(terms), limit=max(20, k * 6))
        best: dict[str, Any] = {}
        for hit in raw:
            if hit.score <= 0:  # HybridSearch's "nothing matched, here is the newest" fallback is not an answer
                continue
            if hit.document_id not in best:
                best[hit.document_id] = hit
        top = sorted(best.values(), key=lambda h: -h.score)[:k]
        if not top:
            return []
        texts = dict(self._conn.execute(
            f"SELECT id, content FROM knowledge_chunks WHERE id IN ({','.join('?' for _ in top)})",
            [h.chunk_id for h in top]).fetchall())
        folders = dict(self._conn.execute(
            f"SELECT rel, folder FROM vault_notes WHERE rel IN ({','.join('?' for _ in top)})",
            [h.document_id for h in top]).fetchall())
        return [NoteHit(rel=h.document_id, title=h.title, folder=folders.get(h.document_id, ""), score=h.score,
                        snippet=h.content_snippet[:300], text=(texts.get(h.chunk_id) or "")[:CONTEXT_CHARS],
                        related=self.related(h.document_id)) for h in top]

    def related(self, rel: str, limit: int = 5) -> dict[str, list[dict[str, str]]]:
        """The note's graph neighbours inside this index: wiki-links out, backlinks in, shared specific tags."""
        row = self._conn.execute("SELECT slug FROM vault_notes WHERE rel = ?", (rel,)).fetchone()
        if row is None:
            return {"links": [], "backlinks": [], "same_tags": []}
        slug = row[0]
        links = self._conn.execute(
            "SELECT DISTINCT n.rel, n.title FROM vault_links l JOIN vault_notes n ON n.slug = l.dst_slug "
            "WHERE l.src = ? AND n.rel != ? ORDER BY n.rel LIMIT ?", (rel, rel, limit)).fetchall()
        back = self._conn.execute(
            "SELECT DISTINCT n.rel, n.title FROM vault_links l JOIN vault_notes n ON n.rel = l.src "
            "WHERE l.dst_slug = ? AND n.rel != ? ORDER BY n.rel LIMIT ?", (slug, rel, limit)).fetchall()
        generic = ",".join("?" for _ in GENERIC_TAGS)
        same = self._conn.execute(
            f"SELECT n.rel, n.title, COUNT(*) AS c FROM vault_tags a JOIN vault_tags b ON a.tag = b.tag "
            f"JOIN vault_notes n ON n.rel = b.rel WHERE a.rel = ? AND b.rel != ? AND a.tag NOT IN ({generic}) "
            f"GROUP BY n.rel ORDER BY c DESC, n.rel LIMIT ?", (rel, rel, *GENERIC_TAGS, limit)).fetchall()
        as_list = lambda rows: [{"path": r[0], "title": r[1]} for r in rows]  # noqa: E731
        return {"links": as_list(links), "backlinks": as_list(back), "same_tags": as_list(same)}

    def stats(self) -> dict[str, Any]:
        by_folder = dict(self._conn.execute("SELECT folder, COUNT(*) FROM vault_notes GROUP BY folder").fetchall())
        notes = sum(by_folder.values())
        embedded = self._conn.execute("SELECT COUNT(*) FROM knowledge_chunks WHERE embedding IS NOT NULL").fetchone()[0]
        return {"scope": self.scope, "notes": notes, "chunks": self.store.count(), "embedded_chunks": embedded,
                "by_folder": by_folder, "search": "hybrid (BM25 + vectors)" if self.embedder else "keyword (BM25)"}
