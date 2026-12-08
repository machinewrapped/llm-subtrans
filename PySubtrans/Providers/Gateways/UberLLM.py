from PySubtrans.Providers.Gateways.GatewayDefinition import GatewayDefinition
from PySubtrans.Providers.Gateways.GatewayProvider import GatewayProvider
from PySubtrans.Providers.Gateways.ModelCatalogue import FamilySource, ModelCatalogue

# MartLLM was called UberLLM. The module, the UBERLLM_* environment variables and the
# UberLLMProvider name are kept so existing setups keep working; saved "UberLLM" settings
# and --gateway "UberLLM" are mapped to the new name (Options._update_version, ResolveGatewayProvider).
MARTLLM = GatewayDefinition(
    name="MartLLM",
    env_prefix="UBERLLM",
    server_address="https://api.martllm.com/",
    endpoint="v1/chat/completions",
    default_model="deepseek/deepseek-v4.1-flash",
    default_family="deepseek",
    api_key_url="https://martllm.com/signup",
    homepage_url="https://martllm.com/",
    privacy_url="https://martllm.com/privacy",
    terms_url="https://martllm.com/terms",
    models_url="https://martllm.com/models",
    description="""
    <p>MartLLM (formerly UberLLM) exposes models from many providers through an OpenAI-compatible API, with prepaid pay-as-you-go credit.</p>
    <p>Models are named provider/model (e.g. deepseek/deepseek-v4.1-flash). Ensure your MartLLM account has sufficient credit before translating.</p>
    """,
    # The catalogue marks unavailable models, and lists a few models that return structured decisions rather than text
    catalogue=ModelCatalogue(
        path='v1/models',
        family_source=FamilySource.IdPrefix,
        required_fields={'output_modalities': ['text'], 'available': True},
        excluded_patterns=(r'guard',),
    ),
)

UBERLLM = MARTLLM

class MartLLMProvider(GatewayProvider):
    definition = MARTLLM

UberLLMProvider = MartLLMProvider
