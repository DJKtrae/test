"""Normalize proxy environment values for HTTP clients used by DeerFlow."""

from __future__ import annotations

import os


_BOOMFIRST_NO_PROXY_HOSTS = ("www.boomfirst.cc", "boomfirst.cc")


def normalize_proxy_environment() -> None:
    """Convert legacy socks:// proxy URLs to schemes accepted by httpx."""
    for name in ("ALL_PROXY", "all_proxy"):
        value = os.getenv(name)
        if isinstance(value, str) and value.startswith("socks://"):
            os.environ[name] = "socks5h://" + value[len("socks://") :]

    for name in ("NO_PROXY", "no_proxy"):
        current = os.getenv(name, "")
        entries = [entry.strip() for entry in current.split(",") if entry.strip()]
        seen = set(entries)
        changed = False
        for host in _BOOMFIRST_NO_PROXY_HOSTS:
            if host not in seen:
                entries.append(host)
                seen.add(host)
                changed = True
        if changed:
            os.environ[name] = ",".join(entries)
