"""Phase 7 single-container static SPA serving, CORS, and dual-stack live server tests."""

from __future__ import annotations

import json
import socket
import threading
import time
import urllib.request
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient

from backend.app.live_server import bind_live_sockets
from backend.app.main import FRONTEND_DIST_DIR, app

client = TestClient(app)


def test_single_container_spa_and_asset_serving() -> None:
    """FastAPI serves compiled React index.html, static assets, and 404s unknown /api/* routes."""
    index_path = FRONTEND_DIST_DIR / "index.html"
    assert index_path.is_file(), "frontend/dist/index.html must be built before running SPA tests."

    # 1. Root serves compiled React HTML
    root_resp = client.get("/")
    assert root_resp.status_code == 200
    assert "text/html" in root_resp.headers["content-type"]
    assert "LORELOCK" in root_resp.text

    # 2. Static JS/CSS bundle in /assets/* is served cleanly
    assets_dir = Path(FRONTEND_DIST_DIR) / "assets"
    asset_files = list(assets_dir.glob("*"))
    assert len(asset_files) >= 1
    first_asset = asset_files[0].name
    asset_resp = client.get(f"/assets/{first_asset}")
    assert asset_resp.status_code == 200

    # 3. Unknown /api/* path returns JSON 404 (never swallowed by SPA index.html)
    unknown_api = client.get("/api/unknown_endpoint_xyz")
    assert unknown_api.status_code == 404

    # 4. Path traversal attempts never leak files outside frontend/dist
    traversal_resp = client.get("/..%2Frequirements.txt")
    assert "fastapi>=" not in traversal_resp.text

    # 5. /api/health reports frontend_dist_ready=True
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["frontend_dist_ready"] is True


def test_loopback_cors_ipv6_and_dynamic_ports() -> None:
    """Loopback CORS allows localhost, 127.0.0.1, and [::1] on any port while blocking external origins."""
    allowed_origins = [
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://[::1]:8080",
        "http://localhost:8081",
        "http://127.0.0.1:8081",
        "http://[::1]:8081",
        "http://localhost:5174",
    ]
    for origin in allowed_origins:
        resp = client.options(
            "/api/session",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert resp.status_code == 200, f"Expected 200 for {origin}, got {resp.status_code}"
        assert resp.headers.get("access-control-allow-origin") == origin

    disallowed_origins = [
        "http://evil.example.com",
        "http://localhost.evil.com",
        "https://127.0.0.1.evil.com:8080",
    ]
    for bad_origin in disallowed_origins:
        resp = client.options(
            "/api/session",
            headers={
                "Origin": bad_origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert resp.status_code == 400
        assert "access-control-allow-origin" not in resp.headers


def test_dual_stack_live_server_binding_and_port_fallback() -> None:
    """Dual-stack launcher prevents IPv4/IPv6 split-brain and serves HTTP over 127.0.0.1, [::1], and localhost."""
    # 1. Occupy IPv4 only on an ephemeral port -> strict_port fails, auto-port steps over cleanly
    blocker_v4 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    blocker_v4.bind(("127.0.0.1", 0))
    blocked_port = int(blocker_v4.getsockname()[1])
    try:
        with pytest.raises(OSError):
            bind_live_sockets(preferred_port=blocked_port, strict_port=True)

        fallback_port, fb_socks = bind_live_sockets(
            preferred_port=blocked_port,
            strict_port=False,
            max_port_scan=15,
        )
        try:
            assert fallback_port > blocked_port
        finally:
            for s in fb_socks:
                s.close()
    finally:
        blocker_v4.close()

    # 2. Occupy IPv6 only on an ephemeral port (if IPv6 available) -> prevents split-brain!
    has_ipv6 = False
    blocker_v6: socket.socket | None = None
    try:
        blocker_v6 = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
        blocker_v6.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        blocker_v6.bind(("::1", 0))
        has_ipv6 = True
        v6_blocked_port = int(blocker_v6.getsockname()[1])
        with pytest.raises(OSError):
            bind_live_sockets(preferred_port=v6_blocked_port, strict_port=True)
    except OSError:
        has_ipv6 = False
    finally:
        if blocker_v6 is not None:
            blocker_v6.close()

    # 3. Live end-to-end HTTP check across 127.0.0.1, localhost, and [::1]
    live_port, live_socks = bind_live_sockets(preferred_port=0)
    cfg = uvicorn.Config(app=app, host="127.0.0.1", port=live_port, log_level="warning")
    srv = uvicorn.Server(cfg)
    thread = threading.Thread(target=srv.run, kwargs={"sockets": live_socks}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline and not srv.started:
            time.sleep(0.05)
        assert srv.started, "Uvicorn failed to start on dual-stack sockets."

        targets = [
            f"http://127.0.0.1:{live_port}/api/health",
            f"http://localhost:{live_port}/api/health",
        ]
        if has_ipv6 and any(s.family == socket.AF_INET6 for s in live_socks):
            targets.append(f"http://[::1]:{live_port}/api/health")

        for url in targets:
            with urllib.request.urlopen(url, timeout=3.0) as resp:
                assert resp.status == 200
                payload = json.loads(resp.read().decode("utf-8"))
                assert payload["status"] == "ok"
                assert payload["frontend_dist_ready"] is True

        with urllib.request.urlopen(f"http://localhost:{live_port}/", timeout=3.0) as ui_resp:
            assert ui_resp.status == 200
            html = ui_resp.read().decode("utf-8")
            assert "LORELOCK" in html
    finally:
        srv.should_exit = True
        thread.join(timeout=4.0)
        for s in live_socks:
            try:
                s.close()
            except OSError:
                pass
