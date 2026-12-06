# WebRouter Web Page Reader

[WebRouter](https://github.com/Nimbleway/webrouter) is an open-source (Apache-2.0) Python library that puts one interface in front of several web search and extraction providers. Each call goes to one provider and falls back to the next if that call fails. See the [WebRouter documentation](https://docs.webrouter.net/).

`WebRouterWebReader` reads web pages into LlamaIndex Documents, one per page, as markdown by default.

**No API key is needed.** By default, pages are read through keyless providers. Provider keys in the process environment are ignored. To use a credentialed provider, supply its key explicitly through `provider_config`; calls using that key are billed to its account.

WebRouter needs Python 3.11 or later.

## Installation

```bash
pip install llama-index-readers-webrouter
```

## Usage

```python
from llama_index.core import VectorStoreIndex
from llama_index.readers.webrouter import WebRouterWebReader

reader = WebRouterWebReader()
documents = reader.load_data(["https://docs.python.org/3/whatsnew/3.13.html"])

index = VectorStoreIndex.from_documents(documents)
print(index.as_query_engine().query("What is new in the interpreter?"))
```

Each Document uses its URL as the document id and carries `url`, `title`, `published_date` and the `provider` that served it in the metadata. URLs that could not be read are logged as warnings and left out. `aload_data` and `lazy_load_data` work too.

Options:

- `provider`: send every extraction to one provider, e.g. `"firecrawl"`, instead of letting WebRouter pick.
- `format`: `"markdown"` (default), `"text"` or `"html"`.
- `timeout`: seconds to wait for each extraction call.
- `provider_config`: explicit provider settings, kept out of the reader's serialized fields.

To use one credentialed provider, pass its key from your application's secret store (`firecrawl_key` below):

```python
reader = WebRouterWebReader(
    provider="firecrawl",
    provider_config={"firecrawl": {"api_key": firecrawl_key}},
)
```

For an agent that searches the web and reads pages on its own, see the companion tool spec, [`llama-index-tools-webrouter`](https://github.com/yogev-nimble/llama-index-tools-webrouter).

## Development

```bash
pip install -e ".[test]"
ruff check . && ruff format --check .
mypy llama_index
pytest
```

The tests run offline, including credential-isolation checks against the real WebRouter library with synthetic keys and mock HTTP transports.

## Support and license

This package is maintained by the WebRouter maintainers. Report problems in this repository's [issues](https://github.com/yogev-nimble/llama-index-tools-webrouter/issues). Licensed under Apache-2.0.
