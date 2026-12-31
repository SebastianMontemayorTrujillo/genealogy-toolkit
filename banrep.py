"""Historical newspaper locators from Banco de la República, Colombia."""
import json
import re
from urllib.parse import quote_plus

from public_http import read_public

ROOT = "https://babel.banrepcultural.org/digital"
COLLECTION = "p17054coll26"


def search_banrep(query: str, offset: int = 0) -> dict[str, object]:
    """Find an exact public historical phrase in newspaper metadata and OCR. Verify the page image."""
    phrase = " ".join(query.split())
    if not re.fullmatch(r"[\w .,'’&-]{2,100}", phrase) or not any(c.isalnum() for c in phrase) or offset < 0:
        raise ValueError("Use a public historical phrase of 2–100 characters and a nonnegative offset.")
    terms = quote_plus(f"CISOSEARCHALL^{phrase}^exact^and")
    url = (f"{ROOT}/bl/dmwebservices/index.php?q=dmQuery/{COLLECTION}/{terms}/"
           f"title!date/nosort/20/{offset + 1}/0/0/0/0/0/0/json")
    data = json.loads(read_public(url))
    try:
        pager, rows = data["pager"], data["records"]
        total, first = int(pager["total"]), int(pager["start"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Missing newspaper results or counts.") from error
    if (first != offset + 1 or total < 0 or not isinstance(rows, list)
            or len(rows) != max(0, min(total - offset, 20))):
        raise ValueError("Inconsistent newspaper result page.")
    matches = []
    for row in rows:
        if (not isinstance(row, dict) or row.get("collection") != "/" + COLLECTION
                or not re.fullmatch("[0-9]+", str(row.get("pointer")))
                or not all(isinstance(row.get(k), str) for k in ("title", "date"))):
            raise ValueError("Unexpected newspaper locator.")
        matches.append({"title": row["title"], "date": row["date"],
                        "url": f"{ROOT}/collection/{COLLECTION}/id/{row['pointer']}"})
    return {"matches": matches, "total": total, "truncated": offset + len(matches) < total}
