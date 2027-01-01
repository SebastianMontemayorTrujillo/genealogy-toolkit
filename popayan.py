"""Find people inside the AGN's public inventory of the Archdiocese of Popayán."""
import hashlib
import re
from bisect import bisect_right
from functools import cache
from threading import Lock

import pypdfium2 as pdf

from public_http import read_public
from research import search, searchable, tokens

URL = ("https://www.archivogeneral.gov.co/sites/default/files/Estructura_Web/"
       "catalogos/03.Arquidiocesis%20de%20Popayan.pdf")
DIGEST = "b2360cd7741a7032eee7afefcf855aaf63f222004904c0e623ad2d6153d73c13"
COLUMNS = ("mfn", "legajo", "rollo", "fecha", "descripcion", "temas", "pagina", "candidate_signatura")
_lock = Lock()  # PDFium does not allow simultaneous calls, even for separate documents.


def records(text):
    """An entry can span pages. Link to the description and preserve the printed legajo."""
    pages = [m.start() for m in re.finditer("\f", text)]
    starts = list(re.finditer(r"ARCHIVO GENERAL DE LA NACION\s+MFN\.+:\s*(\d+)", text))
    for i, start in enumerate(starts):
        raw = text[start.end():starts[i + 1].start() if i + 1 < len(starts) else len(text)]
        page = 1 + bisect_right(pages, start.end() + max(0, raw.find("DESCRIPCION")))
        line = " ".join(raw.replace("\x02", " ").split())
        fields = re.split(r"(LEGAJO|ROLLO No|LUGAR Y FECHAS|PROCEDENCIA|DESCRIPCION|TEMAS|SOPORTE|"
                          r"IDIOMA|OBSERVACIONES)\.+:\s*", line)
        row = {key: value.partition("----")[0].strip() for key, value in zip(fields[1::2], fields[2::2])}
        bundle = row.get("LEGAJO", "")
        if int(start[1]) != i + 1 or not re.fullmatch(r"[0-9]+[A-Z]?", bundle):
            raise ValueError("Unexpected Popayán catalog numbering. Check the inventory.")
        candidate = "CO.AGN.AP.APO.." + str(int(bundle)) if bundle.isdecimal() else ""
        yield dict(mfn=start[1], legajo=bundle, rollo=row.get("ROLLO No", ""),
                   fecha=row.get("LUGAR Y FECHAS", ""), descripcion=row.get("DESCRIPCION", ""),
                   temas=row.get("TEMAS", ""), pagina=str(page), candidate_signatura=candidate)


@cache
def inventory():
    data = read_public(URL, limit=16_000_000)
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("Popayán inventory changed. Check the PDF and parser before updating the digest.")
    pages = []
    with pdf.PdfDocument(data) as doc:
        for page in doc:
            text = page.get_textpage()
            pages.append(text.get_text_bounded())
            text.close()
            page.close()
    entries = searchable(records("\f".join(pages)), COLUMNS)
    if len(entries) != 34158:
        raise ValueError("Incomplete Popayán inventory. Check the PDF text extraction.")
    return entries


def search_popayan(query: str, offset: int = 0) -> dict[str, object]:
    """Find all words locally in the public Popayán catalog. Verify candidate_signatura in DataViva."""
    if not 2 <= len(query.strip()) <= 100 or not tokens(query) or offset < 0:
        raise ValueError("Use 2–100 characters with words or numbers and a nonnegative offset.")
    with _lock:
        entries = inventory()
    result = search(entries, query, offset)
    result["matches"] = [dict(row, url=URL + "#page=" + row["pagina"]) for row in result["matches"]]
    return result
