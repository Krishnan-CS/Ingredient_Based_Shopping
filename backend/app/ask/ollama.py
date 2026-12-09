"""The model client (design, "Validation and one retry" and "Client and configuration").

`Interpreter` is the one method the API needs, so tests use a fake and a hosted provider could be added later.
The request text is sent to the configured model service only, and never logged.
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Protocol

import httpx
from pydantic import ValidationError

from app.ask.prompt import system_prompt
from app.ask.schema import Interpretation, output_format

log = logging.getLogger("app.ask")

TIMEOUT_S = 20.0
KEEP_ALIVE = "30m"


class AskUnavailable(Exception):
    """The model is off, did not answer in time, or did not answer in the schema after one retry."""


class Interpreter(Protocol):
    @property
    def model(self) -> str: ...

    def interpret(self, request: str) -> Interpretation:
        """Raises AskUnavailable."""
        ...


class OllamaInterpreter:
    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        timeout: float = TIMEOUT_S,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._model = model
        self._timeout = timeout
        self._client = httpx.Client(base_url=base_url, transport=transport)

    @property
    def model(self) -> str:
        return self._model

    def _body(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        return {
            "model": self._model,
            "messages": messages,
            "format": output_format(),
            "stream": False,
            "think": False,
            "keep_alive": KEEP_ALIVE,
            "options": {"temperature": 0},
        }

    def _chat(self, messages: list[dict[str, str]], deadline: float) -> str:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise AskUnavailable("The model did not answer in time.")
        try:
            res = self._client.post("/api/chat", json=self._body(messages), timeout=remaining)
        except httpx.TimeoutException:
            raise AskUnavailable("The model did not answer in time.") from None
        except httpx.HTTPError as e:
            log.warning("Model service unreachable: %s", type(e).__name__)
            raise AskUnavailable("The model service is not reachable.") from None
        if res.status_code != 200:
            log.warning("Model service answered %s", res.status_code)
            raise AskUnavailable("The model service returned an error.")
        try:
            return str(res.json()["message"]["content"])
        except (ValueError, KeyError, TypeError):
            raise AskUnavailable("The model service returned an unexpected reply.") from None

    def interpret(self, request: str) -> Interpretation:
        return _clean(self._interpret(request))

    def _interpret(self, request: str) -> Interpretation:
        deadline = time.monotonic() + self._timeout
        messages = [{"role": "system", "content": system_prompt()}, {"role": "user", "content": request}]
        content = self._chat(messages, deadline)
        try:
            return Interpretation.model_validate_json(content)
        except ValidationError as e:
            error = _summary(e)
        log.info("Model answer did not fit the schema; retrying once")
        messages += [
            {"role": "assistant", "content": content},
            {"role": "user", "content": f"That JSON is invalid: {error}. Answer again with valid JSON only."},
        ]
        content = self._chat(messages, deadline)
        try:
            return Interpretation.model_validate_json(content)
        except ValidationError:
            raise AskUnavailable("The model's answer did not fit the schema.") from None

    def close(self) -> None:
        self._client.close()


_THINK_SWITCH = re.compile(r"/(?:no_)?think\b")


def _clean(interpretation: Interpretation) -> Interpretation:
    """Ollama appends a "/no_think" switch to the request for some models (qwen3); drop it if the model echoes it
    back as something it did not understand."""
    kept = [x for x in (_THINK_SWITCH.sub("", n).strip() for n in interpretation.not_understood) if x]
    return interpretation.model_copy(update={"not_understood": kept})


def _summary(e: ValidationError) -> str:
    """The validation errors without the input values (they may quote the request)."""
    return "; ".join(f"{'.'.join(str(p) for p in err['loc']) or 'body'}: {err['msg']}" for err in e.errors())
