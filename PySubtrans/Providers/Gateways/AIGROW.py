from typing import Any

from PySubtrans.Providers.Gateways.GatewayDefinition import GatewayDefinition
from PySubtrans.Providers.Gateways.GatewayProvider import GatewayProvider
from PySubtrans.Providers.Gateways.ModelCatalogue import FamilySource, ModelCatalogue

AIGROW = GatewayDefinition(
    name="AIGROW",
    env_prefix="AIGROW",
    server_address="https://aigrow.gg/",
    endpoint="v1/chat/completions",
    default_model="claude-haiku-5.5",
    default_family="AIGROW",
    api_key_url="https://aigrow.gg/dashboard/api",
    homepage_url="https://aigrow.gg/ai-api",
    privacy_url="https://aigrow.gg/privacy",
    terms_url="https://aigrow.gg/terms",
    models_url="https://aigrow.gg/ai-api#prices",
    description="""
    <p>AIGROW is an independent reseller of Claude, GPT, Gemini, Grok, Qwen and Kimi models through an OpenAI-compatible API, paid from prepaid credit.</p>
    <p>Model IDs have no vendor prefix (e.g. claude-haiku-5.5).</p>
    """,
    # These two models refuse a temperature below 1, and the client sends 0 by default
    catalogue=ModelCatalogue(
        path='v1/models',
        family_source=FamilySource.Single,
        excluded_prefixes=('claude-opus-5.6', 'claude-sonnet-5.6'),
    ),
)

class AIGROWProvider(GatewayProvider):
    definition = AIGROW

    def _parse_catalogue(self, data : Any) -> tuple[dict[str, dict[str, str]], list[str]]:
        """
        Offer only models that answer with text, as the catalogue also lists image and video models.
        """
        if isinstance(data, dict) and isinstance(data.get('data'), list):
            data = { 'data': [entry for entry in data['data'] if _is_text_model(entry)] }

        return super()._parse_catalogue(data)

def _is_text_model(entry : Any) -> bool:
    """
    Whether a catalogue entry lists text among its output modalities
    """
    architecture = entry.get('architecture') if isinstance(entry, dict) else None
    modalities = architecture.get('output_modalities') if isinstance(architecture, dict) else None
    return isinstance(modalities, list) and 'text' in modalities
