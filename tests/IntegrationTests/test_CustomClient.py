import json
from typing import Any
from unittest.mock import MagicMock, patch

import httpx2

from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.Helpers.Tests import log_input_expected_error, skip_if_debugger_attached
from PySubtrans.Providers.Clients.CustomClient import CustomClient
from PySubtrans.SettingsType import SettingsType
from PySubtrans.SubtitleError import (
    ClientResponseError,
    ServerResponseError,
    TranslationImpossibleError,
    TranslationResponseError,
)
from PySubtrans.TranslationPrompt import TranslationPrompt
from PySubtrans.TranslationRequest import TranslationRequest


def _create_test_settings(streaming : bool = False) -> SettingsType:
    """Create minimal settings for CustomClient testing."""
    return SettingsType({
        'server_address': 'http://localhost:8080',
        'endpoint': '/v1/chat/completions',
        'instructions': 'Translate the subtitles.',
        'supports_conversation': True,
        'supports_streaming': streaming,
        'stream_responses': streaming,
        'max_retries': 2,
        'backoff_time': 0.01,
    })


def _create_test_request(streaming : bool = False) -> TranslationRequest:
    """Create a minimal TranslationRequest for testing."""
    prompt = TranslationPrompt("Translate this", conversation=True)
    prompt.messages = [{'role': 'user', 'content': 'Translate hello'}]
    callback = (lambda t: None) if streaming else None
    return TranslationRequest(prompt, streaming_callback=callback)


def _mock_response(status_code : int, body : str = "") -> MagicMock:
    """Create a mock httpx2.Response with the given status code."""
    response = MagicMock()
    response.status_code = status_code
    response.is_error = status_code >= 400
    response.is_client_error = 400 <= status_code < 500
    response.is_server_error = 500 <= status_code < 600
    response.text = body
    try:
        response.json.return_value = json.loads(body) if body else {}
    except json.JSONDecodeError:
        response.json.return_value = {}
    return response


class TestCustomClientErrorHandling(LoggedTestCase):
    """Tests for HTTP error classification and retry behavior in CustomClient."""

    @skip_if_debugger_attached
    def test_non_streaming_4xx_raises_client_response_error(self) -> None:
        """4xx HTTP errors raise ClientResponseError."""
        client = CustomClient(_create_test_settings())
        mock_resp = _mock_response(400, '{"error": "Bad Request"}')

        mock_httpx_client = MagicMock()
        mock_httpx_client.post.return_value = mock_resp

        with patch('httpx2.Client', return_value=mock_httpx_client):
            with self.assertRaises(ClientResponseError) as ctx:
                client._make_request(_create_test_request(), temperature=0.0)

        self.assertLoggedIsInstance("error type", ctx.exception, ClientResponseError)
        log_input_expected_error(400, ClientResponseError, ctx.exception)

    @skip_if_debugger_attached
    def test_non_streaming_4xx_is_not_retried(self) -> None:
        """4xx errors propagate immediately without retry."""
        client = CustomClient(_create_test_settings())
        mock_resp = _mock_response(401, "Unauthorized")

        mock_httpx_client = MagicMock()
        mock_httpx_client.post.return_value = mock_resp

        with patch('httpx2.Client', return_value=mock_httpx_client):
            with self.assertRaises(ClientResponseError):
                client._make_request(_create_test_request(), temperature=0.0)

        self.assertLoggedEqual("post call count (no retry)", 1, mock_httpx_client.post.call_count)

    @skip_if_debugger_attached
    def test_non_streaming_5xx_is_retried(self) -> None:
        """5xx errors are retried up to max_retries, then raise TranslationImpossibleError."""
        client = CustomClient(_create_test_settings())
        mock_resp = _mock_response(500, '{"error": "Internal Server Error"}')

        mock_httpx_client = MagicMock()
        mock_httpx_client.post.return_value = mock_resp

        with patch('httpx2.Client', return_value=mock_httpx_client):
            with self.assertLogs(level='WARNING'):
                with self.assertRaises(TranslationImpossibleError):
                    client._make_request(_create_test_request(), temperature=0.0)

        # max_retries=2 means 3 total attempts (initial + 2 retries)
        self.assertLoggedEqual("post call count (retries)", 3, mock_httpx_client.post.call_count)

    @skip_if_debugger_attached
    def test_streaming_4xx_raises_client_response_error(self) -> None:
        """Streaming 4xx errors raise ClientResponseError."""
        client = CustomClient(_create_test_settings(streaming=True))
        mock_resp = _mock_response(429, "Too Many Requests")
        mock_resp.read = MagicMock()

        mock_httpx_client = MagicMock()
        mock_httpx_client.stream.return_value.__enter__ = MagicMock(return_value=mock_resp)
        mock_httpx_client.stream.return_value.__exit__ = MagicMock(return_value=False)

        with patch('httpx2.Client', return_value=mock_httpx_client):
            with self.assertRaises(ClientResponseError) as ctx:
                client._make_request(_create_test_request(streaming=True), temperature=0.0)

        self.assertLoggedIsInstance("streaming error type", ctx.exception, ClientResponseError)

    @skip_if_debugger_attached
    def test_streaming_5xx_is_retried(self) -> None:
        """Streaming 5xx errors trigger retry logic."""
        client = CustomClient(_create_test_settings(streaming=True))
        mock_resp = _mock_response(502, "Bad Gateway")
        mock_resp.read = MagicMock()

        mock_httpx_client = MagicMock()
        mock_httpx_client.stream.return_value.__enter__ = MagicMock(return_value=mock_resp)
        mock_httpx_client.stream.return_value.__exit__ = MagicMock(return_value=False)

        with patch('httpx2.Client', return_value=mock_httpx_client):
            with self.assertLogs(level='WARNING'):
                with self.assertRaises(TranslationImpossibleError):
                    client._make_request(_create_test_request(streaming=True), temperature=0.0)

        # max_retries=2 means 3 total attempts
        self.assertLoggedEqual("stream call count (retries)", 3, mock_httpx_client.stream.call_count)

    @skip_if_debugger_attached
    def test_streaming_error_calls_response_read(self) -> None:
        """response.read() is called before accessing .text on streaming error responses."""
        client = CustomClient(_create_test_settings(streaming=True))
        mock_resp = _mock_response(503, "Service Unavailable")
        mock_resp.read = MagicMock()

        mock_httpx_client = MagicMock()
        mock_httpx_client.stream.return_value.__enter__ = MagicMock(return_value=mock_resp)
        mock_httpx_client.stream.return_value.__exit__ = MagicMock(return_value=False)

        with patch('httpx2.Client', return_value=mock_httpx_client):
            with self.assertLogs(level='WARNING'):
                try:
                    client._make_request(_create_test_request(streaming=True), temperature=0.0)
                except TranslationImpossibleError:
                    pass

        self.assertLoggedTrue("response.read() was called", mock_resp.read.called)


class TestCustomClientFailureReporting(LoggedTestCase):
    """Failures must identify the cause - a generic message leaves the user with nothing to act on."""

    @skip_if_debugger_attached
    def test_unexpected_exception_reports_its_type_and_message(self) -> None:
        """An unforeseen failure names the exception instead of reporting an anonymous error."""
        client = CustomClient(_create_test_settings())

        mock_httpx_client = MagicMock()
        mock_httpx_client.post.side_effect = RuntimeError("connection object is corrupt")

        with patch('httpx2.Client', return_value=mock_httpx_client):
            with self.assertRaises(TranslationImpossibleError) as ctx:
                client._make_request(_create_test_request(), temperature=0.0)

        rendered = str(ctx.exception)
        self.assertLoggedIn("exception type named", "RuntimeError", rendered)
        self.assertLoggedIn("exception message reported", "connection object is corrupt", rendered)

    @skip_if_debugger_attached
    def test_streaming_transport_error_reports_the_cause(self) -> None:
        """A streaming connection failure retains the transport error that caused it."""
        client = CustomClient(_create_test_settings(streaming=True))
        mock_resp = _mock_response(200, "")
        mock_resp.iter_lines.side_effect = httpx2.ReadTimeout("stream timed out")

        mock_httpx_client = MagicMock()
        mock_httpx_client.stream.return_value.__enter__ = MagicMock(return_value=mock_resp)
        mock_httpx_client.stream.return_value.__exit__ = MagicMock(return_value=False)

        with patch('httpx2.Client', return_value=mock_httpx_client):
            with self.assertRaises(TranslationImpossibleError) as ctx:
                client._make_request(_create_test_request(streaming=True), temperature=0.0)

        self.assertLoggedIsInstance("transport error retained", ctx.exception.error, httpx2.ReadTimeout)

    @skip_if_debugger_attached
    def test_non_json_response_reports_the_body(self) -> None:
        """A response that cannot be decoded reports what the server actually returned."""
        client = CustomClient(_create_test_settings())
        mock_resp = _mock_response(200, "<html><body>Proxy blocked the request</body></html>")
        mock_resp.json.side_effect = ValueError("Expecting value: line 1 column 1 (char 0)")

        mock_httpx_client = MagicMock()
        mock_httpx_client.post.return_value = mock_resp

        with patch('httpx2.Client', return_value=mock_httpx_client):
            with self.assertRaises(TranslationResponseError) as ctx:
                client._make_request(_create_test_request(), temperature=0.0)

        self.assertLoggedIn("response body reported", "Proxy blocked the request", str(ctx.exception))

    @skip_if_debugger_attached
    def test_exhausted_retries_report_the_last_error(self) -> None:
        """Exhausting retries reports the last failure, not just a retry count."""
        client = CustomClient(_create_test_settings())
        mock_resp = _mock_response(500, '{"error": {"message": "model temporarily unavailable"}}')

        mock_httpx_client = MagicMock()
        mock_httpx_client.post.return_value = mock_resp

        with patch('httpx2.Client', return_value=mock_httpx_client):
            with self.assertLogs(level='WARNING'):
                with self.assertRaises(TranslationImpossibleError) as ctx:
                    client._make_request(_create_test_request(), temperature=0.0)

        self.assertLoggedIn("server message reported", "model temporarily unavailable", str(ctx.exception))
        self.assertLoggedIsInstance("last error retained", ctx.exception.error, ServerResponseError)


class TestCustomClientProcessApiResponse(LoggedTestCase):
    """Tests for _process_api_response handling of reasoning fields."""

    def _make_api_response_body(self, content : str, message_extra : dict[str, Any]|None = None,
                                usage_extra : dict[str, Any]|None = None) -> str:
        """Build a minimal /v1/chat/completions response body."""
        message = {'role': 'assistant', 'content': content}
        if message_extra:
            message.update(message_extra)
        usage = {'prompt_tokens': 10, 'completion_tokens': 20, 'total_tokens': 30}
        if usage_extra:
            usage.update(usage_extra)
        return json.dumps({
            'model': 'test-model',
            'choices': [{'message': message, 'finish_reason': 'stop'}],
            'usage': usage,
        })

    def test_standard_content_is_returned(self) -> None:
        """Normal responses with content are returned unchanged."""
        client = CustomClient(_create_test_settings())
        mock_resp = _mock_response(200, self._make_api_response_body('Hello world'))

        mock_httpx_client = MagicMock()
        mock_httpx_client.post.return_value = mock_resp

        with patch('httpx2.Client', return_value=mock_httpx_client):
            result = client._make_request(_create_test_request(), temperature=0.0)

        self.assertLoggedIsNotNone("result", result)
        if result:
            self.assertLoggedEqual("text", 'Hello world', result.get('text'))
            self.assertLoggedEqual("reasoning not set", None, result.get('reasoning'))

    def test_reported_cost_is_captured(self) -> None:
        """Provider-reported usage cost is preserved in the translation response."""
        client = CustomClient(_create_test_settings())
        mock_resp = _mock_response(200, self._make_api_response_body(
            'Hello world', usage_extra={'cost': 0.012345}))

        mock_httpx_client = MagicMock()
        mock_httpx_client.post.return_value = mock_resp

        with patch('httpx2.Client', return_value=mock_httpx_client):
            result = client._make_request(_create_test_request(), temperature=0.0)

        self.assertLoggedIsNotNone("result", result)
        if result:
            self.assertLoggedEqual("reported cost", 0.012345, result.get('cost'))

    def test_reasoning_content_field_is_captured(self) -> None:
        """OpenAI-style reasoning_content field is captured into response['reasoning']."""
        client = CustomClient(_create_test_settings())
        body = self._make_api_response_body('The answer.', {'reasoning_content': 'I thought about it.'})
        mock_resp = _mock_response(200, body)

        mock_httpx_client = MagicMock()
        mock_httpx_client.post.return_value = mock_resp

        with patch('httpx2.Client', return_value=mock_httpx_client):
            result = client._make_request(_create_test_request(), temperature=0.0)

        self.assertLoggedIsNotNone("result", result)
        if result:
            self.assertLoggedEqual("text", 'The answer.', result.get('text'))
            self.assertLoggedEqual("reasoning", 'I thought about it.', result.get('reasoning'))

    def test_ollama_reasoning_field_is_captured(self) -> None:
        """Ollama-style 'reasoning' field is captured into response['reasoning']."""
        client = CustomClient(_create_test_settings())
        body = self._make_api_response_body('The answer.', {'reasoning': 'I thought about it.'})
        mock_resp = _mock_response(200, body)

        mock_httpx_client = MagicMock()
        mock_httpx_client.post.return_value = mock_resp

        with patch('httpx2.Client', return_value=mock_httpx_client):
            result = client._make_request(_create_test_request(), temperature=0.0)

        self.assertLoggedIsNotNone("result", result)
        if result:
            self.assertLoggedEqual("text", 'The answer.', result.get('text'))
            self.assertLoggedEqual("reasoning", 'I thought about it.', result.get('reasoning'))

    def test_ollama_thinking_model_empty_content_falls_back_to_reasoning(self) -> None:
        """When content is empty and reasoning is set (Ollama Qwen3), text falls back to reasoning."""
        client = CustomClient(_create_test_settings())
        body = self._make_api_response_body('', {'reasoning': 'The real translation.'})
        mock_resp = _mock_response(200, body)

        mock_httpx_client = MagicMock()
        mock_httpx_client.post.return_value = mock_resp

        with patch('httpx2.Client', return_value=mock_httpx_client):
            result = client._make_request(_create_test_request(), temperature=0.0)

        self.assertLoggedIsNotNone("result", result)
        if result:
            self.assertLoggedEqual("text falls back to reasoning", 'The real translation.', result.get('text'))
            self.assertLoggedEqual("reasoning preserved", 'The real translation.', result.get('reasoning'))

    @skip_if_debugger_attached
    def test_empty_content_and_no_reasoning_raises_error(self) -> None:
        """Empty content with no reasoning raises TranslationResponseError."""
        client = CustomClient(_create_test_settings())
        mock_resp = _mock_response(200, self._make_api_response_body(''))

        mock_httpx_client = MagicMock()
        mock_httpx_client.post.return_value = mock_resp

        with patch('httpx2.Client', return_value=mock_httpx_client):
            with self.assertRaises(TranslationResponseError) as ctx:
                client._make_request(_create_test_request(), temperature=0.0)

        self.assertLoggedIsInstance("error type", ctx.exception, TranslationResponseError)


class TestCustomClientStreamingChunk(LoggedTestCase):
    """Tests for _process_streaming_chunk handling of Ollama reasoning field."""

    def _make_chunk(self, content : str|None = None, reasoning_content : str|None = None, reasoning : str|None = None, finish_reason : str|None = None) -> dict[str, Any]:
        """Build a minimal streaming chunk dict."""
        delta : dict[str, Any] = {}
        if content is not None:
            delta['content'] = content
        if reasoning_content is not None:
            delta['reasoning_content'] = reasoning_content
        if reasoning is not None:
            delta['reasoning'] = reasoning
        choice : dict[str, Any] = {'delta': delta}
        if finish_reason is not None:
            choice['finish_reason'] = finish_reason
        return {'choices': [choice]}

    def test_streaming_reasoning_content_is_accumulated(self) -> None:
        """OpenAI-style delta.reasoning_content chunks are accumulated into reasoning."""
        client = CustomClient(_create_test_settings())
        request = _create_test_request(streaming=True)
        accumulated : dict[str, Any] = {}

        client._process_streaming_chunk(request, self._make_chunk(reasoning_content='Step 1. '), accumulated)
        client._process_streaming_chunk(request, self._make_chunk(reasoning_content='Step 2.'), accumulated)

        self.assertLoggedEqual("reasoning accumulated", 'Step 1. Step 2.', accumulated.get('reasoning'))

    def test_streaming_ollama_reasoning_is_accumulated(self) -> None:
        """Ollama-style delta.reasoning chunks are accumulated into reasoning."""
        client = CustomClient(_create_test_settings())
        request = _create_test_request(streaming=True)
        accumulated : dict[str, Any] = {}

        client._process_streaming_chunk(request, self._make_chunk(reasoning='Part 1. '), accumulated)
        client._process_streaming_chunk(request, self._make_chunk(reasoning='Part 2.'), accumulated)

        self.assertLoggedEqual("reasoning accumulated", 'Part 1. Part 2.', accumulated.get('reasoning'))

    def test_streaming_finish_reason_falls_back_to_reasoning(self) -> None:
        """When content is empty but reasoning was accumulated, text is set to reasoning on finish."""
        client = CustomClient(_create_test_settings())
        request = _create_test_request(streaming=True)
        accumulated : dict[str, Any] = {}

        # Accumulate only reasoning, no content
        client._process_streaming_chunk(request, self._make_chunk(reasoning='The translation.'), accumulated)
        # Finish chunk with no content
        client._process_streaming_chunk(request, self._make_chunk(finish_reason='stop'), accumulated)

        self.assertLoggedEqual("text falls back to reasoning", 'The translation.', accumulated.get('text'))
        self.assertLoggedEqual("reasoning preserved", 'The translation.', accumulated.get('reasoning'))

    def test_streaming_usage_only_chunk_cost_is_captured(self) -> None:
        """A final usage-only SSE chunk still contributes OpenRouter's cost."""
        client = CustomClient(_create_test_settings(streaming=True))
        request = _create_test_request(streaming=True)
        accumulated : dict[str, Any] = {}

        client._process_streaming_chunk(request, self._make_chunk(content='Translated.'), accumulated)
        client._process_streaming_chunk(request, {
            'choices': [],
            'usage': {
                'prompt_tokens': 11,
                'completion_tokens': 22,
                'total_tokens': 33,
                'cost': 0.0042,
            },
        }, accumulated)

        self.assertLoggedEqual("streaming reported cost", 0.0042, accumulated.get('cost'))

