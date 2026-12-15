"""Local ONNX embeddings shared by FAQ ingestion and retrieval."""

from typing import Any
import os
from pathlib import Path

from src.config import settings


class EmbeddingAdapter:
    """Embed documents and queries in the same, explicitly described vector space."""

    def __init__(
        self,
        provider: str | None = None,
        model: str | None = None,
        dimensions: int | None = None,
    ):
        configured_provider = provider or settings.EMBEDDING_PROVIDER or "onnx"
        self.provider = configured_provider.lower()
        if self.provider in {"google", "gemini"}:
            self.provider = "google"
            self.model = model or settings.EMBEDDING_MODEL or "text-embedding-004"
            self.dimensions = dimensions or settings.EMBEDDING_DIMENSIONS or 768
        else:
            self.provider = "onnx"
            self.model = model or settings.EMBEDDING_MODEL or "all-MiniLM-L6-v2"
            self.dimensions = dimensions or settings.EMBEDDING_DIMENSIONS or 384
        self._embedding_function: Any = None

    def get_manifest(self) -> dict[str, Any]:
        return {
            "embedding_provider": self.provider,
            "embedding_model": self.model,
            "embedding_dimensions": self.dimensions,
            "embedding_schema": "parrotgo-faq-v2",
            "embedding_metric": "cosine",
        }

    def _get_embedding_function(self):
        if self.provider == "google":
            if self._embedding_function is None:
                from google import genai

                client = genai.Client(api_key=settings.GEMINI_API_KEY)

                def _embed_google(texts: list[str]) -> list[list[float]]:
                    res = client.models.embed_content(
                        model=self.model,
                        contents=texts,
                    )
                    return [e.values for e in res.embeddings]

                self._embedding_function = _embed_google
            return self._embedding_function

        if self.provider != "onnx":
            raise ValueError(f"Unsupported FAQ embedding provider: {self.provider}")
        if self.model != "all-MiniLM-L6-v2" or self.dimensions != 384:
            raise ValueError("ONNX FAQ embeddings require all-MiniLM-L6-v2 with 384 dimensions")
        if self._embedding_function is None:
            from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
            cache = os.getenv('RAG_ONNX_CACHE_PATH')
            if cache:
                ONNXMiniLM_L6_V2.DOWNLOAD_PATH = Path(cache)
                files = ('model.onnx', 'tokenizer.json', 'config.json', 'special_tokens_map.json', 'tokenizer_config.json', 'vocab.txt')
                if not all((Path(cache) / 'onnx' / name).is_file() for name in files):
                    raise RuntimeError('Packaged ONNX cache missing; rebuild the image')
            self._embedding_function = ONNXMiniLM_L6_V2(
                preferred_providers=["CPUExecutionProvider"]
            )
        return self._embedding_function

    def warmup(self):
        """Load local model/tokenizer before the first actual search."""
        function = self._get_embedding_function()
        if self.provider == 'onnx':
            function._download_model_if_not_exists()
            _ = function.model, function.tokenizer

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Produce real vectors, including when RAG is disabled during data ingestion."""
        if not texts:
            return []
        if any(not isinstance(text, str) or not text.strip() for text in texts):
            raise ValueError("Embedding input must contain non-empty text")
        vectors = self._get_embedding_function()(texts)
        result = [[float(value) for value in vector] for vector in vectors]
        if any(len(vector) != self.dimensions for vector in result):
            raise ValueError("Embedding dimensions do not match the configured manifest")
        return result
