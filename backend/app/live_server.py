"""Turnkey dual-stack (IPv4 + IPv6) Live UI & API launcher for LoreLock.

Why this module exists:
- Plain ``uvicorn --host 127.0.0.1 --port 8080`` binds only IPv4 (``127.0.0.1``),
  leaving IPv6 loopback (``[::1]:8080``) unbound on Windows where ``localhost``
  resolves to ``::1`` first—causing Happy Eyeballs stalls or split-brain routing
  if another local service occupies ``[::1]:8080``.
- When a developer machine already has another service (or a stale process) on
  the default port on either ``127.0.0.1`` or ``::1``, automatic port selection
  finds the first port that is exclusively free on **both** IPv4 and IPv6.
"""

from __future__ import annotations

import argparse
import errno
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from collections.abc import Sequence

import uvicorn

from backend.app.config import get_settings
from backend.app.main import FRONTEND_DIST_DIR, app

_IPV6_UNSUPPORTED_ERRNOS = {
    getattr(errno, "EAFNOSUPPORT", 97),
    getattr(errno, "EPROTONOSUPPORT", 93),
    getattr(errno, "EADDRNOTAVAIL", 99),
    10047,  # WSAEAFNOSUPPORT
    10043,  # WSAEPROTONOSUPPORT
    10049,  # WSAEADDRNOTAVAIL
}


def _apply_exclusive_bind(sock: socket.socket) -> None:
    """Prevent non-exclusive port sharing on Windows (`SO_EXCLUSIVEADDRUSE`)."""
    excl_opt = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
    if excl_opt is not None:
        try:
            sock.setsockopt(socket.SOL_SOCKET, excl_opt, 1)
        except OSError:
            pass


def _try_bind_pair(
    ipv4_host: str,
    ipv6_host: str,
    port: int,
) -> tuple[int, list[socket.socket]]:
    """Bind ``port`` on ``ipv4_host`` and (when supported by OS) ``ipv6_host``."""
    s4 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        _apply_exclusive_bind(s4)
        s4.bind((ipv4_host, port))
        actual_port = int(s4.getsockname()[1])
    except OSError:
        s4.close()
        raise

    try:
        s6 = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
    except OSError as exc:
        if exc.errno in _IPV6_UNSUPPORTED_ERRNOS:
            return actual_port, [s4]
        s4.close()
        raise

    try:
        s6.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        _apply_exclusive_bind(s6)
        s6.bind((ipv6_host, actual_port))
        return actual_port, [s4, s6]
    except OSError as exc:
        s6.close()
        if exc.errno in _IPV6_UNSUPPORTED_ERRNOS:
            return actual_port, [s4]
        # Another process holds the IPv6 side of this port -> close IPv4 too to prevent split-brain!
        s4.close()
        raise


def bind_live_sockets(
    preferred_port: int = 8080,
    host_mode: str = "loopback",
    strict_port: bool = False,
    max_port_scan: int = 20,
) -> tuple[int, list[socket.socket]]:
    """Acquire exclusive dual-stack listener sockets for LoreLock Live UI.

    Args:
        preferred_port: Preferred TCP port (``0`` selects an ephemeral dual-stack port).
        host_mode: ``"loopback"`` (``127.0.0.1`` + ``::1``) or ``"all"`` (``0.0.0.0`` + ``::``).
        strict_port: Fail immediately if ``preferred_port`` is occupied instead of scanning upward.
        max_port_scan: Maximum additional ports above ``preferred_port`` to try when occupied.

    Returns:
        ``(bound_port, [socket_v4, ...])`` ready for ``uvicorn.Server.run(sockets=...)``.
    """
    if host_mode == "all":
        ipv4_host, ipv6_host = "0.0.0.0", "::"
    elif host_mode == "loopback":
        ipv4_host, ipv6_host = "127.0.0.1", "::1"
    else:
        raise ValueError(f"Unsupported host_mode '{host_mode}'. Expected 'loopback' or 'all'.")

    if preferred_port < 0 or preferred_port > 65535:
        raise ValueError(f"Invalid port {preferred_port}; must be in 0..65535.")

    if preferred_port == 0:
        last_err: OSError | None = None
        for _ in range(max(1, max_port_scan)):
            try:
                return _try_bind_pair(ipv4_host, ipv6_host, 0)
            except OSError as exc:
                last_err = exc
        raise OSError(f"Unable to bind an ephemeral dual-stack port: {last_err}")

    candidates = (
        [preferred_port]
        if strict_port
        else list(range(preferred_port, min(65535, preferred_port + max_port_scan) + 1))
    )
    last_err = None
    for candidate in candidates:
        try:
            return _try_bind_pair(ipv4_host, ipv6_host, candidate)
        except OSError as exc:
            last_err = exc
            if strict_port:
                break

    scope_msg = (
        f"port {preferred_port}"
        if strict_port
        else f"ports {candidates[0]}..{candidates[-1]}"
    )
    raise OSError(
        f"Could not bind LoreLock Live UI exclusively on {scope_msg} "
        f"({ipv4_host} + [{ipv6_host}]): {last_err}"
    )


def _open_browser_when_ready(server: uvicorn.Server, port: int) -> None:
    url = f"http://localhost:{port}"
    health_url = f"http://127.0.0.1:{port}/api/health"
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline and not server.should_exit:
        if server.started:
            try:
                with urllib.request.urlopen(health_url, timeout=2.0) as resp:
                    if resp.status == 200:
                        webbrowser.open(url)
                        return
            except Exception:
                pass
        time.sleep(0.1)


def build_arg_parser() -> argparse.ArgumentParser:
    settings = get_settings()
    parser = argparse.ArgumentParser(
        prog="python -m backend.app.live_server",
        description="Start the LoreLock Live Detective UI + FastAPI Contradiction Firewall.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=settings.port,
        help=f"Preferred HTTP listen port (default: {settings.port}).",
    )
    parser.add_argument(
        "--host-mode",
        choices=("loopback", "all"),
        default="loopback",
        help="Bind dual-stack loopback (127.0.0.1 + ::1) or all interfaces (0.0.0.0 + ::).",
    )
    parser.add_argument(
        "--strict-port",
        action="store_true",
        help="Exit with error instead of selecting the next free port if --port is in use.",
    )
    parser.add_argument(
        "--open-browser",
        action="store_true",
        help="Open http://localhost:<port> in the default browser once /api/health responds.",
    )
    parser.add_argument(
        "--log-level",
        default="info",
        choices=("critical", "error", "warning", "info", "debug", "trace"),
        help="Uvicorn log level (default: info).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    settings = get_settings()

    try:
        bound_port, sockets = bind_live_sockets(
            preferred_port=args.port,
            host_mode=args.host_mode,
            strict_port=args.strict_port,
        )
    except OSError as exc:
        print(f"[LoreLock] ERROR: {exc}", file=sys.stderr, flush=True)
        return 1

    dist_ready = (FRONTEND_DIST_DIR / "index.html").is_file()
    llm_mode = (
        f"LIVE GEMINI ({settings.gemini_model})"
        if settings.has_real_gemini_key
        else (
            "OFFLINE HEURISTIC SIMULATOR (set GEMINI_API_KEY in .env for live Gemini)"
            if settings.allow_offline_llm_fallback
            else "UNAVAILABLE (GEMINI_API_KEY missing & fallback disabled)"
        )
    )
    bound_addrs = ", ".join(
        f"[{s.getsockname()[0]}]:{bound_port}"
        if s.family == socket.AF_INET6
        else f"{s.getsockname()[0]}:{bound_port}"
        for s in sockets
    )

    if bound_port != args.port and args.port != 0:
        print(
            f"[LoreLock] Notice: Port {args.port} was occupied; "
            f"selected clean dual-stack port {bound_port}.",
            flush=True,
        )
    if not dist_ready:
        print(
            "[LoreLock] WARNING: frontend/dist/index.html not found! "
            "Run 'cd frontend && npm run build' or './start_live_ui.ps1'.",
            file=sys.stderr,
            flush=True,
        )

    print(
        f"[LoreLock] Live Detective UI ready on:\n"
        f"  -> http://localhost:{bound_port}\n"
        f"  -> http://127.0.0.1:{bound_port}\n"
        f"  -> Health:  http://localhost:{bound_port}/api/health\n"
        f"  -> OpenAPI: http://localhost:{bound_port}/docs\n"
        f"  -> Sockets: {bound_addrs} | SPA Bundle: {'READY' if dist_ready else 'MISSING'} | LLM: {llm_mode}",
        flush=True,
    )

    config = uvicorn.Config(
        app=app,
        host="127.0.0.1" if args.host_mode == "loopback" else "0.0.0.0",
        port=bound_port,
        log_level=args.log_level,
    )
    server = uvicorn.Server(config)

    if args.open_browser:
        threading.Thread(
            target=_open_browser_when_ready,
            args=(server, bound_port),
            daemon=True,
        ).start()

    try:
        server.run(sockets=sockets)
    finally:
        for sock in sockets:
            try:
                sock.close()
            except OSError:
                pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
