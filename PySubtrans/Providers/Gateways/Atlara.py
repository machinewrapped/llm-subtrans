from PySubtrans.Providers.Gateways.GatewayDefinition import GatewayDefinition
from PySubtrans.Providers.Gateways.GatewayProvider import GatewayProvider
from PySubtrans.Providers.Gateways.ModelCatalogue import FamilySource, ModelCatalogue

ATLARA = GatewayDefinition(
    name="Atlara",
    env_prefix="ATLARA",
    server_address="https://api.atlara.ai/",
    endpoint="v1/chat/completions",
    default_model="DeepSeek-V4.1-Flash",
    default_family="Atlara",
    api_key_url="https://cloud.atlara.ai/",
    homepage_url="https://atlara.ai/",
    privacy_url="https://atlara.ai/privacy",
    terms_url="https://atlara.ai/terms",
    models_url="https://cloud.atlara.ai/docs",
    description="""
    <p>Atlara is a local-first, OpenAI-compatible API. One key serves open models (DeepSeek, GLM, Qwen) and Claude, GPT and Gemini, paid from prepaid credits.</p>
    <p>Model IDs are case-sensitive and listed as the catalogue returns them (e.g. DeepSeek-V4.1-Flash, GLM-5.3, qwen/qwen3.8-27b).</p>
    <p>By default a request may be served by cloud model providers or by another Atlara user's computer. To keep subtitles off other users' computers, turn off "Shared agent network" for the API key at cloud.atlara.ai.</p>
    """,
    # The catalogue reports every model as owned by Atlara and has no type field,
    # so embedding, image, transcription and speech models are excluded by name
    catalogue=ModelCatalogue(
        path='v1/models',
        family_source=FamilySource.Single,
        excluded_patterns=(r'embed', r'image', r'flux', r'whisper', r'transcri', r'tts', r'speech', r'rerank'),
    ),
)

class AtlaraProvider(GatewayProvider):
    definition = ATLARA
