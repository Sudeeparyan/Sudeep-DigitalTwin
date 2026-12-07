"""Who is asking: the owner or a visitor (SDT-JRV-001, R22).

Tiers 2-3 spend the owner's personal CLI subscriptions, so they serve only an owner caller. A request that carries no
caller at all (every OpenJarvis built-in route, or code that forgot to say) is a **visitor**: deny by default.

Until ``SDT-PRV-001`` brings passkeys, the owner proves it with a random token that only the Jarvis home holds, sent
from this machine (loopback). The token is also OpenJarvis's API key, so every ``/v1`` route needs it.
"""
from __future__ import annotations

import ipaddress
import os
import secrets
from dataclasses import dataclass
from pathlib import Path

TOKEN_FILE = "owner-token"


@dataclass(frozen=True)
class Caller:
    owner: bool
    via: str                 # who decided: "api-owner", "api-visitor", "cli-owner", "daemon", "unidentified", ...
    automated: bool = False  # a scheduled job, not the owner typing: leaves the owner's CLI reserve alone


VISITOR = Caller(owner=False, via="unidentified")


def load_or_create_token(home: Path) -> str:
    path = Path(home) / TOKEN_FILE
    if path.exists():
        token = path.read_text(encoding="utf-8").strip()
        if len(token) >= 32:
            return token
    token = secrets.token_urlsafe(32)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(token + "\n", encoding="utf-8")
    if os.name != "nt":
        os.chmod(tmp, 0o600)
    tmp.replace(path)
    return token


def is_loopback(host: str | None) -> bool:
    if not host:
        return False
    try:
        return ipaddress.ip_address(host.split("%")[0]).is_loopback
    except ValueError:
        return host == "localhost"


def bearer_matches(header: str | None, token: str) -> bool:
    if not header or not token or not header.startswith("Bearer "):
        return False
    return secrets.compare_digest(header[len("Bearer "):].strip().encode(), token.encode())
