"""Start Jarvis: register our engines, then build OpenJarvis's app around the router (SDT-JRV-001).

OpenJarvis has no plugin system (RES-001 §0.2): our registrations must run before OpenJarvis looks anything up, so
this launcher, not ``jarvis serve``, starts the service.

    python -m app serve            # http://127.0.0.1:8040 (loopback only until SDT-PRV-001 brings passkeys)
    python -m app ask "question" [--policy quick|deep|research|background] [--as-visitor] [--no-memory]
    python -m app capture "a thought" [--title T] [--tag t ...]     # into the vault inbox, searchable at once
    python -m app search "words" [--as-visitor] [-k 5]
    python -m app sync             # re-scan the vault into the owner and public indexes
    python -m app status
    python -m app token            # where the owner token is, for clients on this machine
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from typing import Callable, Sequence

from .budget import DailyLedger
from .owner import TOKEN_FILE, Caller, load_or_create_token
from .settings import Settings

TierFactory = Callable[[Settings, DailyLedger], list]


def prepare_environment(settings: Settings) -> None:
    home = settings.ensure_home()
    os.environ["OPENJARVIS_HOME"] = str(home / "openjarvis")  # OpenJarvis's own state: outside the repo too
    os.environ.setdefault("OPENJARVIS_NO_UPDATE_CHECK", "1")    # no PyPI poll (RES-001 §0.10)


def build_tiers(settings: Settings, ledger: DailyLedger) -> list:
    from openjarvis.engine.ollama import OllamaEngine

    from ..providers import antigravity_cli, claude_cli
    from ..providers.cloud import BudgetedCloudEngine
    from ..providers.hybrid_router import AGY, CLAUDE, CLOUD, LOCAL, Tier

    return [
        Tier(LOCAL, OllamaEngine(host=settings.ollama_host, timeout=settings.cli_timeout_s),
             lambda policy: settings.local_model),
        Tier(CLAUDE, claude_cli.ClaudeCLIEngine(settings),
             lambda policy: claude_cli.PREFIX + settings.claude_models[policy]),
        Tier(AGY, antigravity_cli.AntigravityCLIEngine(settings),
             lambda policy: antigravity_cli.PREFIX + (settings.agy_model or "default")),
        Tier(CLOUD, BudgetedCloudEngine(settings, ledger), lambda policy: settings.cloud_model),
    ]


def build_router(settings: Settings, ledger: DailyLedger, tiers: TierFactory | None = None,
                 clock: Callable[[], float] = time.time):
    from ..providers.hybrid_router import CLOUD, HybridRouterEngine

    def record(tier: str, result: dict) -> None:
        if tier != CLOUD:  # Tier 4 books its real cost itself; the others are free per call
            ledger.note(tier, result.get("notional_cost_usd") or 0.0, (result.get("usage") or {}).get("total_tokens", 0))

    return HybridRouterEngine((tiers or build_tiers)(settings, ledger), claude_reserve=settings.claude_reserve,
                              public_cloud=settings.public_cloud, clock=clock, on_result=record)


def open_memory(settings: Settings):
    """The Knowledge Vault, or ``None`` with a logged reason if the vault may not be opened (e.g. not git-ignored)."""
    from ..memory.service import Memory
    from ..memory.vault import VaultError

    try:
        return Memory(settings)
    except VaultError as e:
        logging.getLogger("jarvis.memory").error("memory is off: %s", e)
        return None


def build_app(settings: Settings | None = None, *, tiers: TierFactory | None = None,
              clock: Callable[[], float] = time.time, memory: bool = True, watch: bool = False):
    settings = settings or Settings.from_env()
    prepare_environment(settings)
    from openjarvis.server.app import create_app

    from ..memory.routes import router as memory_routes
    from .api import router as jarvis_routes

    home = settings.home.resolve()
    token = load_or_create_token(home)
    ledger = DailyLedger(home / "budget.sqlite3", cap_usd=settings.daily_cap_usd, tz=settings.timezone, clock=clock)
    hybrid = build_router(settings, ledger, tiers, clock)
    # The owner token doubles as OpenJarvis's API key: every /v1 and /api route, ours and OpenJarvis's, needs it.
    app = create_app(hybrid, "sdt/quick", engine_name="sdt_hybrid", api_key=token)
    app.state.jarvis_router = hybrid
    app.state.jarvis_ledger = ledger
    app.state.jarvis_owner_token = token
    app.state.jarvis_settings = settings
    vault = open_memory(settings) if memory else None
    app.state.jarvis_memory = vault
    app.state.jarvis_public_memory = vault.public_view if vault is not None else None  # visitors: public index only
    if vault is not None:
        vault.sync()
        if watch:
            vault.start_watch()
    app.include_router(jarvis_routes)
    app.include_router(memory_routes)

    import importlib
    import importlib.util

    for pkg in ("ledger", "persona", "simulation", "video", "privacy", "daemon", "ws", "agents", "agents.studio", "improve"):
        pkg_name = f"app.{pkg}"
        mod_name = f"{pkg_name}.routes"
        if importlib.util.find_spec(pkg_name) is not None and importlib.util.find_spec(mod_name) is not None:
            mod = importlib.import_module(mod_name)
            if hasattr(mod, "register"):
                mod.register(app)
            elif hasattr(mod, "router"):
                app.include_router(mod.router)

    from fastapi.responses import JSONResponse

    from ..providers.errors import NoTierAvailable

    @app.exception_handler(NoTierAvailable)
    async def _no_tier(request, exc: NoTierAvailable):  # OpenJarvis's own routes too: a clear 503, not a crash
        return JSONResponse(status_code=503, content={"detail": {
            "message": str(exc), "attempts": [{"tier": t, "reason": r} for t, r in exc.attempts]}})

    return app


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="python -m app", description="Jarvis (jarvis-core, SDT-JRV-001)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    serve = sub.add_parser("serve", help="run the API on 127.0.0.1")
    serve.add_argument("--port", type=int)
    ask = sub.add_parser("ask", help="ask once, as the owner, through the router")
    ask.add_argument("prompt")
    ask.add_argument("--policy", default="quick", choices=["quick", "deep", "research", "background"])
    ask.add_argument("--as-visitor", action="store_true")
    ask.add_argument("--no-memory", action="store_true", help="answer without the vault")
    cap = sub.add_parser("capture", help="capture a thought into the vault inbox")
    cap.add_argument("text")
    cap.add_argument("--title")
    cap.add_argument("--tag", action="append", default=[])
    find = sub.add_parser("search", help="search the vault (the public index with --as-visitor)")
    find.add_argument("query")
    find.add_argument("-k", type=int, default=5)
    find.add_argument("--as-visitor", action="store_true")
    sub.add_parser("sync", help="re-scan the vault into both indexes")
    sub.add_parser("status", help="each tier, today's spend and the memory indexes")
    sub.add_parser("token", help="where the owner token is kept")
    a = ap.parse_args(argv)

    settings = Settings.from_env()
    prepare_environment(settings)
    home = settings.home.resolve()
    if a.cmd == "token":
        load_or_create_token(home)
        print(f"owner token: {home / TOKEN_FILE}\nsend it as 'Authorization: Bearer <token>' from this machine only")
        return 0
    if a.cmd == "serve":
        import uvicorn
        logging.basicConfig(level=logging.INFO)
        uvicorn.run(build_app(settings, watch=True), host="127.0.0.1", port=a.port or settings.port, log_level="info")
        return 0

    memory = open_memory(settings)
    if memory is not None and a.cmd != "sync":
        memory.sync()  # cheap when nothing changed: one hash per note
    if a.cmd in ("capture", "search", "sync"):
        if memory is None:
            print("the knowledge vault is not open (see the error above)", file=sys.stderr)
            return 4
        from ..memory.vault import VaultError
        try:
            if a.cmd == "capture":
                print(json.dumps(memory.capture(a.text, title=a.title, tags=a.tag, source="jarvis-cli"), indent=1))
            elif a.cmd == "sync":
                print(json.dumps(memory.sync(), indent=1))
            else:
                hits = memory.public_view.search(a.query, a.k) if a.as_visitor else memory.search(a.query, a.k)
                print(json.dumps({"scope": "public" if a.as_visitor else "owner",
                                  "hits": [h.to_dict() for h in hits]}, indent=1, ensure_ascii=False))
        except VaultError as e:
            print(f"refused: {e}", file=sys.stderr)
            return 2
        finally:
            memory.close()
        return 0

    from ..providers.errors import NoTierAvailable
    from .api import MEMORY_HITS, build_messages

    ledger = DailyLedger(home / "budget.sqlite3", cap_usd=settings.daily_cap_usd, tz=settings.timezone)
    hybrid = build_router(settings, ledger)
    if a.cmd == "status":
        print(json.dumps({"router": hybrid.status(), "budget": ledger.summary(),
                          "memory": memory.status() if memory is not None else None}, indent=1))
        if memory is not None:
            memory.close()
        return 0
    caller = Caller(owner=False, via="cli-visitor") if a.as_visitor else Caller(owner=True, via="cli-owner")
    hits = []
    if memory is not None and not a.no_memory:
        hits = (memory.search if caller.owner else memory.public_view.search)(a.prompt, MEMORY_HITS)
    messages = build_messages(a.prompt, hits)
    started = time.monotonic()
    try:
        result = hybrid.generate(messages, model=f"sdt/{a.policy}", jarvis_caller=caller)
    except NoTierAvailable as e:
        print(f"no answer: {e}", file=sys.stderr)
        return 3
    finally:
        if memory is not None:
            memory.close()
    print(result["content"], flush=True)  # the answer first, then the route summary on stderr
    skipped = "; ".join(f"{t}: {r}" for t, r in result["attempts"]) or "none"
    cited = "; ".join(f"[{i}] {h.rel}" for i, h in enumerate(hits, 1)) or "none"
    print(f"\n[{result['tier']} · {result.get('model')} · {time.monotonic() - started:.1f} s · "
          f"{(result.get('usage') or {}).get('total_tokens', 0)} tokens · skipped: {skipped}]\n[notes: {cited}]",
          file=sys.stderr)
    return 0
