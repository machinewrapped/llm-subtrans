import json
import logging
import os

from PySubtrans.Auth.TraceEngineAuth import DOWNLOAD_URL, ConnectTraceOption
from PySubtrans.Helpers.Localization import _
from PySubtrans.Options import env_float, env_int
from PySubtrans.Providers.Clients.CustomClient import CustomClient
from PySubtrans.SettingsType import GuiSettingsType, SettingsType
from PySubtrans.TranslationClient import TranslationClient
from PySubtrans.TranslationProvider import ProviderKind, TranslationProvider

# Trace Engine resolves this to the model chosen in its own settings
DEFAULT_MODEL = "default"

class TraceEngineProvider(TranslationProvider):
    """
    Translates with models running on the user's own computers, through Trace Engine.
    The user connects with a button, rather than by copying an address and key.
    """
    name = "Trace Engine"
    kind = ProviderKind.Custom

    information = f"""
    <p><a href="{DOWNLOAD_URL}">Trace Engine</a> is a free, open source app that runs AI models on the computers you own.</p>
    <p>If it is set up to use an online model, subtitles translated with that model are sent to its provider.</p>
    """

    information_not_connected = f"""
    <p><a href="{DOWNLOAD_URL}">Trace Engine</a> is a free, open source app that runs AI models on the computers you own.</p>
    <p>Click <b>Connect Trace</b>, check that both windows show the same code, then approve the request in Trace Engine.</p>
    """

    def __init__(self, settings : SettingsType):
        super().__init__(self.name, SettingsType({
            'api_key': settings.get_str('api_key', os.getenv('TRACE_ENGINE_API_KEY')),
            'server_address': settings.get_str('server_address', os.getenv('TRACE_ENGINE_SERVER_ADDRESS', "http://127.0.0.1:47631/v1")),
            'model': settings.get_str('model', os.getenv('TRACE_ENGINE_MODEL', DEFAULT_MODEL)),
            'temperature': settings.get_float('temperature', env_float('TRACE_ENGINE_TEMPERATURE', 0.0)),
            'max_tokens': settings.get_int('max_tokens', env_int('TRACE_ENGINE_MAX_TOKENS', 0)),
            'timeout': settings.get_int('timeout', env_int('TRACE_ENGINE_TIMEOUT', 600)),
        }))

        self.refresh_when_changed = ['api_key', 'server_address']

    @property
    def api_key(self) -> str|None:
        return self.settings.get_str('api_key')

    @property
    def server_address(self) -> str|None:
        return self.settings.get_str('server_address')

    def GetTranslationClient(self, settings : SettingsType) -> TranslationClient:
        client_settings = SettingsType(self.settings.copy())
        client_settings.update(settings)
        client_settings.update({
            'endpoint': '/v1/chat/completions',
            'supports_conversation': True,
            'supports_system_messages': True,
        })
        return CustomClient(client_settings)

    def GetOptions(self, settings : SettingsType) -> GuiSettingsType:
        options : GuiSettingsType = {
            'api_key': (ConnectTraceOption, _("Connect to Trace Engine on this computer")),
        }

        if not settings.get_str('api_key'):
            return options

        models = self.model_list.known
        options.update({
            'model': (models or [_("Unable to retrieve models")], _("AI model to use as the translator")),
            'temperature': (float, _("Amount of random variance to add to translations. Generally speaking, none is best")),
            'max_tokens': (int, _("The maximum number of tokens the AI should generate in the response (0 for unlimited)")),
            'timeout': (int, _("Timeout for the request in seconds")),
        })
        return options

    def GetAvailableModels(self) -> list[str]:
        if not self.api_key or not self.server_address:
            return []

        # Sanctioned lazy import: the HTTP client library is slow to load, so it is deferred until models are requested (see GatewayProvider).
        import httpx2

        try:
            # A system proxy cannot reach this computer's loopback address
            with httpx2.Client(timeout=20, trust_env=False) as client:
                result = client.get(f"{self.server_address.rstrip('/')}/models", headers={'Authorization': f"Bearer {self.api_key}"})

            if result.is_error:
                logging.warning(_("Trace Engine did not list its models (status {status}). Try connecting again.").format(status=result.status_code))
                return []

            data = result.json()

        except (httpx2.HTTPError, json.JSONDecodeError) as e:
            logging.warning(_("Unable to retrieve available models: {error}").format(error=str(e)))
            return []

        entries = data.get('data') if isinstance(data, dict) else None
        models = sorted(str(entry['id']) for entry in entries or [] if isinstance(entry, dict) and entry.get('id'))
        return [DEFAULT_MODEL] + [model for model in models if model != DEFAULT_MODEL]

    def GetInformation(self) -> str:
        return self.information if self.api_key else self.information_not_connected

    def ValidateSettings(self) -> bool:
        if not self.api_key:
            self.validation_message = _("Connect to Trace Engine to use this provider")
            return False

        return True
