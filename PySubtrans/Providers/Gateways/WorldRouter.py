from PySubtrans.Providers.Gateways.GatewayDefinition import GatewayDefinition
from PySubtrans.Providers.Gateways.GatewayProvider import GatewayProvider
from PySubtrans.Providers.Gateways.ModelCatalogue import FamilySource, ModelCatalogue

WORLDROUTER = GatewayDefinition(
    name="WorldRouter",
    env_prefix="WORLDROUTER",
    server_address="https://inference-api.worldrouter.ai/",
    endpoint="v1/chat/completions",
    default_model="claude-sonnet-4-6:value-lite",
    default_family="WorldRouter",
    api_key_url="https://www.worldrouter.ai/dashboard/api-keys",
    homepage_url="https://www.worldrouter.ai/",
    privacy_url="https://www.worldrouter.ai/privacy-policy",
    terms_url="https://www.worldrouter.ai/terms",
    models_url="https://www.worldrouter.ai/models",
    description="""
    <p>WorldRouter provides an OpenAI-compatible API for hosted language models.</p>
    <p>Use model IDs exactly as listed, including any routing suffix.</p>
    """,
    catalogue=ModelCatalogue(path='v1/models', family_source=FamilySource.Single),
)

class WorldRouterProvider(GatewayProvider):
    definition = WORLDROUTER
