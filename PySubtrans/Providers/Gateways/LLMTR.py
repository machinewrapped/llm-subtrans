from PySubtrans.Providers.Gateways.GatewayDefinition import GatewayDefinition
from PySubtrans.Providers.Gateways.GatewayProvider import GatewayProvider
from PySubtrans.Providers.Gateways.ModelCatalogue import FamilySource, ModelCatalogue

LLMTR = GatewayDefinition(
    name="LLMTR",
    env_prefix="LLMTR",
    server_address="https://llmtr.com/",
    endpoint="v1/chat/completions",
    default_model="qwen/qwen3.8-flash",
    default_family="qwen",
    api_key_url="https://llmtr.com/dashboard/keys",
    homepage_url="https://llmtr.com/",
    privacy_url="https://llmtr.com/privacy",
    terms_url="https://llmtr.com/terms",
    models_url="https://llmtr.com/v1/models",
    description="""
    <p>LLMTR is a prepaid OpenAI-compatible gateway to models from many providers.</p>
    <p>Models are named provider/model (e.g. qwen/qwen3.8-flash). Ensure your LLMTR account has sufficient credit before translating.</p>
    """,
    # The catalogue also lists image, video, audio, embedding and rerank models, and models that only support the Responses API
    catalogue=ModelCatalogue(
        path='v1/models',
        family_source=FamilySource.IdPrefix,
        required_fields={'supported_endpoints': ['/v1/chat/completions']},
    ),
)

class LLMTRProvider(GatewayProvider):
    definition = LLMTR
