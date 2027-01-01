"""Search the Universidad del Rosario's public historical student files."""
import re
from html import unescape
from urllib.parse import urlencode

from public_http import read_public

CATALOG = "https://appsweb.urosario.edu.co/ABCD/opac_archiur/php/buscar_integrada.php"


def search_rosario(query: str) -> dict[str, object]:
    """Search historic names in Bogotá. Read up to 25 archive abstracts. Narrow if truncated."""
    query = " ".join(query.split())
    if not 2 <= len(query) <= 100 or any(ord(c) > 255 or not (c.isalpha() or c in " -") for c in query):
        raise ValueError("Use a historical name of 2–100 Latin-1 letters, spaces and hyphens.")
    # The catalog silently loses matches if given UTF-8 query bytes.
    url = CATALOG + "?" + urlencode(dict(base="col", Sub_Expresion=query, alcance="and",
                                        Opcion="libre", prefijo="TW_", indice_base=0, resaltar="S"),
                                   encoding="latin1")
    page = read_public(url).decode("latin1")
    # A numbered entry can span separate student and family tables.
    portions = re.split(r"\b\d+/(\d+)<br>", page)
    if len(portions) == 1 and "No se encontraron registros en el catálogo" in clean(page):
        return {"url": url, "total": 0, "matches": [], "truncated": False}
    records = []
    for entry in portions[2::2]:
        pairs = re.findall(r"<td class=td1>(.*?)</td>\s*<td class=td2>(.*?)</td>", entry, re.S)
        # Repeated labels (e.g. birthplace) refer to the preceding person.
        fields = [{"label": clean(k).rstrip(":"), "value": clean(v)} for k, v in pairs]
        if not fields or fields[0]["label"] != "No. de registro" or not fields[0]["value"].isdecimal():
            raise ValueError("Unexpected Rosario archive entry.")
        records.append({"id": fields[0]["value"], "fields": fields[1:]})
    if not records or len(records) != min(25, int(portions[1])):
        raise ValueError("Unrecognized Rosario response. Check the catalog directly.")
    total = int(portions[1])
    return {"url": url, "total": total, "matches": records, "truncated": total > len(records)}


def clean(fragment):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", fragment)).split())
