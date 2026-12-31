"""Find dated publications in the public UANL newspaper catalog."""
import re
from datetime import date
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

from public_http import read_public

BASE = "https://hemerotecadigital.uanl.mx/items/"
RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"


def issues(period, page=1):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}(-[0-9]{2})?", period) or page < 1:
        raise ValueError("Choose YYYY-MM or YYYY-MM-DD and a positive page number.")
    date.fromisoformat(period + "-01" if len(period) == 7 else period)
    query = urlencode({"advanced[0][element_id]": 40, "advanced[0][type]": "contains",
                       "advanced[0][terms]": period, "output": "dcmes-xml", "page": page})
    try:
        root = ET.fromstring(read_public(BASE + "browse?" + query))
    except ET.ParseError:
        raise ValueError("Invalid UANL catalog response.") from None
    if root.tag != RDF + "RDF":
        raise ValueError("Expected UANL catalog metadata.")
    results = []
    for item in root:
        url = item.get(RDF + "about", "")
        title = item.findtext("{*}title", "").strip()
        # Omeka puts an escaped HTML link around the date.
        issued = re.sub(r"<[^>]*>", "", item.findtext("{*}date", "")).strip()
        if not re.fullmatch(re.escape(BASE) + r"show/[0-9]+", url) or not title:
            raise ValueError("Unexpected UANL item.")
        results.append({"title": title, "date": issued, "url": url})
    return results
