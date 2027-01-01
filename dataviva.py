"""Search Colombia's national archive through the open data catalog."""
import json
import re
from urllib.parse import urlencode

from public_http import read_public

DATA = "https://www.datos.gov.co/resource/r5h9-7h58.json"
ARCHIVE = "https://dataviva.archivogeneral.gov.co/explore/agn"
FIELDS = ("signatura_codificacion", "t_tulos", "fecha_inicial", "fecha_final",
          "volumen_folios", "nivel_descripci_n", "acceso", "cantidad_imagenes")


def search_dataviva(query: str, offset: int = 0, exact_call_number: bool = False) -> dict[str, object]:
    """Search Colombian headings or supply a complete signatura with exact_call_number=True.

    Public entries with scans include a gallery link. Verify the folio in the viewer.
    """
    query = " ".join(query.split())
    if not 2 <= len(query) <= 100 or offset < 0:
        raise ValueError("Use 2–100 characters and a nonnegative offset.")
    field = "signatura_codificacion" if exact_call_number else "$q"
    params = {field: query, "$order": ":id", "$limit": 21, "$offset": offset}
    rows = json.loads(read_public(DATA + "?" + urlencode(params)))
    if not isinstance(rows, list) or len(rows) > 21:
        raise ValueError("Unexpected DataViva catalog response.")
    matches = []
    for row in rows[:20]:
        if not isinstance(row, dict) or not isinstance(row.get("url"), dict):
            raise ValueError("Missing DataViva record locator.")
        url = row["url"].get("url")
        if not isinstance(url, str) or not re.fullmatch(re.escape(ARCHIVE) + r"/detail/[a-f0-9]{24}", url):
            raise ValueError("Unexpected DataViva link.")
        if exact_call_number and row.get(field) != query:
            raise ValueError("DataViva returned a different call number.")
        item = {"url": url, **{key: row.get(key, "") for key in FIELDS}}
        if item["acceso"] == "Público" and re.fullmatch(r"[1-9][0-9]*", str(item["cantidad_imagenes"])):
            item["gallery_url"] = url.replace("/explore/agn/detail/", "/gallery/")
        matches.append(item)
    search = ARCHIVE + "?" + urlencode({"searchMode": "active", "q": query})
    return {"matches": matches, "truncated": len(rows) > 20, "archive_search": search}
