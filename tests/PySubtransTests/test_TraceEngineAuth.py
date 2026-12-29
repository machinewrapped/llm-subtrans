from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import threading
from typing import Any
import unittest
from unittest.mock import patch

from PySubtrans.Auth.TraceEngineAuth import TraceEngineAuth, TraceEngineAuthError
from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.Helpers.Tests import log_input_expected_error, skip_if_debugger_attached

APPROVED_KEY = 'issued-key'


class _FakeGatewayHandler(BaseHTTPRequestHandler):
    """Answers like Trace Engine, replaying the token responses set on the server."""
    server : 'FakeGateway'

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.requests.append((self.path, body))

        if self.path == '/oauth/device_authorization':
            self._reply(200, {'device_code': 'device-1', 'user_code': 'TULIP-42', 'expires_in': 300, 'interval': 1})
        else:
            self._reply(*self.server.token_responses.pop(0))

    def do_GET(self) -> None:
        if self.headers.get('Authorization') != f"Bearer {APPROVED_KEY}":
            self._reply(401, {'error': {'message': 'Not connected'}})
        else:
            self._reply(200, {'data': [{'id': 'qwen3.8:27b'}, {'id': 'default'}, {'id': 'gemma4:e4b'}]})

    def _reply(self, status : int, body : dict[str, Any]) -> None:
        content = json.dumps(body).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Length', str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format : str, *args : Any) -> None:
        pass


class FakeGateway(HTTPServer):
    """A stand-in for Trace Engine on a free loopback port."""
    def __init__(self, token_responses : list[tuple[int, dict[str, Any]]]|None = None):
        super().__init__(('127.0.0.1', 0), _FakeGatewayHandler)
        self.token_responses = token_responses or []
        self.requests : list[tuple[str, dict[str, Any]]] = []

    @property
    def address(self) -> str:
        return f"http://127.0.0.1:{self.server_port}/v1"

    def __enter__(self) -> 'FakeGateway':
        threading.Thread(target=self.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *args : Any) -> None:
        self.shutdown()
        self.server_close()


class TraceEngineAuthTests(LoggedTestCase):
    """The connection is made only once the user approves it in Trace Engine."""

    def _connect(self, gateway : FakeGateway, codes : list[str], cancel_event : threading.Event|None = None):
        with patch.object(TraceEngineAuth, '_read_port', return_value=gateway.server_port):
            return TraceEngineAuth().Connect(codes.append, cancel_event or threading.Event())

    def test_approved_request_returns_address_and_key(self) -> None:
        with FakeGateway() as gateway:
            gateway.token_responses = [
                (400, {'error': 'authorization_pending'}),
                (200, {'access_token': APPROVED_KEY, 'base_url': gateway.address}),
            ]
            codes : list[str] = []
            connection = self._connect(gateway, codes)

        self.assertLoggedIsNotNone('connection', connection)
        assert connection is not None
        self.assertLoggedEqual('code shown', ['TULIP-42'], codes)
        self.assertLoggedEqual('key', APPROVED_KEY, connection.api_key)
        self.assertLoggedEqual('address', gateway.address, connection.server_address)
        self.assertLoggedEqual('device code sent', 'device-1', gateway.requests[-1][1]['device_code'])

    @skip_if_debugger_attached
    def test_unapproved_requests_fail(self) -> None:
        for error in ('access_denied', 'expired_token', 'something_else'):
            with self.subTest(error=error), FakeGateway([(400, {'error': error})]) as gateway:
                with self.assertRaises(TraceEngineAuthError) as context:
                    self._connect(gateway, [])
                log_input_expected_error(error, TraceEngineAuthError, context.exception)

    def test_cancelled_request_returns_nothing(self) -> None:
        """A key issued after the user cancelled is not used."""
        cancel_event = threading.Event()
        with FakeGateway([(200, {'access_token': APPROVED_KEY, 'base_url': 'http://127.0.0.1/v1'})]) as gateway:
            with patch.object(TraceEngineAuth, '_read_port', return_value=gateway.server_port):
                connection = TraceEngineAuth().Connect(lambda code: cancel_event.set(), cancel_event)

        self.assertLoggedIsNone('connection', connection)

    @skip_if_debugger_attached
    def test_missing_app_fails(self) -> None:
        with patch.object(TraceEngineAuth, '_read_port', return_value=None), patch.object(TraceEngineAuth, '_open_app', return_value=False):
            with self.assertRaises(TraceEngineAuthError) as context:
                TraceEngineAuth().Connect(lambda code: None, threading.Event())
        log_input_expected_error('not installed', TraceEngineAuthError, context.exception)


if __name__ == '__main__':
    unittest.main()
