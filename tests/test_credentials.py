"""Credential boundaries exercised through the released WebRouter library."""

import asyncio
import json
import os

import httpx
import pytest
from web_router.exceptions import ConfigurationError

from llama_index.tools.webrouter import WebRouterToolSpec


@pytest.fixture
def isolated_environment(monkeypatch, tmp_path):
    for name in tuple(os.environ):
        monkeypatch.delenv(name)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("BRAVE_API_KEY", "synthetic-ambient-brave")
    monkeypatch.setenv("FIRECRAWL_API_KEY", "synthetic-ambient-firecrawl")
    monkeypatch.setenv("EXA_API_KEY", "synthetic-ambient-exa")


def invoke(spec, operation, async_call):
    arguments = (
        {"query": "Python"}
        if operation == "search"
        else {"urls": ["https://example.com"]}
    )
    if async_call:
        tool = next(t for t in spec.to_tool_list() if t.metadata.name == operation)
        return asyncio.run(tool.acall(**arguments)).raw_output
    return getattr(spec, operation)(**arguments)


@pytest.mark.parametrize(
    "operation,provider", [("search", "brave"), ("extract", "firecrawl")]
)
@pytest.mark.parametrize("async_call", [False, True])
@pytest.mark.parametrize("explicit", [False, True])
def test_credentials_on_real_requests(
    isolated_environment, operation, provider, async_call, explicit
):
    requests = []
    key = "synthetic-explicit-key"

    def respond(request):
        requests.append(request)
        header = "X-Subscription-Token" if provider == "brave" else "Authorization"
        assert request.headers[header] == (
            key if provider == "brave" else f"Bearer {key}"
        )
        assert "synthetic-ambient" not in str(request.headers)
        if operation == "search":
            return httpx.Response(
                200,
                json={
                    "web": {
                        "results": [
                            {
                                "url": "https://example.com",
                                "title": "Python",
                                "description": "Search result",
                            }
                        ]
                    }
                },
            )
        return httpx.Response(
            200,
            json={
                "success": True,
                "data": {
                    "markdown": "# Python",
                    "metadata": {"sourceURL": "https://example.com"},
                },
            },
        )

    config = {provider: {"transport": httpx.MockTransport(respond)}}
    if explicit:
        config[provider]["api_key"] = key
    spec = WebRouterToolSpec(
        search_provider="brave", extract_provider="firecrawl", provider_config=config
    )
    try:
        schemas = json.dumps([t.metadata.to_openai_tool() for t in spec.to_tool_list()])
        assert "provider_config" not in schemas
        assert "synthetic-" not in schemas
        if explicit:
            documents = invoke(spec, operation, async_call)
            assert len(requests) == 1
            assert documents[0].metadata["provider"] == provider
            assert documents[0].text
        else:
            with pytest.raises(ConfigurationError) as error:
                invoke(spec, operation, async_call)
            assert not requests
            assert "synthetic-" not in str(error.value)
    finally:
        spec.router.close()


def test_environment_only_providers_are_not_eligible(isolated_environment):
    spec = WebRouterToolSpec()
    try:
        search = spec.router.get_provider("auto")
        extract = spec.router.get_extract_provider("auto")
        assert "brave" not in search.members
        assert "exa" not in search.members
        assert "exa" not in extract.members
    finally:
        spec.router.close()


@pytest.mark.parametrize("async_call", [False, True])
def test_auto_extract_stays_keyless(isolated_environment, async_call):
    requests = []

    def respond(request):
        requests.append(request)
        assert "authorization" not in request.headers
        assert "synthetic-ambient" not in str(request.headers)
        return httpx.Response(
            200, json={"success": True, "data": {"markdown": "# Python"}}
        )

    spec = WebRouterToolSpec(
        provider_config={
            "auto": {"chain": [("firecrawl", {"allow_keyless": True})]},
            "firecrawl": {"transport": httpx.MockTransport(respond)},
        }
    )
    try:
        documents = invoke(spec, "extract", async_call)
        assert len(requests) == 1
        assert documents[0].text == "# Python"
    finally:
        spec.router.close()
