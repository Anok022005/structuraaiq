import os
import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

if not getattr(sys, "frozen", False):
    ROOT_DIR = Path(__file__).resolve().parent
    sys.path.insert(0, str(ROOT_DIR))

import uvicorn
from backend.config import logger
from backend.database import init_db
from backend.main import app


def find_free_port(preferred: int = 18000) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_backend(port: int):
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    server.run()


def wait_for_server(url: str, timeout: float = 20.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/api/health", timeout=1.5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.25)
    return False


def main():
    init_db()
    port = find_free_port(18000)
    url = f"http://127.0.0.1:{port}"

    server_thread = threading.Thread(target=start_backend, args=(port,), daemon=True)
    server_thread.start()

    if not wait_for_server(url):
        logger.error("Backend failed to start in desktop mode.")
        sys.exit(1)

    try:
        import webview

        webview.create_window(
            title="STRUCTURAA — Enterprise Construction Management",
            url=url,
            width=1380,
            height=860,
            min_size=(1024, 680),
            resizable=True,
        )
        webview.start()
    except Exception as exc:
        logger.warning(f"WebView2 window fallback ({exc}); launching browser app mode.")
        import webbrowser

        webbrowser.open(url)
        while server_thread.is_alive():
            time.sleep(1)


if __name__ == "__main__":
    main()
