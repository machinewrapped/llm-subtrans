from __future__ import annotations

import importlib.util
import time
import unittest
from typing import Any
from unittest.mock import MagicMock, patch

from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.Helpers.Tests import log_input_expected_error, skip_if_debugger_attached
from PySubtrans.SettingsType import SettingsType
from PySubtrans.SubtitleError import TranslationResponseError, TranslationImpossibleError

_openai_available = importlib.util.find_spec("openai") is not None

if _openai_available:
    from openai.types import responses as responses_types
    from openai.types.responses import (
        ResponseOutputMessage,
        ResponseOutputText,
        ResponseReasoningItem
    )
    from openai.types.responses.response_usage import ResponseUsage
    import openai
    from PySubtrans.Providers.Clients.AzureOpenAIClient import AzureOpenAIClient
    from PySubtrans.Providers.Clients.OpenAIReasoningClient import OpenAIReasoningClient


@unittest.skipUnless(_openai_available, "openai package is not installed")
class OpenAIReasoningClientTests(LoggedTestCase):
    """Tests validating the Responses API payload conversion for the reasoning client."""

    def setUp(self) -> None:
        super().setUp()
        settings = SettingsType({
            'api_key': 'sk-test',
            'instructions': 'Verify input conversion.',
            'model': 'gpt-5-mini'
        })
        self.client = OpenAIReasoningClient(settings)

    def test_convert_to_input_params_with_valid_messages(self) -> None:
        """Ensure valid messages convert into EasyInputMessageParam entries."""
        valid_messages = [
            {'role': 'user', 'content': 'Translate Hello to French.'}
        ]
        result = self.client._convert_to_input_params(valid_messages)
        self.assertLoggedEqual('converted message count', 1, len(result))
        message = result[0]
        self.assertLoggedEqual('message role', 'user', message.get('role'))
        self.assertLoggedEqual('message content', 'Translate Hello to French.', message.get('content'))
        self.assertLoggedEqual('message type', 'message', message.get('type'))

    @skip_if_debugger_attached
    def test_convert_to_input_params_rejects_non_list(self) -> None:
        """Reject content that is not expressed as a list."""
        with self.assertRaises(TranslationImpossibleError) as context:
            self.client._convert_to_input_params('invalid')  # type: ignore[arg-type]
        log_input_expected_error('invalid', TranslationImpossibleError, context.exception)

    @skip_if_debugger_attached
    def test_convert_to_input_params_rejects_invalid_role(self) -> None:
        """Reject message entries that use unsupported roles."""
        invalid_messages = [
            {'role': 'narrator', 'content': 'Hello'}
        ]
        with self.assertRaises(TranslationImpossibleError) as context:
            self.client._convert_to_input_params(invalid_messages)
        log_input_expected_error(invalid_messages, TranslationImpossibleError, context.exception)

    def test_convert_to_input_params_with_multiple_messages(self) -> None:
        """Ensure multiple messages with different valid roles are converted correctly."""
        messages = [
            {'role': 'user', 'content': 'First message'},
            {'role': 'assistant', 'content': 'Second message'},
            {'role': 'system', 'content': 'Third message'},
            {'role': 'developer', 'content': 'Fourth message'}
        ]
        result = self.client._convert_to_input_params(messages)
        self.assertLoggedEqual('converted message count', 4, len(result))
        self.assertLoggedSequenceEqual('message roles', ['user', 'assistant', 'system', 'developer'],
                                       [msg.get('role') for msg in result])
        self.assertLoggedSequenceEqual('message contents', ['First message', 'Second message', 'Third message', 'Fourth message'],
                                       [msg.get('content') for msg in result])

    def test_convert_to_input_params_with_empty_list(self) -> None:
        """Ensure empty message lists are handled correctly."""
        result = self.client._convert_to_input_params([])
        self.assertLoggedEqual('converted message count', 0, len(result))

    @skip_if_debugger_attached
    def test_convert_to_input_params_rejects_missing_role(self) -> None:
        """Reject message entries that are missing the role field."""
        invalid_messages = [
            {'content': 'Hello'}
        ]
        with self.assertRaises(TranslationImpossibleError) as context:
            self.client._convert_to_input_params(invalid_messages)
        log_input_expected_error(invalid_messages, TranslationImpossibleError, context.exception)

    @skip_if_debugger_attached
    def test_convert_to_input_params_rejects_string_list(self) -> None:
        """Reject content provided as a list of strings instead of message dicts."""
        invalid_messages = ['Hello', 'World']
        with self.assertRaises(TranslationImpossibleError) as context:
            self.client._convert_to_input_params(invalid_messages)  # type: ignore[arg-type]
        log_input_expected_error(invalid_messages, TranslationImpossibleError, context.exception)

    def test_extract_text_content_with_text_only(self) -> None:
        """Validate text extraction from real API response structure (reasoning item + message item)."""
        # Construct actual Response object matching real API structure
        response = responses_types.Response.model_construct(
            id="resp_test",
            created_at=1700000000.0,
            model="gpt-5-mini-test",
            object="response",
            status="completed",
            output=[
                ResponseReasoningItem.model_construct(
                    id="rs_test",
                    type="reasoning",
                    content=None,       # OpenAI does not currently return reasoning traces via the API
                    summary=[]
                ),
                ResponseOutputMessage.model_construct(
                    id="msg_test",
                    type="message",
                    role="assistant",
                    status="completed",
                    content=[
                        ResponseOutputText.model_construct(
                            type="output_text",
                            text="Bonjour."
                        )
                    ]
                )
            ],
            usage=ResponseUsage.model_construct(
                input_tokens=10,
                output_tokens=5,
                total_tokens=15
            )
        )

        text, reasoning = self.client._extract_text_content(response)
        self.assertLoggedEqual('extracted text', 'Bonjour.', text)
        self.assertLoggedIsNone('reasoning', reasoning)

    def test_extract_text_content_with_multiple_content_items(self) -> None:
        """Validate text extraction combines multiple content items with newlines."""
        response = responses_types.Response.model_construct(
            id="resp_test",
            created_at=1700000000.0,
            model="gpt-5-mini-test",
            object="response",
            status="completed",
            output=[
                ResponseReasoningItem.model_construct(
                    id="rs_test",
                    type="reasoning",
                    content=None,
                    summary=[]
                ),
                ResponseOutputMessage.model_construct(
                    id="msg_test",
                    type="message",
                    role="assistant",
                    status="completed",
                    content=[
                        ResponseOutputText.model_construct(
                            type="output_text",
                            text="First line of text."
                        ),
                        ResponseOutputText.model_construct(
                            type="output_text",
                            text="Second line of text."
                        )
                    ]
                )
            ]
        )

        text, reasoning = self.client._extract_text_content(response)
        self.assertLoggedEqual('extracted text', 'First line of text.\nSecond line of text.', text)
        self.assertLoggedIsNone('reasoning', reasoning)

    @skip_if_debugger_attached
    def test_extract_text_content_raises_on_empty_response(self) -> None:
        """Validate error is raised when response has no text content."""
        response = responses_types.Response.model_construct(
            id="resp_test",
            created_at=1700000000.0,
            model="gpt-5-mini-test",
            object="response",
            status="completed",
            output=[]
        )
        with self.assertRaises(TranslationResponseError):
            self.client._extract_text_content(response)


def _rate_limit_error(headers : dict[str, str], code : str|None = None) -> openai.RateLimitError:
    """
    Build a 429 error for the client to handle.
    The response is a mock because the SDK may be built on httpx or its httpx2 fork, and only the headers are read.
    """
    response = MagicMock()
    response.status_code = 429
    response.headers = headers
    body = {'message': 'rate limited', 'code': code} if code else None
    return openai.RateLimitError('rate limited', response=response, body=body)


@unittest.skipUnless(_openai_available, "openai package is not installed")
class OpenAIRateLimitRetryTests(LoggedTestCase):
    """429 handling in OpenAIClient._try_send_messages and AzureOpenAIClient._send_messages."""

    def _patch(self, target : object, attribute : str, **kwargs : Any) -> MagicMock:
        """Patch an attribute for the duration of the test and return the mock."""
        patcher = patch.object(target, attribute, **kwargs)
        mock = patcher.start()
        self.addCleanup(patcher.stop)
        return mock

    def _openai_client(self, side_effect : Any, max_retries : int = 2) -> tuple[OpenAIReasoningClient, MagicMock]:
        """Create an OpenAI client whose requests produce side_effect, and return it with the send mock."""
        client = OpenAIReasoningClient(SettingsType({
            'api_key': 'sk-test', 'instructions': 'Translate.', 'model': 'gpt-5-mini', 'max_retries': max_retries, 'backoff_time': 5.0
        }))
        self._patch(client, '_create_client')
        send = self._patch(client, '_send_messages', side_effect=side_effect)
        return client, send

    def _azure_client(self, error : Exception, max_retries : int = 2) -> tuple[AzureOpenAIClient, MagicMock]:
        """Create an Azure client whose requests raise error, and return it with the create mock."""
        client = AzureOpenAIClient(SettingsType({
            'api_key': 'k', 'instructions': 'Translate.', 'api_base': 'https://x.openai.azure.com', 'api_version': '2024-02-01',
            'deployment_name': 'd', 'max_retries': max_retries, 'backoff_time': 5.0
        }))
        sdk_client = MagicMock()
        sdk_client.chat.completions.create.side_effect = error
        client.client = sdk_client
        return client, sdk_client.chat.completions.create

    @skip_if_debugger_attached
    def test_hour_long_retry_after_is_not_slept(self) -> None:
        """A Retry-After of 3600 must fail clearly rather than block for an hour."""
        client, _send = self._openai_client(_rate_limit_error({'Retry-After': '3600'}))
        sleep = self._patch(time, 'sleep')

        with self.assertRaises(TranslationImpossibleError):
            client._try_send_messages(MagicMock(), 0.0)

        self.assertLoggedEqual('sleep calls', 0, sleep.call_count)

    def test_rate_limit_without_headers_backs_off_and_retries(self) -> None:
        """A bare 429 from an OpenAI-compatible server is a burst limit, not an exhausted quota."""
        client, _send = self._openai_client([_rate_limit_error({}), {'text': 'ok'}])
        sleep = self._patch(time, 'sleep')

        with self.assertLogs(level='WARNING'):
            result = client._try_send_messages(MagicMock(), 0.0)

        self.assertLoggedEqual('result', {'text': 'ok'}, result)
        self.assertLoggedEqual('slept seconds', [5.0], [c.args[0] for c in sleep.call_args_list])

    @skip_if_debugger_attached
    def test_rate_limit_without_headers_respects_retry_budget(self) -> None:
        """Repeated bare 429s stop after max_retries instead of retrying forever."""
        client, send = self._openai_client(_rate_limit_error({}), max_retries=2)
        self._patch(time, 'sleep')

        with self.assertLogs(level='WARNING'), self.assertRaises(TranslationImpossibleError):
            client._try_send_messages(MagicMock(), 0.0)

        self.assertLoggedEqual('attempts', 3, send.call_count)

    @skip_if_debugger_attached
    def test_insufficient_quota_with_retry_after_is_not_retried(self) -> None:
        """insufficient_quota is an exhausted account even when a Retry-After header is present."""
        client, send = self._openai_client(_rate_limit_error({'Retry-After': '20'}, code='insufficient_quota'))
        sleep = self._patch(time, 'sleep')

        with self.assertRaises(TranslationImpossibleError):
            client._try_send_messages(MagicMock(), 0.0)

        self.assertLoggedEqual('attempts', 1, send.call_count)
        self.assertLoggedEqual('sleep calls', 0, sleep.call_count)

    @skip_if_debugger_attached
    def test_azure_hour_long_retry_after_is_not_slept(self) -> None:
        client, _create = self._azure_client(_rate_limit_error({'x-ratelimit-reset-requests': '1h'}))
        sleep = self._patch(time, 'sleep')

        with self.assertRaises(TranslationImpossibleError):
            client._send_messages([{'role': 'user', 'content': 'hi'}], 0.0)

        self.assertLoggedEqual('sleep calls', 0, sleep.call_count)

    @skip_if_debugger_attached
    def test_azure_header_retries_respect_max_retries(self) -> None:
        """Header-driven waits on Azure count against the retry budget."""
        client, create = self._azure_client(_rate_limit_error({'Retry-After': '2'}), max_retries=2)
        self._patch(time, 'sleep')

        with self.assertLogs(level='WARNING'), self.assertRaises(TranslationImpossibleError):
            client._send_messages([{'role': 'user', 'content': 'hi'}], 0.0)

        self.assertLoggedEqual('attempts', 3, create.call_count)

    @skip_if_debugger_attached
    def test_azure_rate_limit_without_headers_backs_off(self) -> None:
        client, _create = self._azure_client(_rate_limit_error({}), max_retries=2)
        sleep = self._patch(time, 'sleep')

        with self.assertLogs(level='WARNING'), self.assertRaises(TranslationImpossibleError):
            client._send_messages([{'role': 'user', 'content': 'hi'}], 0.0)

        self.assertLoggedEqual('slept seconds', [5.0, 10.0], [c.args[0] for c in sleep.call_args_list])

    @skip_if_debugger_attached
    def test_azure_insufficient_quota_is_not_retried(self) -> None:
        client, _create = self._azure_client(_rate_limit_error({'Retry-After': '20'}, code='insufficient_quota'))
        sleep = self._patch(time, 'sleep')

        with self.assertRaises(TranslationImpossibleError):
            client._send_messages([{'role': 'user', 'content': 'hi'}], 0.0)

        self.assertLoggedEqual('sleep calls', 0, sleep.call_count)
