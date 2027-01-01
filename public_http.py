"""Bound each public provider lookup to one short request."""
import ssl
from urllib.request import Request, urlopen

import truststore

TLS = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


def read_public(url, data=None, *, limit=8_000_000):
    request = Request(url, data, {"User-Agent": "GenealogyToolkit/1.0 (historical research)"})
    with urlopen(request, timeout=20, context=TLS) as response:
        body = response.read(limit + 1)
    if len(body) > limit:
        raise ValueError("Response too large. Narrow the query.")
    return body
