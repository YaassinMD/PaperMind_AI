from typing import List, Dict, Any, Optional, Tuple
import httpx
from app.core.config import settings
from app.core.logging import logger


class OllamaError(Exception):
    """Base exception for Ollama LLM errors."""
    pass


class OllamaConnectionError(OllamaError):
    """Raised when connection to Ollama server fails."""
    pass


class OllamaModelNotFoundError(OllamaError):
    """Raised when the specified model is not pulled in Ollama."""
    pass


class OllamaTimeoutError(OllamaError):
    """Raised when an Ollama request times out."""
    pass


class OllamaService:
    """
    Direct HTTP client for local Ollama LLM runtime (/api/chat, /api/tags).
    Never uses paid APIs, fabricated answers, or silent fallbacks.
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[float] = None,
    ):
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.model = model or settings.OLLAMA_MODEL
        self.timeout = timeout or settings.OLLAMA_TIMEOUT
        # Max character limit for context to avoid local model out-of-memory
        self.max_context_chars = 16000

    def check_connection(self) -> Tuple[bool, str]:
        """
        Check if the local Ollama server is reachable over HTTP.
        """
        try:
            with httpx.Client(timeout=3.0) as client:
                res = client.get(f"{self.base_url}/api/tags")
                if res.status_code == 200:
                    return True, "Ollama service is reachable and responsive."
                return False, f"Ollama returned HTTP status {res.status_code}."
        except httpx.ConnectError:
            return (
                False,
                f"Could not connect to Ollama server at {self.base_url}. Ensure the Ollama daemon is running.",
            )
        except Exception as e:
            return False, f"Ollama connection check failed: {str(e)}"

    def get_available_models(self) -> List[str]:
        """
        Retrieve list of locally pulled Ollama models.
        """
        try:
            with httpx.Client(timeout=5.0) as client:
                res = client.get(f"{self.base_url}/api/tags")
                if res.status_code == 200:
                    data = res.json()
                    return [m.get("name", "") for m in data.get("models", [])]
                return []
        except Exception as e:
            logger.warning(f"Failed to query Ollama tags: {e}")
            return []

    def check_model_available(self) -> Tuple[bool, List[str], str]:
        """
        Verify whether the configured default model exists in Ollama.
        """
        connected, msg = self.check_connection()
        if not connected:
            return False, [], msg

        models = self.get_available_models()
        # Check base name match (e.g. qwen2.5:3b or qwen2.5:3b:latest)
        base_target = self.model.split(":")[0]
        match = any(
            self.model == m or m.startswith(f"{self.model}:") or m.startswith(f"{base_target}:")
            for m in models
        )
        if match:
            return True, models, f"Model '{self.model}' is available in Ollama."
        return (
            False,
            models,
            f"Configured model '{self.model}' is not installed in Ollama. Available models: {models}. Run: `ollama run {self.model}`",
        )

    def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        format: Optional[str] = None,
        temperature: float = 0.2,
        timeout_seconds: Optional[float] = None,
    ) -> str:
        """
        Send chat request to Ollama /api/chat.
        Returns the assistant's text response.
        """
        full_messages = []
        if system_prompt:
            full_messages.append({"role": "system", "content": system_prompt})
        full_messages.extend(messages)

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": full_messages,
            "stream": False,
            "options": {
                "temperature": temperature,
            },
        }
        if format:
            payload["format"] = format

        effective_timeout = float(
            timeout_seconds if timeout_seconds is not None else self.timeout
        )
        if effective_timeout <= 0:
            raise ValueError("timeout_seconds must be greater than zero")

        try:
            timeout_config = httpx.Timeout(
                effective_timeout,
                connect=min(10.0, effective_timeout),
            )
            with httpx.Client(timeout=timeout_config) as client:
                response = client.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                )

                if response.status_code == 404:
                    raise OllamaModelNotFoundError(
                        f"Model '{self.model}' not found in Ollama. Please run `ollama pull {self.model}`."
                    )
                elif response.status_code != 200:
                    raise OllamaError(
                        f"Ollama returned HTTP error {response.status_code}: {response.text}"
                    )

                data = response.json()
                content = data.get("message", {}).get("content", "")
                if not content:
                    raise OllamaError("Ollama returned an empty response.")
                return content.strip()

        except httpx.ConnectError:
            raise OllamaConnectionError(
                f"Cannot connect to Ollama at {self.base_url}. Ensure Ollama is running (`ollama serve`)."
            )
        except httpx.TimeoutException as exc:
            raise OllamaTimeoutError(
                f"Ollama request timed out after {effective_timeout:g}s for model '{self.model}'."
            ) from exc
        except (OllamaError, OllamaConnectionError, OllamaModelNotFoundError, OllamaTimeoutError):
            raise
        except Exception as e:
            raise OllamaError(f"Unexpected error communicating with Ollama: {str(e)}")


ollama_service = OllamaService()
