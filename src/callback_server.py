from __future__ import annotations

import json
import logging
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

logger = logging.getLogger(__name__)


class _CallbackHandler(BaseHTTPRequestHandler):
    store: list[dict[str, Any]] = []

    def log_message(self, format: str, *args) -> None:  # noqa: A003
        logger.debug(format % args)

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(body)
            _CallbackHandler.store.append(data)
            logger.info("Callback received: %s", data.get("msg", "ok"))
        except json.JSONDecodeError:
            logger.warning("Invalid callback JSON")
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"ok": true}')

    def do_GET(self) -> None:  # noqa: N802
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"status": "ok"}')


class CallbackServer:
    def __init__(self, host: str, port: int):
        self.host = host
        self.port = port
        self._server: HTTPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        _CallbackHandler.store.clear()
        self._server = HTTPServer((self.host, self.port), _CallbackHandler)
        self._server.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        logger.info("Callback server listening on http://%s:%s", self.host, self.port)

    def stop(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server = None
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None

    @property
    def callbacks(self) -> list[dict]:
        return _CallbackHandler.store
