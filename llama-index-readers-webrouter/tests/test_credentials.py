"""Credential boundaries exercised through the released WebRouter library."""

import asyncio
import os

import httpx
import pytest
from web_router.exceptions import ConfigurationError

from llama_index.readers.webrouter import WebRouterWebReader


@pytest.fixture
def isolated_environment(monkeypatch, tmp_path):
    for name in tuple(os.environ):
        monkeypatch.delenv(name)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FIRECRAWL_API_KEY", "synthetic-ambient-firecrawl")
    monkeypatch.setenv("EXA_API_KEY", "synthetic-ambient-exa")


def load(reader, async_call):
    urls = ["https://example.com"]
    if async_call:
        return asyncio.run(reader.aload_data(urls))
    return reader.load_data(urls)


@pytest.mark.parametrize("async_call", [False, True])
@pytest.mark.parametrize("explicit", [False, True])
def test_credentials_on_real_requests(isolated_environment, async_call, explicit):
    requests = []
    key = "synthetic-explicit-key"

    def respond(request):
        requests.append(request)
        assert request.headers["Authorization"] == f"Bearer {key}"
        assert "synthetic-ambient" not in str(request.headers)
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

    config = {"firecrawl": {"transport": httpx.MockTransport(respond)}}
    if explicit:
        config["firecrawl"]["api_key"] = key
    reader = WebRouterWebReader(provider="firecrawl", provider_config=config)
    try:
        if explicit:
            documents = load(reader, async_call)
            assert len(requests) == 1
            assert documents[0].metadata["provider"] == "firecrawl"
            assert documents[0].text == "# Python"
        else:
            with pytest.raises(ConfigurationError) as error:
                load(reader, async_call)
            assert not requests
            assert "synthetic-" not in str(error.value)
    finally:
        reader.close()


def test_environment_only_providers_are_not_eligible(isolated_environment):
    reader = WebRouterWebReader()
    try:
        assert "exa" not in reader._router.get_extract_provider("auto").members
    finally:
        reader.close()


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

    reader = WebRouterWebReader(
        provider_config={
            "auto": {"chain": [("firecrawl", {"allow_keyless": True})]},
            "firecrawl": {"transport": httpx.MockTransport(respond)},
        }
    )
    try:
        documents = load(reader, async_call)
        assert len(requests) == 1
        assert documents[0].text == "# Python"
    finally:
        reader.close()
