"""LLM and embedding provider abstraction.

* ``OllamaProvider`` – default local inference (e.g. qwen2.5:3b, nomic-embed-text).
* ``NullProvider``   – used when no LLM is configured/reachable; callers fall
  back to deterministic behaviour so search and eligibility keep working.
* ``HashEmbedder``   – deterministic, dependency-free fallback embedding
  (feature hashing over domain-expanded tokens + character trigrams). It is
  *not* a neural semantic model; it exists so dense retrieval remains
  testable offline. Documented in docs/KNOWN_LIMITATIONS.md.

Adding a new provider (e.g. a cloud API) means implementing ``LLMProvider``
and setting ``is_external=True`` so the consent guard applies.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import time
from abc import ABC, abstractmethod

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)


class LLMUnavailable(RuntimeError):
    pass


class LLMProvider(ABC):
    name = "abstract"
    is_external = False

    @abstractmethod
    def available(self) -> bool: ...

    @abstractmethod
    def generate(self, prompt: str, system: str | None = None, json_mode: bool = False,
                 temperature: float | None = None, max_tokens: int = 700) -> str: ...

    def generate_json(self, prompt: str, system: str | None = None) -> dict:
        raw = self.generate(prompt, system=system, json_mode=True)
        m = re.search(r"\{.*\}", raw, re.S)
        if not m:
            raise ValueError("LLM did not return JSON")
        return json.loads(m.group(0))


class NullProvider(LLMProvider):
    name = "none"

    def available(self) -> bool:
        return False

    def generate(self, *a, **k) -> str:
        raise LLMUnavailable("No LLM provider is configured")


class OllamaProvider(LLMProvider):
    name = "ollama"

    def __init__(self, base_url: str, model: str, temperature: float, num_ctx: int, timeout: float):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.temperature = temperature
        self.num_ctx = num_ctx
        self.timeout = timeout
        self._health: tuple[float, bool] = (0.0, False)

    def available(self) -> bool:
        ts, ok = self._health
        if time.monotonic() - ts < 30:
            return ok
        try:
            r = httpx.get(f"{self.base_url}/api/tags", timeout=2.0)
            names = [m.get("name", "") for m in r.json().get("models", [])] if r.status_code == 200 else []
            ok = any(n == self.model or n.split(":")[0] == self.model.split(":")[0] for n in names)
            if r.status_code == 200 and not ok:
                log.warning("Ollama is running but model %s is not pulled", self.model)
        except Exception:  # noqa: BLE001
            ok = False
        self._health = (time.monotonic(), ok)
        return ok

    def generate(self, prompt: str, system: str | None = None, json_mode: bool = False,
                 temperature: float | None = None, max_tokens: int = 700) -> str:
        msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        body = {"model": self.model, "messages": msgs, "stream": False,
                "options": {"temperature": self.temperature if temperature is None else temperature,
                            "num_ctx": self.num_ctx, "num_predict": max_tokens}}
        if json_mode:
            body["format"] = "json"
        try:
            r = httpx.post(f"{self.base_url}/api/chat", json=body, timeout=self.timeout)
            r.raise_for_status()
            return r.json()["message"]["content"]
        except Exception as e:  # noqa: BLE001
            self._health = (time.monotonic(), False)
            raise LLMUnavailable(str(e)) from e


# ---------------------------------------------------------------------------
# Embeddings
# ---------------------------------------------------------------------------
class Embedder(ABC):
    name = "abstract"
    dim = 768

    @abstractmethod
    def available(self) -> bool: ...

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]: ...


TOKEN_RE = re.compile(r"[a-z0-9]+")


class HashEmbedder(Embedder):
    def __init__(self, dim: int):
        self.dim = dim
        self.name = f"hash-v1-{dim}"

    def available(self) -> bool:
        return True

    def _vec(self, text: str) -> list[float]:
        from app.services.retrieval.text import expand_tokens, tokenize

        v = [0.0] * self.dim
        toks = expand_tokens(tokenize(text))
        feats = toks + [f"#{t[i:i + 3]}" for t in toks if len(t) > 4 for i in range(len(t) - 2)]
        for f in feats:
            h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "little")
            v[h % self.dim] += (1.0 if (h >> 63) & 1 else -1.0) * (0.5 if f.startswith("#") else 1.0)
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]


class OllamaEmbedder(Embedder):
    def __init__(self, base_url: str, model: str, dim: int, timeout: float):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.name = f"ollama:{model}"
        self.dim = dim
        self.timeout = timeout
        self._health: tuple[float, bool] = (0.0, False)

    def available(self) -> bool:
        ts, ok = self._health
        if time.monotonic() - ts < 30:
            return ok
        try:
            self.embed(["health check"])
            ok = True
        except Exception:  # noqa: BLE001
            ok = False
        self._health = (time.monotonic(), ok)
        return ok

    def embed(self, texts: list[str]) -> list[list[float]]:
        r = httpx.post(f"{self.base_url}/api/embed", json={"model": self.model, "input": texts},
                       timeout=self.timeout)
        r.raise_for_status()
        vecs = r.json()["embeddings"]
        if vecs and len(vecs[0]) != self.dim:
            raise ValueError(f"Embedding dimension {len(vecs[0])} != configured SC_EMBEDDING_DIM {self.dim}")
        return vecs


_llm: LLMProvider | None = None
_embedder: Embedder | None = None


def get_llm() -> LLMProvider:
    global _llm
    if _llm is None:
        s = get_settings()
        if s.llm_provider == "ollama":
            _llm = OllamaProvider(s.llm_base_url, s.llm_model, s.llm_temperature, s.llm_context_length,
                                  s.llm_timeout_seconds)
            _llm.is_external = s.llm_is_external
        else:
            _llm = NullProvider()
    return _llm


def get_embedder() -> Embedder:
    """Return the configured embedder, falling back to HashEmbedder if unreachable."""
    global _embedder
    s = get_settings()
    if _embedder is None or (isinstance(_embedder, HashEmbedder) and s.embedding_provider == "ollama"
                             and _embedder_retry_due()):
        if s.embedding_provider == "ollama":
            emb = OllamaEmbedder(s.llm_base_url, s.embedding_model, s.embedding_dim, s.llm_timeout_seconds)
            if emb.available():
                _embedder = emb
                return emb
            log.warning("Ollama embedding model unavailable; using deterministic hash embeddings")
        _embedder = HashEmbedder(s.embedding_dim)
    return _embedder


_last_retry = [0.0]


def _embedder_retry_due() -> bool:
    if time.monotonic() - _last_retry[0] > 300:
        _last_retry[0] = time.monotonic()
        return True
    return False


def set_providers(llm: LLMProvider | None = None, embedder: Embedder | None = None) -> None:
    """Testing hook / runtime override."""
    global _llm, _embedder
    if llm is not None:
        _llm = llm
    if embedder is not None:
        _embedder = embedder
