import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types


class GeminiClient:
    """Cliente isolado no app `ia` para comunicação com a API Google Gemini."""

    def __init__(self) -> None:
        base_dir = Path(__file__).resolve().parents[2]
        load_dotenv(base_dir / ".env")

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "A variável de ambiente GEMINI_API_KEY não está configurada."
            )

        self.client = genai.Client(api_key=api_key)

    @staticmethod
    def chave_configurada() -> bool:
        base_dir = Path(__file__).resolve().parents[2]
        load_dotenv(base_dir / ".env")
        return bool((os.getenv("GEMINI_API_KEY") or "").strip())

    def create_chat(
        self,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
        system_instruction: str | None = None,
    ):
        """Cria uma sessão de chat aplicando modelo e parâmetros opcionais."""
        selected_model = model or os.getenv(
            "GEMINI_MODEL",
            "gemini-3.5-flash-lite",
        )
        config_kwargs = {}
        if temperature is not None:
            config_kwargs["temperature"] = float(temperature)
        if max_output_tokens is not None:
            config_kwargs["max_output_tokens"] = int(max_output_tokens)
        if system_instruction:
            config_kwargs["system_instruction"] = system_instruction

        if config_kwargs:
            config = types.GenerateContentConfig(**config_kwargs)
            return self.client.chats.create(model=selected_model, config=config)

        return self.client.chats.create(model=selected_model)

    def send_message(self, chat, message: str) -> str:
        """Envia uma mensagem à sessão e retorna apenas o texto gerado."""
        response = chat.send_message(message)
        return response.text

    def testar_conexao(
        self,
        model: str | None = None,
        temperature: float | None = None,
    ) -> dict:
        """Executa uma chamada mínima para validar conectividade e credenciais."""
        selected_model = model or os.getenv(
            "GEMINI_MODEL",
            "gemini-3.5-flash-lite",
        )
        inicio = time.monotonic()
        chat = self.create_chat(
            model=selected_model,
            temperature=temperature,
            max_output_tokens=32,
        )
        response = chat.send_message("Responda apenas com a palavra OK.")
        duracao_ms = int((time.monotonic() - inicio) * 1000)
        texto = getattr(response, "text", None) or str(response)
        return {
            "ok": True,
            "modelo": selected_model,
            "resposta": texto.strip()[:120],
            "duracao_ms": duracao_ms,
        }
