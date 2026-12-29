"""
Connects to Trace Engine on this computer, once the user approves the request in Trace Engine.

This is the OAuth device flow against a loopback server, adapted from Trace Engine's own kit:
https://github.com/YourTraceApps/trace-engine/tree/main/kit (Apache-2.0)
"""

from collections.abc import Callable
from dataclasses import dataclass
import json
import os
import subprocess
import sys
import threading
import time
from typing import Any
import urllib.error
import urllib.request

from PySubtrans.Helpers.Localization import _
from PySubtrans.Options import ConfigActionOption
from PySubtrans.SubtitleError import SubtitleError

APP_NAME = "LLM-Subtrans"
DOWNLOAD_URL = "https://www.yourtraceapp.com/engine/"
OPEN_URL = "traceengine://connect"
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"

# How long to wait for Trace Engine to start once its link has been opened
START_TIMEOUT = 20.0

# The gateway holds each token request open for up to 10 seconds while the user decides
REQUEST_TIMEOUT = 30.0


class TraceEngineAuthError(SubtitleError):
    """The connection to Trace Engine was not completed."""


class ConnectTraceOption(ConfigActionOption):
    """Settings button that connects to Trace Engine."""
    label = _("Connect Trace")


@dataclass
class TraceEngineConnection:
    """The address and key Trace Engine issues to an approved app."""
    server_address : str
    api_key : str


class TraceEngineAuth:
    """Asks Trace Engine for a key, and waits for the user to approve it."""

    def Connect(self, on_code : Callable[[str], None], cancel_event : threading.Event) -> TraceEngineConnection|None:
        """
        Request a connection, passing on_code the code the user should see in Trace Engine.
        Returns None if cancelled.
        """
        port = self._find_port(cancel_event)
        if port is None:
            return None

        status, pending = self._post(port, '/oauth/device_authorization', {'client_name': APP_NAME})
        if status != 200:
            raise TraceEngineAuthError(self._describe(pending, _("Trace Engine refused the request.")))

        on_code(str(pending.get('user_code', '')))

        deadline = time.monotonic() + float(pending.get('expires_in', 300))
        interval = max(1.0, float(pending.get('interval', 1)))

        while time.monotonic() < deadline:
            if cancel_event.is_set():
                return None

            status, token = self._post(port, '/oauth/token', {
                'grant_type': DEVICE_GRANT,
                'device_code': str(pending.get('device_code', '')),
            })

            if cancel_event.is_set():
                return None

            if status == 200:
                return TraceEngineConnection(server_address=str(token['base_url']), api_key=str(token['access_token']))

            match token.get('error'):
                case 'authorization_pending':
                    continue
                case 'slow_down':
                    interval += 1.0
                    cancel_event.wait(interval)
                case 'access_denied':
                    raise TraceEngineAuthError(_("The request was denied in Trace Engine."))
                case 'expired_token':
                    break
                case _other:
                    raise TraceEngineAuthError(self._describe(token, _("Unable to connect to Trace Engine.")))

        raise TraceEngineAuthError(_("The request was not approved in time. Please try again."))

    def _find_port(self, cancel_event : threading.Event) -> int|None:
        """Find the port Trace Engine listens on, starting it if it is installed but not running."""
        port = self._read_port()
        if port is not None:
            return port

        if self._open_app():
            deadline = time.monotonic() + START_TIMEOUT
            while time.monotonic() < deadline:
                if cancel_event.wait(0.5):
                    return None

                port = self._read_port()
                if port is not None:
                    return port

        raise TraceEngineAuthError(_("Trace Engine is not running. Install it from {url}, open it, then try again.").format(url=DOWNLOAD_URL))

    def _read_port(self) -> int|None:
        """Trace Engine records its port here while it is running."""
        try:
            with open(os.path.join(self._state_directory(), 'gateway.json'), encoding='utf-8') as f:
                return int(json.load(f)['port'])
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _state_directory(self) -> str:
        if sys.platform == 'darwin':
            return os.path.expanduser('~/Library/Application Support/TraceEngine')
        if sys.platform == 'win32':
            return os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), 'TraceEngine')
        return os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'TraceEngine')

    def _open_app(self) -> bool:
        """Open Trace Engine through its link. Returns False if it is not installed."""
        try:
            if sys.platform == 'win32':
                os.startfile(OPEN_URL)
                return True

            command = 'open' if sys.platform == 'darwin' else 'xdg-open'
            return subprocess.run([command, OPEN_URL], capture_output=True, timeout=10).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    def _post(self, port : int, path : str, body : dict[str, str]) -> tuple[int, dict[str, Any]]:
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}{path}",
            data=json.dumps(body).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
        )

        # A system proxy cannot reach this computer's loopback address
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(request, timeout=REQUEST_TIMEOUT) as response:
                return response.status, self._parse(response.read())
        except urllib.error.HTTPError as e:
            return e.code, self._parse(e.read())
        except OSError as e:
            raise TraceEngineAuthError(_("Could not reach Trace Engine. Check that it is running."), e)

    def _parse(self, content : bytes) -> dict[str, Any]:
        try:
            data = json.loads(content)
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    def _describe(self, response : dict[str, Any], default : str) -> str:
        return str(response.get('error_description') or default)
