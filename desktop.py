"""Native Windows desktop wrapper for chemflux-pro (pywebview + Edge WebView2).

Starts the Flask + RDKit backend on a free localhost port, opens the built
offline frontend inside a native desktop window, and shuts the server down
cleanly when the window closes.
"""
from __future__ import annotations

import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402


def find_free_port(host: str = "127.0.0.1") -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return sock.getsockname()[1]


def wait_for_server(url: str, timeout: float = 15.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except OSError:
            time.sleep(0.1)


def main() -> None:
    import webview

    dist_index = ROOT / "frontend" / "dist" / "index.html"
    if not dist_index.is_file():
        print(
            "Error: frontend/dist/index.html not found. Run 'npm run build' in frontend/ first.",
            file=sys.stderr,
        )
        sys.exit(1)

    host = "127.0.0.1"
    port = find_free_port(host)
    url = f"http://{host}:{port}"

    flask_app = create_app()
    server = make_server(host, port, flask_app, threaded=True)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    wait_for_server(f"{url}/api/health")

    window = webview.create_window(
        title="ChemFlux Pro",
        url=url,
        width=1440,
        height=900,
        min_size=(1024, 680),
        background_color="#141312",
        text_select=True,
    )

    try:
        webview.start(gui="edgechromium", private_mode=False)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
