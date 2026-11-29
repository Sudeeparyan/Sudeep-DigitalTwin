"""The Knowledge Vault service: keep the owner and public indexes in step with the vault (SDT-JRV-002).

- :class:`Memory` belongs to the owner: it reads the vault, captures into it, and writes both indexes.
- :class:`PublicMemory` is what a visitor's request gets: it holds the public index and nothing else, so a visitor
  path has no object through which an owner note could be reached.

The watcher re-scans the vault every ``memory_sync_s`` seconds, so notes written by other tools (the ``/watch`` skill,
a phone sync) become searchable within a minute. The embedder (an Ollama embedding model, Tier 1) is optional: until
one answers, search is keyword-only; when one appears, the next sync re-embeds every note.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from ..core.settings import Settings
from .index import MemoryIndex, NoteHit
from .notes import OWNER, PUBLIC
from .vault import Vault

log = logging.getLogger("jarvis.memory")
OWNER_INDEX, PUBLIC_INDEX = "owner_index.sqlite3", "public_index.sqlite3"
EMBEDDER_RECHECK_S = 600.0


def probe_embedder(settings: Settings) -> Any:
    """An Ollama embedder if one answers with the configured model, else ``None`` (keyword search only)."""
    if not settings.embed_model:
        return None
    from openjarvis.connectors.embeddings import OllamaEmbedder

    embedder = OllamaEmbedder(model=settings.embed_model, host=settings.ollama_host, timeout=30.0)
    return embedder if embedder.is_available() else None


class PublicMemory:
    """Search over public notes only: the one memory object a visitor's request may touch."""

    def __init__(self, index: MemoryIndex, lock: threading.RLock) -> None:
        self._index = index
        self._lock = lock

    def search(self, query: str, k: int = 5) -> list[NoteHit]:
        with self._lock:
            return self._index.search(query, k)

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return self._index.stats()


class Memory:
    def __init__(self, settings: Settings, *, embedder: Any = None, probe: Callable[[Settings], Any] = probe_embedder,
                 clock: Callable[[], float] = time.time) -> None:
        self.settings = settings
        self.vault = Vault(settings.vault, timezone=settings.timezone)
        home = settings.home.resolve()
        self._probe = probe
        self._clock = clock
        self._lock = threading.RLock()
        if embedder is None:
            embedder = probe(settings)
        self._probed_at = clock()
        self.owner = MemoryIndex(home / OWNER_INDEX, scope=OWNER, embedder=embedder)
        self.public = MemoryIndex(home / PUBLIC_INDEX, scope=PUBLIC, embedder=embedder)
        self.public_view = PublicMemory(self.public, self._lock)
        self.last_sync: dict[str, Any] | None = None
        self._stop: threading.Event | None = None
        self._thread: threading.Thread | None = None

    # ------------------------------------------------------------------ sync
    def _maybe_reprobe(self) -> None:
        if self.owner.embedder is not None or self._clock() - self._probed_at < EMBEDDER_RECHECK_S:
            return
        embedder = self._probe(self.settings)  # outside the lock: a closed port can take seconds on Windows
        self._probed_at = self._clock()
        if embedder is not None:
            with self._lock:
                self.owner.set_embedder(embedder)
                self.public.set_embedder(embedder)
            log.info("memory: embedder %s answered; notes will be re-embedded", embedder.model_version)

    def sync(self) -> dict[str, Any]:
        """Bring both indexes in line with the vault. Safe to run any time; unchanged notes cost one hash each."""
        self._maybe_reprobe()
        started = time.perf_counter()
        counts = {"indexed": 0, "unchanged": 0, "removed": 0, "public": 0, "made_private": 0, "errors": []}
        with self._lock:
            owner_known, public_known = self.owner.known(), self.public.known()
            seen: set[str] = set()
            compact = {OWNER: False, PUBLIC: False}
            for path in self.vault.note_paths():
                try:
                    note = self.vault.read(path)
                except OSError as e:  # being written or locked by another program: the next pass gets it
                    counts["errors"].append(f"{path.name}: {e.__class__.__name__}")
                    continue
                seen.add(note.rel)
                if owner_known.get(note.rel) != (note.digest, self.owner.embed_version):
                    self.owner.upsert(note)
                    counts["indexed"] += 1
                else:
                    counts["unchanged"] += 1
                if note.visibility == PUBLIC:
                    counts["public"] += 1
                    if public_known.get(note.rel) != (note.digest, self.public.embed_version):
                        self.public.upsert(note)
                elif note.rel in public_known:
                    compact[PUBLIC] |= self.public.remove(note.rel, compact=False)
                    counts["made_private"] += 1
            for rel in set(owner_known) - seen:
                compact[OWNER] |= self.owner.remove(rel, compact=False)
                counts["removed"] += 1
            for rel in set(public_known) - seen:
                compact[PUBLIC] |= self.public.remove(rel, compact=False)
            for scope, index in ((OWNER, self.owner), (PUBLIC, self.public)):
                if compact[scope]:  # once per pass: removed text leaves no trace in the file
                    index.compact()
        counts["ms"] = round((time.perf_counter() - started) * 1000, 1)
        counts["at"] = datetime.now().astimezone().isoformat(timespec="seconds")
        self.last_sync = counts
        return counts

    # ------------------------------------------------------------------ capture
    def _index_one(self, path: Path) -> dict[str, Any]:
        note = self.vault.read(path)
        self.owner.upsert(note)
        if note.visibility == PUBLIC:  # never for an inbox capture, but a capture tool might write elsewhere one day
            self.public.upsert(note)
        return {"path": note.rel, "title": note.title, "visibility": note.visibility, "indexed": True}

    def capture(self, text: str, *, title: str | None = None, tags=(), source: str = "jarvis") -> dict[str, Any]:
        started = time.perf_counter()
        with self._lock:
            path = self.vault.capture(text, title=title, tags=tags, source=source)
            out = self._index_one(path)
        out["ms"] = round((time.perf_counter() - started) * 1000, 1)
        return out

    def capture_voice(self, audio: bytes, suffix: str, *, title: str | None = None,
                      transcribe: Callable[[Path], str] | None = None) -> dict[str, Any]:
        """Keep the audio in the vault, transcribe it on this machine, and capture the transcript (R25: local)."""
        from ..ingest.voice import TranscribeError, save_audio
        from ..ingest.voice import transcribe as local_transcribe

        started = time.perf_counter()
        with self._lock:
            audio_path = save_audio(self.vault, audio, suffix)
        audio_rel = audio_path.relative_to(self.vault.root / "00-inbox").as_posix()
        try:  # slow (seconds to minutes): outside the lock, so search keeps answering
            text, reason = (transcribe or (lambda p: local_transcribe(p, self.settings)))(audio_path), ""
        except TranscribeError as e:
            text, reason = "", str(e)
        body = text.strip() or (f"Transcript pending: {reason or 'no speech found'}. "
                                f"The recording is kept next to this note: {audio_rel}")
        with self._lock:
            path = self.vault.capture(body, title=title or ("Voice note: " + (text.strip()[:60] or "untranscribed")),
                                      tags=["voice"], source="voice",
                                      extra={"audio": audio_rel, "transcript": "local" if text.strip() else "pending"})
            out = self._index_one(path)
        out.update(audio=audio_rel, transcribed=bool(text.strip()), reason=reason,
                   ms=round((time.perf_counter() - started) * 1000, 1))
        return out

    # ------------------------------------------------------------------ search
    def search(self, query: str, k: int = 5) -> list[NoteHit]:
        with self._lock:
            return self.owner.search(query, k)

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {"vault": str(self.vault.root), "owner": self.owner.stats(), "public": self.public.stats(),
                    "last_sync": self.last_sync, "watching_every_s": self.settings.memory_sync_s if self._thread else 0}

    # ------------------------------------------------------------------ watcher
    def start_watch(self, every_s: float | None = None) -> None:
        every = self.settings.memory_sync_s if every_s is None else every_s
        if every <= 0 or self._thread is not None:
            return
        self._stop = threading.Event()

        def loop() -> None:
            assert self._stop is not None
            while not self._stop.wait(every):
                try:
                    self.sync()
                except Exception:  # noqa: BLE001 - the watcher must outlive one bad pass
                    log.exception("memory: sync failed")

        self._thread = threading.Thread(target=loop, name="jarvis-vault-watch", daemon=True)
        self._thread.start()

    def stop_watch(self) -> None:
        if self._stop is not None:
            self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=10)
        self._thread = self._stop = None

    def close(self) -> None:
        self.stop_watch()
        with self._lock:
            self.owner.close()
            self.public.close()
