"""Model runtime (Lab 1 Part B, 1 point).

Every model call in this application goes through complete(messages, tools).
Nothing else may talk to Ollama directly.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

# Lab 2: configurable, so the same image works locally and against Ollama on AWS
# `or`, not a get() default: the K8s ConfigMap may set OLLAMA_BASE_URL to "" (empty),
# and get("X", default) returns "" in that case, which would give the URL "/api/chat".
OLLAMA_URL = (os.environ.get("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/") + "/api/chat"
DEFAULT_MODEL = os.environ.get("OLLAMA_MODEL") or "qwen2.5:3b"     # same model everywhere in Lab 2
DEFAULT_TIMEOUT = 600

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


def _clean_content(text: str | None) -> str:
    """Strip reasoning text that leaks into content.

    Three observed shapes:
      1. paired   <think>...</think>answer
      2. orphan   reasoning...</think>answer   (qwen3 with think=false)
      3. clean    answer
    """
    s = _THINK_RE.sub("", text or "")      
    if "</think>" in s:                     
        s = s.rsplit("</think>", 1)[1]
    return s.strip()


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any]


@dataclass
class ModelResponse:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)
    # Lab 2, Part 6: token tracking, from Ollama's prompt_eval_count / eval_count
    usage: dict[str, Any] = field(default_factory=dict)


NUM_CTX = 8192      # context window we ask Ollama for (see "num_ctx" below)


class ModelClient:
    """Interface the agent loop codes against."""

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> ModelResponse:
        raise NotImplementedError


class OllamaClient(ModelClient):
    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        url: str = OLLAMA_URL,
        timeout: int = DEFAULT_TIMEOUT,
        temperature: float = 0.0,
    ) -> None:
        self.model = model
        self.url = url
        self.timeout = timeout
        self.temperature = temperature

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> ModelResponse:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "think": False,  
            "keep_alive": "30m", 
            "options": {
                "temperature": self.temperature,
                # The tool schemas alone are ~2,400 tokens, and the loop
                # appends a tool result per call, so a two-step turn
                # passes Ollama's 4096 default and llama.cpp starts
                # re-processing the prompt on every iteration.
                "num_ctx": NUM_CTX,
            },
        }
        if tools:
            payload["tools"] = tools

        request = urllib.request.Request(
            self.url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError) as exc:
            raise RuntimeError(f"Ollama call failed: {exc}") from exc

        message = body.get("message", {}) or {}
        
        content = _clean_content(message.get("content")) 

        calls: list[ToolCall] = []
        for raw_call in message.get("tool_calls") or []:
            function = raw_call.get("function", {}) or {}
            arguments = function.get("arguments")
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except json.JSONDecodeError:
                    arguments = {"__malformed__": arguments}
            calls.append(
                ToolCall(name=function.get("name", ""), arguments=arguments or {})
            )

        usage = {
            "prompt_tokens": body.get("prompt_eval_count", 0),
            "completion_tokens": body.get("eval_count", 0),
            "model_ms": round(body.get("total_duration", 0) / 1e6, 1),
        }
        return ModelResponse(content=content, tool_calls=calls, raw=body, usage=usage)
