import logging

import time
from typing import Any

from json import JSONDecodeError
import openai   # type: ignore

from PySubtrans.Helpers import FormatMessages
from PySubtrans.Helpers.Localization import _
from PySubtrans.Helpers.Parse import ParseRateLimitDelay
from PySubtrans.Options import SettingsType
from PySubtrans.SubtitleError import TranslationError, TranslationImpossibleError, TranslationResponseError
from PySubtrans.Translation import Translation
from PySubtrans.TranslationClient import TranslationClient
from PySubtrans.TranslationRequest import TranslationRequest

class OpenAIClient(TranslationClient):
    """
    Handles communication with OpenAI to request translations
    """
    def __init__(self, settings : SettingsType):
        super().__init__(settings)

        if not hasattr(openai, "OpenAI"):
            raise TranslationImpossibleError(_("The OpenAI library is out of date and must be updated"))

        openai.api_key = self.api_key or openai.api_key

        if not openai.api_key:
            raise TranslationImpossibleError(_("API key must be set in .env or provided as an argument"))

        self._emit_info(_("Translating with model {model}, Using API Base: {api_base}").format(
            model=self.model or _("default"),
            api_base=self.api_base or openai.base_url
        ))

        self.client: openai.OpenAI|None = None

    @property
    def api_key(self) -> str|None:
        return self.settings.get_str( 'api_key')

    @property
    def api_base(self) -> str|None:
        return self.settings.get_str( 'api_base')

    @property
    def model(self) -> str|None:
        return self.settings.get_str( 'model')

    @property
    def proxy_url(self) -> str|None:
        return self.settings.get_str_or_none('proxy')

    @property
    def reuse_client(self) -> bool:
        return self.settings.get_bool( 'reuse_client', True)

    def _request_translation(self, request: TranslationRequest, temperature: float|None = None) -> Translation|None:
        """
        Request a translation based on the provided prompt
        """
        logging.debug(f"Messages:\n{FormatMessages(request.prompt.messages)}")

        # If we're using a new client for each request, create it here
        temperature = temperature or self.temperature

        response = self._try_send_messages(request, temperature)

        translation = Translation(response) if response else None

        if translation:
            if translation.quota_reached:
                raise TranslationImpossibleError(_("Account quota reached, please upgrade your plan or wait until it renews"))

            if translation.reached_token_limit:
                raise TranslationError(_("Too many tokens in translation"), translation=translation)

        return translation

    def _send_messages(self, request: TranslationRequest, temperature: float) -> dict[str, Any]|None:
        """
        Communicate with the API
        """
        raise NotImplementedError

    def _abort(self) -> None:
        self.aborted = True
        if self.client:
            self.client.close()
        return super()._abort()
    
    def _try_send_messages(self, request: TranslationRequest, temperature: float) -> dict[str, Any]|None:
        for retry in range(self.max_retries + 1):
            if self.aborted:
                return None

            backoff_time = self.backoff_time * 2.0**retry

            try:
                if not self.client or not self.reuse_client:
                    self._create_client()

                response = self._send_messages(request, temperature)

                return response
            
            except TranslationResponseError as e:
                if retry < self.max_retries and not self.aborted:
                    self._emit_warning(_("Translation response error: {error}, retrying in {backoff_time} seconds...").format(
                        error=str(e), backoff_time=backoff_time
                    ))
                    time.sleep(backoff_time)
                    continue

            except openai.RateLimitError as e:
                if not self.aborted:
                    if getattr(e, 'code', None) == 'insufficient_quota':
                        raise TranslationImpossibleError(_("Account quota reached, please upgrade your plan"), error=e) from e

                    backoff_time = ParseRateLimitDelay(e.response.headers, backoff_time)
                    if backoff_time is None:
                        raise TranslationImpossibleError(_("Rate limit reset is too far away, please try again later"), error=e) from e

                    if retry < self.max_retries:
                        self._emit_warning(_("Rate limit hit, retrying in {backoff_time} seconds...").format(
                            backoff_time=backoff_time
                        ))
                        time.sleep(backoff_time)
                        continue

            except openai.APITimeoutError as e:
                if retry < self.max_retries and not self.aborted:
                    self._emit_warning(_("API Timeout, retrying in {backoff_time} seconds...").format(
                        backoff_time=backoff_time
                    ))
                    time.sleep(backoff_time)
                    continue

            except openai.APIStatusError as e:
                if retry < self.max_retries and not self.aborted:
                    logging.warning(_("API status error: {error}, retrying in {backoff_time} seconds...").format(
                        error=str(e), backoff_time=backoff_time
                    ))
                    time.sleep(backoff_time)
                    continue


            except JSONDecodeError as e:
                if retry < self.max_retries and not self.aborted:
                    self._emit_warning(_("Invalid response received, retrying in {backoff_time} seconds...").format(
                        backoff_time=backoff_time
                    ))
                    time.sleep(backoff_time)
                    continue

            except openai.APIConnectionError as e:
                if not self.aborted:
                    raise TranslationError(str(e), error=e) from e

            except TranslationImpossibleError:
                # Error that has no chance of success on retry
                if not self.aborted:
                    raise

            except TranslationError as e:
                # Error that is potentially recoverable
                if retry < self.max_retries and not self.aborted:
                    logging.warning(_("Translation error: {error}, retrying in {backoff_time} seconds...").format(
                        error=str(e), backoff_time=backoff_time
                    ))
                    time.sleep(backoff_time)
                    continue

            except Exception as e:
                raise TranslationImpossibleError(_("Unexpected error communicating with the provider"), error=e) from e

        if not self.aborted:
            raise TranslationImpossibleError(_("Failed to communicate with provider after {max_retries} retries").format(
                max_retries=self.max_retries
            ))

    def _create_client(self) -> None:
        http_client = None

        proxy_url = self.proxy_url
        if proxy_url:
            http_client = openai.DefaultHttpxClient(proxy=proxy_url)

        elif self.settings.get_bool( 'use_httpx'):
            if self.api_base is None:
                raise TranslationImpossibleError(_("API base must be set when using httpx"))

            http_client = openai.DefaultHttpxClient(base_url=self.api_base, follow_redirects=True)

        self.client = openai.OpenAI(api_key=openai.api_key, base_url=self.api_base or None, http_client=http_client)
