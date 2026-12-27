from typing import Any

import regex

from PySubtrans.Providers.Gateways.GatewayDefinition import GatewayDefinition
from PySubtrans.Providers.Gateways.GatewayProvider import GatewayProvider
from PySubtrans.Providers.Gateways.ModelCatalogue import FamilySource, ModelCatalogue

XINDU = GatewayDefinition(
    name="Xindu",
    env_prefix="XINDU",
    server_address="https://xindu.xyz/",
    endpoint="v1/chat/completions",
    default_model="deepseek-v3.2",
    default_family="DeepSeek",
    api_key_url="https://xindu.xyz",
    homepage_url="https://xindu.xyz",
    models_url="https://xindu.xyz",
    privacy_url="",
    terms_url="",
    description="""
    <p>Xindu is an OpenAI-compatible LLM gateway routing requests to models from multiple providers with a single API key.</p>
    <p>Model IDs have no vendor prefix (e.g. deepseek-v3.2, gpt-5.4, claude-sonnet-4-6, gemini-2.5-flash).</p>
    """,
    catalogue=ModelCatalogue(
        path='v1/models',
        family_source=FamilySource.IdPrefix,
        excluded_prefixes=(
            'dall-e',
            'flux',
            'gpt-image',
            'imagen',
            'midjourney',
            'rerank',
            'seedance',
            'seedream',
            'sora',
            'stable-diffusion',
            'text-embedding',
            'tts-',
            'veo',
            'wanx',
            'whisper',
        ),
        excluded_patterns=(
            r'(?:^|[-_])(?:asr|embed|embedding|moderation|realtime|rerank|reranker|transcribe|tts)(?:$|[-_])',
            r'-image(?:-|$)',
        ),
    ),
)

_MEDIA_ENDPOINT_TYPES : tuple[str, ...] = ('image-generation', 'video-generation', 'embeddings', 'audio')
_GENERIC_OWNERS : frozenset[str] = frozenset({'custom', 'default', 'openai', 'root', 'system', 'user', 'xindu'})
_MODEL_FAMILY_PREFIXES : tuple[tuple[tuple[str, ...], str], ...] = (
    (('claude',), 'Anthropic'),
    (('deepseek',), 'DeepSeek'),
    (('gemini', 'gemma'), 'Google'),
    (('gpt-', 'chatgpt-'), 'OpenAI'),
    (('qwen', 'qwq', 'qvq'), 'Qwen'),
    (('glm', 'chatglm'), 'GLM'),
    (('kimi', 'moonshot'), 'Moonshot'),
    (('grok',), 'xAI'),
    (('mistral', 'ministral', 'codestral', 'pixtral'), 'Mistral'),
    (('llama',), 'Meta'),
    (('doubao',), 'ByteDance'),
    (('minimax',), 'MiniMax'),
)
_OPENAI_REASONING_PATTERN = regex.compile(r'^o[134](?:$|[-_])')


class XinduProvider(GatewayProvider):
    """
    Gateway provider for Xindu, grouping bare model IDs by model maker.
    """
    definition = XINDU

    def _parse_catalogue(self, data : Any) -> tuple[dict[str, dict[str, str]], list[str]]:
        """
        Keep chat models and group bare model IDs into maker families.
        """
        owners_by_id : dict[str, str] = {}
        if isinstance(data, dict) and isinstance(data.get('data'), list):
            filtered : list[dict[str, Any]] = []
            for entry in data['data']:
                if not _is_chat_model(entry):
                    continue
                filtered.append(entry)
                model_id = entry.get('id')
                owned_by = entry.get('owned_by')
                if isinstance(model_id, str) and isinstance(owned_by, str) and owned_by.strip():
                    owners_by_id[model_id.strip()] = owned_by.strip()
            data = {'data': filtered}

        _raw_families, all_models = super()._parse_catalogue(data)

        models_by_family : dict[str, dict[str, str]] = {}
        for model_id in all_models:
            family = _infer_model_family(model_id, owners_by_id.get(model_id))
            display_name = model_id.split('/', 1)[1] if '/' in model_id else model_id
            models_by_family.setdefault(family, {})[display_name] = model_id

        return models_by_family, all_models


def _is_chat_model(entry : Any) -> bool:
    """
    Whether a catalogue entry can be used for chat completions.
    """
    if not isinstance(entry, dict):
        return False

    endpoints = entry.get('supported_endpoint_types')
    if not isinstance(endpoints, list):
        return True

    return 'openai' in endpoints and not any(endpoint in endpoints for endpoint in _MEDIA_ENDPOINT_TYPES)


def _infer_model_family(model_id : str, owned_by : str|None = None) -> str:
    """
    Infer the model maker family from a bare or vendor-prefixed model ID.
    """
    bare_name = model_id.rsplit('/', 1)[-1].lower()

    for prefixes, family in _MODEL_FAMILY_PREFIXES:
        if bare_name.startswith(prefixes):
            return family

    if _OPENAI_REASONING_PATTERN.search(bare_name):
        return 'OpenAI'

    if '/' in model_id:
        prefix = model_id.split('/', 1)[0].strip()
        if prefix:
            return prefix

    if owned_by and owned_by.lower() not in _GENERIC_OWNERS:
        return owned_by

    return "Generic"
