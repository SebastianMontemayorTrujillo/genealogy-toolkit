"""Search the public Monterrey historical catalog once and print UTF-8 CSV links."""
import argparse
import csv
import json
import re
import sys
from html import unescape
from urllib.parse import urlencode

from public_http import read_public

BASE = "https://www.monterrey.gob.mx/ArchivoHistorico/"
FIELDS = ("Coleccion", "Volumen", "Expediente", "Folio")


def record_url(collection, volume, expediente, folio):
    values = (collection, volume, expediente, folio)
    if not collection.isdecimal() or any(
            not v.strip() or len(v) > 150 or v.lstrip().startswith(("=", "+", "-", "@"))
            or not v.isprintable() for v in values):
        raise ValueError("Unexpected archive locator.")
    return BASE + "Busqueda/GetExpediente?" + urlencode(dict(zip(FIELDS, values)))


def read_record(collection: str, volume: str, expediente: str, folio: str) -> dict[str, str]:
    """Request one public Monterrey catalog description using the four search result fields."""
    url = record_url(collection, volume, expediente, folio)
    record = json.loads(read_public(url))
    if (not isinstance(record, dict) or not isinstance(record.get("Descripcion"), str)
            or not record["Descripcion"].strip()):
        raise ValueError("Missing archive description.")
    for field, value in zip(FIELDS[1:], (volume, expediente, folio)):
        if str(record.get(field, "")).strip() != value.strip():
            raise ValueError("The returned record does not match this locator.")
    fields = {"description": "Descripcion", "collection_name": "Coleccion", "place": "Lugar",
              "day": "Dia", "month": "Mes", "year": "Anio", "leaves": "Fojas"}
    return {"url": url, **{k: str(record.get(v) or "").strip() for k, v in fields.items()}}


def search(keyword):
    keyword = keyword.strip()
    if not 1 <= len(keyword) <= 100:
        raise ValueError("Use a public historical phrase of 1–100 characters.")
    page = read_public(BASE, urlencode({"Pclave": keyword}).encode()).decode("utf-8")
    status = re.search(r'id="Msj"[^>]*value="(\d+)"', page)
    table = re.search(r'<tbody id="bodytable">(.*?)</tbody>', page, re.S)
    if not status or not table:
        raise ValueError("Unrecognized archive response.")
    rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", table[1], re.S)
    if status[1] == "3" and not rows:
        return []
    if status[1] != "1" or not rows:
        raise ValueError("Search failed or result format changed.")
    results = []
    for row in rows:
        # The leading cell selects a record. Only read the four visible locator cells.
        values = [unescape(v).strip() for v in re.findall(r"<td>([^<]*)</td>", row)]
        if len(values) != len(FIELDS):
            raise ValueError("Unexpected archive locator.")
        results.append(values + [record_url(*values)])
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("keyword", help="Public phrase sent to the city archive, accents matter")
    args = parser.parse_args()
    try:
        results = search(args.keyword)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    sys.stdout.reconfigure(encoding="utf-8", newline="")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(FIELDS + ("json_url",))
    writer.writerows(results)
