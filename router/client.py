"""One decisions request per PR.

Two providers, one request shape:
  gemini     POST https://generativelanguage.googleapis.com/v1beta/decisions  (x-goog-api-key)
             body {"model", "input", "questions"}
  decisions  POST <url>, e.g. a LiteLLM proxy or vllm-sr /v1/systemone serving d3   (Bearer token)
             body {"model", "state", "questions"}

Questions use the decisions types: noul (yes/no probability), choice, score.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/decisions"


class ModelError(RuntimeError):
    pass


@dataclass
class Reply:
    answers: dict
    ms: float
    input_tokens: int | None = None
    raw_usage: dict = field(default_factory=dict)


class DecisionsClient:
    def __init__(self, provider: str, model: str, api_key: str | None, url: str | None = None, timeout_s: float = 20.0):
        self.provider, self.model, self.key, self.timeout = provider, model, api_key, timeout_s
        self.url = url or GEMINI_URL

    def ask(self, text: str, questions: dict) -> Reply:
        headers = {"content-type": "application/json"}
        body = {"model": self.model, "questions": questions}
        if self.provider == "gemini":
            body["input"] = text
            if self.key:
                headers["x-goog-api-key"] = self.key
        else:
            body["state"] = text
            if self.key:
                headers["authorization"] = f"Bearer {self.key}"
        req = urllib.request.Request(self.url, json.dumps(body).encode(), headers)
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = json.load(r)
        except urllib.error.HTTPError as e:
            raise ModelError(f"HTTP {e.code}: {e.read()[:300]!r}") from e
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            raise ModelError(str(e)) from e
        ms = (time.perf_counter() - t0) * 1000
        if not isinstance(data, dict) or not isinstance(data.get("answers"), dict):
            raise ModelError("response has no answers")
        usage = data.get("usage") or {}
        tokens = usage.get("total_input_tokens", usage.get("input_tokens"))
        return Reply(answers=data["answers"], ms=ms, input_tokens=tokens, raw_usage=usage)
