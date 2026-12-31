"""Bound each public provider lookup to one short request."""
import ssl
from urllib.request import Request, urlopen

import truststore

TLS = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


def read_public(url, data=None):
    request = Request(url, data, {"User-Agent": "GenealogyToolkit/1.0 (historical research)"})
    with urlopen(request, timeout=20, context=TLS) as response:
        body = response.read(8_000_001)
    if len(body) > 8_000_000:
        raise ValueError("Response too large. Narrow the query.")
    return body
