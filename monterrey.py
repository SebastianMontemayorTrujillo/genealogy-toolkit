"""Search the public Monterrey historical catalog once and print UTF-8 CSV links."""
import argparse
import csv
import re
import sys
from html import unescape
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE = "https://www.monterrey.gob.mx/ArchivoHistorico/"
FIELDS = ("Coleccion", "Volumen", "Expediente", "Folio")


def search(keyword):
    keyword = keyword.strip()
    if not 1 <= len(keyword) <= 100:
        raise ValueError("Use a public historical phrase of 1–100 characters.")
    request = Request(BASE, urlencode({"Pclave": keyword}).encode(),
                      {"User-Agent": "GenealogyHarness/1.0 (public historical catalog lookup)"})
    with urlopen(request, timeout=20) as response:
        page = response.read(8_000_001)
    if len(page) > 8_000_000:
        raise ValueError("Too many results. Narrow the phrase.")
    page = page.decode("utf-8")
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
        if len(values) != 4 or not values[0].isdigit() or any(
                v.startswith(("=", "+", "-", "@")) or not v.isprintable() for v in values):
            raise ValueError("Unexpected archive locator.")
        query = urlencode(dict(zip(FIELDS, values)))
        results.append(values + [BASE + "Busqueda/GetExpediente?" + query])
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
