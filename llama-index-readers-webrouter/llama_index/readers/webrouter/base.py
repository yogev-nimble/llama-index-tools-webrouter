"""WebRouter web page reader."""

import logging
from collections.abc import Iterable
from typing import Any, Literal

from llama_index.core.bridge.pydantic import Field, PrivateAttr
from llama_index.core.readers.base import BasePydanticReader
from llama_index.core.schema import Document

logger = logging.getLogger(__name__)


class WebRouterWebReader(BasePydanticReader):
    """
    Read web pages into Documents through WebRouter.

    WebRouter sends each extraction to one of several providers and falls back
    to the next if that call fails. No API key is needed. Provider credentials
    are read only from the explicit provider_config argument; environment
    credentials are ignored.
    """

    is_remote: bool = True
    provider: str | None = Field(
        default=None,
        description="Send every extraction to this provider. None lets WebRouter pick.",
    )
    format: Literal["markdown", "text", "html"] = Field(
        default="markdown", description="Format of the extracted page content."
    )
    timeout: float | None = Field(
        default=None, description="Seconds to wait for each extraction call."
    )

    _router: Any = PrivateAttr()

    def __init__(
        self,
        provider: str | None = None,
        format: Literal["markdown", "text", "html"] = "markdown",
        timeout: float | None = None,
        *,
        provider_config: dict[str, dict[str, Any]] | None = None,
    ) -> None:
        """
        Initialize with parameters.

        Args:
            provider: Send every extraction to this provider, e.g. "firecrawl".
                None lets WebRouter pick one and fall back.
            format: "markdown" (default), "text" or "html".
            timeout: Seconds to wait for each extraction call.
            provider_config: Explicit provider settings, e.g.
                {"firecrawl": {"api_key": "..."}}. Keys in the process
                environment are ignored. Calls using an explicit key are billed
                to that key. Not stored in the reader's serialized fields.

        """
        from web_router import WebRouter

        fields: dict[str, Any] = {
            "provider": provider,
            "format": format,
            "timeout": timeout,
        }
        super().__init__(**fields)
        self._router = WebRouter(use_environment=False, provider_config=provider_config)

    @classmethod
    def class_name(cls) -> str:
        return "WebRouterWebReader"

    def lazy_load_data(self, urls: list[str]) -> Iterable[Document]:
        """
        Read web pages and yield one Document per page that could be read.

        Args:
            urls: The http(s) URLs to read.

        Yields:
            Documents with the page content, using the URL as the document id,
            and the url, title, published_date and the provider that served it
            in the metadata. URLs that could not be read are logged and left out.

        """
        if isinstance(urls, str):
            raise TypeError("urls must be a list of URLs, not a single string")
        if not urls:
            return
        response = self._router.extract(
            urls,
            provider=self.provider,
            format=self.format,
            timeout=self.timeout,
            data_apis=False,
        )
        for failure in response.failures:
            logger.warning(
                "WebRouter could not read %s: %s", failure.url, failure.error
            )
        for page in response.documents:
            yield Document(
                id_=page.url,
                text=page.content,
                metadata={
                    "url": page.url,
                    "title": page.title,
                    "published_date": page.published_date,
                    "provider": response.provider,
                },
            )

    def close(self) -> None:
        """Close the underlying WebRouter and its HTTP connections."""
        self._router.close()
