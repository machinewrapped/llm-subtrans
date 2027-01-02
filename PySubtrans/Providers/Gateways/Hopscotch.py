from typing import Any

from PySubtrans.Providers.Gateways.GatewayDefinition import GatewayDefinition
from PySubtrans.Providers.Gateways.GatewayProvider import GatewayProvider
from PySubtrans.Providers.Gateways.ModelCatalogue import FamilySource, ModelCatalogue

HOPSCOTCH = GatewayDefinition(
    name="Hopscotch",
    env_prefix="HOPSCOTCH",
    server_address="https://api.hopscotchlabs.ai/",
    endpoint="v1/chat/completions",
    default_model="z-ai/glm-5.3",
    default_family="z-ai",
    api_key_url="https://platform.hopscotchlabs.ai/keys",
    homepage_url="https://hopscotchlabs.ai/",
    privacy_url="https://hopscotchlabs.ai/privacy",
    terms_url="https://hopscotchlabs.ai/terms",
    models_url="https://hopscotchlabs.ai/models",
    description="""
    <p>Hopscotch is an OpenAI-compatible LLM router with 500+ models at provider rate-card prices.</p>
    <p>Models are named provider/model (e.g. z-ai/glm-5.3, anthropic/claude-sonnet-5-5). See the <a href="https://docs.hopscotchlabs.ai/integrations/overview">documentation</a>.</p>
    """,
    catalogue=ModelCatalogue(path='v1/models', family_source=FamilySource.IdPrefix),
)

class HopscotchProvider(GatewayProvider):
    definition = HOPSCOTCH

    def _parse_catalogue(self, data : Any) -> tuple[dict[str, dict[str, str]], list[str]]:
        """
        Offer only models served through the chat completions endpoint.
        The catalogue also lists embedding, image, video and audio models.
        """
        if isinstance(data, dict) and isinstance(data.get('data'), list):
            data = { 'data': [entry for entry in data['data'] if _is_chat_model(entry)] }

        return super()._parse_catalogue(data)

def _is_chat_model(entry : Any) -> bool:
    """
    Whether a catalogue entry lists chat completions among its endpoints.
    Entries without endpoint metadata are kept.
    """
    if not isinstance(entry, dict):
        return False

    metadata = entry.get('uniblock')
    endpoints = metadata.get('endpoint_families') if isinstance(metadata, dict) else None
    if not isinstance(endpoints, list):
        return True

    return 'chat_completions' in endpoints
