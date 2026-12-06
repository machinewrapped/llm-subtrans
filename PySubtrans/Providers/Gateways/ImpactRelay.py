from PySubtrans.Providers.Gateways.GatewayDefinition import GatewayDefinition
from PySubtrans.Providers.Gateways.GatewayProvider import GatewayProvider
from PySubtrans.Providers.Gateways.ModelCatalogue import FamilySource, ModelCatalogue

IMPACT_RELAY = GatewayDefinition(
    name="Impact Relay",
    env_prefix="IMPACT_RELAY",
    server_address="https://api.impact-relay.com/",
    endpoint="v1/chat/completions",
    default_model="qwen3.8-27b-free",
    default_family="free",
    api_key_url="https://impact-relay.com/api-keys",
    homepage_url="https://impact-relay.com/",
    privacy_url="https://impact-relay.com/privacy",
    terms_url="https://impact-relay.com/terms",
    models_url="https://impact-relay.com/models",
    description="""
    <p>Impact Relay exposes models from several providers through an OpenAI-compatible API, paid per token from a prepaid balance.</p>
    <p>Model IDs have no vendor prefix (e.g. gemini-3.8-flash). Models whose ID ends in -free cost nothing; the others need a balance.</p>
    """,
    # Model IDs carry no vendor prefix, so models are grouped by the owner the catalogue reports
    catalogue=ModelCatalogue(
        path='v1/models',
        family_source=FamilySource.Field,
        family_field='owned_by',
    ),
)

class ImpactRelayProvider(GatewayProvider):
    definition = IMPACT_RELAY
