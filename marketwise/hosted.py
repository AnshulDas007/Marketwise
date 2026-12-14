"""Configure an organisation-hosted Ollama server without a local inference fallback."""

import os
from urllib.parse import urlsplit

import httpx
from langchain_ollama import ChatOllama
from pydantic import SecretStr


class ServerAuth(httpx.Auth):
    def __init__(self, token: str):
        self.token = SecretStr(token)

    def auth_flow(self, request):
        # The SDK can otherwise attach an unrelated OLLAMA_API_KEY from the shell.
        request.headers.pop("Authorization", None)
        if self.token:
            request.headers["Authorization"] = f"Bearer {self.token.get_secret_value()}"
        yield request


def hosted_model() -> ChatOllama | None:
    url = os.getenv("MARKETWISE_OLLAMA_URL", "").strip()
    name = os.getenv("MARKETWISE_OLLAMA_MODEL", "").strip()
    token = os.getenv("MARKETWISE_OLLAMA_TOKEN", "").strip()
    if not any((url, name, token)):
        return None
    server = urlsplit(url)
    if (
        server.scheme != "https"
        or not server.hostname
        or server.hostname in {"localhost", "127.0.0.1", "::1"}
        or server.username is not None
        or server.query
        or server.fragment
        or not name
        or not token.isascii()
        or any(ch.isspace() for ch in url + token)
    ):
        raise ValueError("Check the hosted server URL, model name and optional token.")
    return ChatOllama(
        base_url=url,
        model=name,
        temperature=0,
        validate_model_on_init=False,
        client_kwargs={
            "auth": ServerAuth(token),
            "follow_redirects": False,
            "timeout": httpx.Timeout(75.0, connect=8.0),
            "trust_env": False,
        },
    )
