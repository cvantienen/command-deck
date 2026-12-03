import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import urlopen

from command_deck.docs.server import DocsServer, ThreadingHTTPServer


class DocsTests(unittest.TestCase):
    def test_serves_built_docs_only_and_releases_port_on_stop(self):
        server = DocsServer()
        with socket.socket() as occupied:
            occupied.bind(("127.0.0.1", 0))
            occupied.listen()
            occupied_port = occupied.getsockname()[1]
            try:
                url = server.start()
                instance = server.server
                self.assertNotEqual(instance.server_port, occupied_port)
                self.assertEqual(instance.server_address[0], "127.0.0.1")
                self.assertEqual(url, f"http://127.0.0.1:{instance.server_port}/")
                server.start()
                self.assertIs(server.server, instance)
                directory = Path(server.directory.name)
                with urlopen(url, timeout=3) as response:
                    content = response.read()
                    self.assertIn(b"Command Deck user guide", content)
                    self.assertIn(
                        f'<link rel="canonical" href="{url}">'.encode(), content
                    )
                try:
                    urlopen(url + "command_lists.toml", timeout=3)
                except HTTPError as error:
                    self.assertEqual(error.code, 404)
                    error.close()
                else:
                    self.fail("Private configuration must not be served")
            finally:
                directory = Path(server.directory.name) if server.directory else None
                server.stop()
        self.assertIsNotNone(directory)
        self.assertFalse(directory.exists())
        with socket.socket() as released:
            released.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            released.bind(("127.0.0.1", instance.server_port))
        server.stop()

    def test_closed_server_cannot_restart(self):
        server = DocsServer()
        server.stop()
        with self.assertRaisesRegex(RuntimeError, "closed"):
            server.start()

    def test_failed_build_releases_available_port_and_temporary_files(self):
        with tempfile.TemporaryDirectory() as directory:
            temporary = tempfile.TemporaryDirectory(dir=directory)
            path = Path(temporary.name)
            listeners = []

            def capture_server(*args, **kwargs):
                listener = ThreadingHTTPServer(*args, **kwargs)
                listeners.append(listener)
                return listener

            with patch(
                "command_deck.docs.server.tempfile.TemporaryDirectory",
                return_value=temporary,
            ), patch(
                "command_deck.docs.server.ThreadingHTTPServer",
                side_effect=capture_server,
            ), patch(
                "command_deck.docs.server.build", side_effect=ValueError("Invalid docs")
            ):
                server = DocsServer()
                with self.assertRaisesRegex(ValueError, "Invalid docs"):
                    server.start()
            self.assertFalse(path.exists())
            self.assertIsNone(server.server)
            with socket.socket() as released:
                released.bind(("127.0.0.1", listeners[0].server_port))
            try:
                server.start()
                self.assertIsNotNone(server.server)
            finally:
                server.stop()
