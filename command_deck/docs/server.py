"""Build and serve the bundled MkDocs site on an available loopback port."""

from __future__ import annotations

import functools
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from mkdocs.commands.build import build
from mkdocs.config import load_config
from mkdocs.exceptions import MkDocsException

DOCS_ERRORS = (OSError, ValueError, RuntimeError, MkDocsException)


class DocsHandler(SimpleHTTPRequestHandler):
    def log_message(self, message, *args):
        pass


class DocsServer:
    def __init__(self):
        self.server = None
        self.thread = None
        self.directory = None
        self.lock = threading.Lock()
        self.closed = False

    def start(self):
        with self.lock:
            if self.closed:
                raise RuntimeError("Documentation server has been closed.")
            if self.server is not None:
                return f"http://127.0.0.1:{self.server.server_port}/"
            directory = tempfile.TemporaryDirectory(prefix="command-deck-docs-")
            site = Path(directory.name) / "site"
            server = None
            try:
                handler = functools.partial(DocsHandler, directory=str(site))
                server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
                settings = load_config(
                    config_file=str(Path(__file__).resolve().parents[2] / "mkdocs.yml"),
                    site_dir=str(site),
                    site_url=f"http://127.0.0.1:{server.server_port}/",
                )
                build(settings)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
            except Exception:
                if server is not None:
                    server.server_close()
                directory.cleanup()
                raise
            self.directory = directory
            self.server = server
            self.thread = thread
            return f"http://127.0.0.1:{server.server_port}/"

    def stop(self):
        with self.lock:
            self.closed = True
            if self.server is not None:
                self.server.shutdown()
                self.server.server_close()
                self.thread.join(timeout=2)
                self.server = None
                self.thread = None
            if self.directory is not None:
                self.directory.cleanup()
                self.directory = None
