import asyncio
import json
import logging
from unittest.mock import patch

import pytest
from llama_index.core.readers.base import BaseReader
from llama_index.core.schema import Document
from web_router.types import ExtractedDocument, ExtractResponse
from web_router.types_errors import ExtractFailure

from llama_index.readers.webrouter import WebRouterWebReader


@pytest.fixture
def router():
    with patch("web_router.WebRouter") as mock_router_class:
        yield mock_router_class.return_value


def test_class():
    names_of_base_classes = [b.__name__ for b in WebRouterWebReader.__mro__]
    assert BaseReader.__name__ in names_of_base_classes
    assert WebRouterWebReader.class_name() == "WebRouterWebReader"


def test_router_ignores_environment():
    with patch("web_router.WebRouter") as mock_router_class:
        WebRouterWebReader(provider_config={"jina": {"api_key": "k"}})
    mock_router_class.assert_called_once_with(
        use_environment=False, provider_config={"jina": {"api_key": "k"}}
    )


def test_load_data(router):
    router.extract.return_value = ExtractResponse(
        provider="jina",
        documents=[
            ExtractedDocument(
                url="https://example1.com",
                title="Example 1",
                content="# Page 1",
                published_date="2026-01-01",
            ),
            ExtractedDocument(url="https://example2.com", content="# Page 2"),
        ],
    )

    documents = WebRouterWebReader().load_data(
        ["https://example1.com", "https://example2.com"]
    )

    router.extract.assert_called_once_with(
        ["https://example1.com", "https://example2.com"],
        provider=None,
        format="markdown",
        timeout=None,
        data_apis=False,
    )
    assert all(isinstance(doc, Document) for doc in documents)
    assert [doc.id_ for doc in documents] == [
        "https://example1.com",
        "https://example2.com",
    ]
    assert documents[0].text == "# Page 1"
    assert documents[0].metadata == {
        "url": "https://example1.com",
        "title": "Example 1",
        "published_date": "2026-01-01",
        "provider": "jina",
    }
    assert documents[1].metadata["title"] == ""


def test_options_are_passed(router):
    router.extract.return_value = ExtractResponse(provider="firecrawl")
    reader = WebRouterWebReader(provider="firecrawl", format="text", timeout=20)

    assert reader.load_data(["https://example.com"]) == []
    router.extract.assert_called_once_with(
        ["https://example.com"],
        provider="firecrawl",
        format="text",
        timeout=20,
        data_apis=False,
    )


def test_failures_are_logged_and_skipped(router, caplog):
    router.extract.return_value = ExtractResponse(
        provider="jina",
        documents=[ExtractedDocument(url="https://example1.com", content="Page 1")],
        failures=[ExtractFailure(url="https://example2.com", error="HTTP 404")],
    )

    with caplog.at_level(logging.WARNING):
        documents = WebRouterWebReader().load_data(
            ["https://example1.com", "https://example2.com"]
        )

    assert [doc.metadata["url"] for doc in documents] == ["https://example1.com"]
    assert "https://example2.com: HTTP 404" in caplog.text


def test_empty_list_makes_no_call(router):
    assert WebRouterWebReader().load_data([]) == []
    router.extract.assert_not_called()


def test_single_string_is_rejected(router):
    with pytest.raises(TypeError):
        WebRouterWebReader().load_data("https://example.com")
    router.extract.assert_not_called()


def test_aload_data(router):
    router.extract.return_value = ExtractResponse(
        provider="jina",
        documents=[ExtractedDocument(url="https://example.com", content="Page")],
    )

    documents = asyncio.run(WebRouterWebReader().aload_data(["https://example.com"]))

    assert [doc.text for doc in documents] == ["Page"]


def test_serialization_leaves_out_credentials(router):
    reader = WebRouterWebReader(
        provider="firecrawl",
        provider_config={"firecrawl": {"api_key": "synthetic-secret"}},
    )

    serialized = json.dumps(reader.to_dict())

    assert "synthetic-secret" not in serialized
    assert "provider_config" not in serialized
    assert reader.to_dict()["provider"] == "firecrawl"


def test_close(router):
    WebRouterWebReader().close()
    router.close.assert_called_once_with()
