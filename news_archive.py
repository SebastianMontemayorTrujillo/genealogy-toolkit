"""Read a single daily calendar in the Google News Archive."""
import json
import re
from datetime import date

from public_http import read_public

BASE = "https://news.google.com/newspapers"


def find_newspaper_issues(nid: str, day: str) -> dict[str, object]:
    """Send the 12-character archive title ID (nid) and YYYY-MM-DD. Return dates and links, no text."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{12}", nid):
        raise ValueError("Copy the 12-character nid from the newspaper catalog.")
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
        raise ValueError("Use YYYY-MM-DD.")
    requested = date.fromisoformat(day)
    base = f"{BASE}?nid={nid}&dat="
    url = f"{base}{day.replace('-', '')}&b_mode=0"
    page = read_public(url, limit=1_000_000).decode("latin1")
    try:
        calendar, _ = json.JSONDecoder().raw_decode(page.partition("_OC_RunBrowse(")[2].lstrip())
        name, rows = calendar["name"], calendar["summary_data"]
        if (calendar["b_mode"] != 0 or not isinstance(name, str) or not name.strip()
                or not isinstance(rows, list) or not 1 <= len(rows) <= 100):
            raise ValueError
        status, gap, issues = "unknown", None, []
        for row in rows:
            start, end = date.fromisoformat(row["start_date"]), date.fromisoformat(row["end_date"])
            count = row["num_res"]
            if start > end or type(count) is not int or count < 0:
                raise ValueError
            if start <= requested <= end:
                if status != "unknown":
                    raise ValueError
                status = "listed" if count else "gap"
                if not count:
                    gap = {"from": start.isoformat(), "to": end.isoformat()}
            if count:
                link = f"{base}{start:%Y%m%d}&printsec=frontpage&hl=en"
                if start != end or row["editions"][0]["href_url"] != link:
                    raise ValueError
                issues.append({"date": start.isoformat(), "count": count, "url": link})
    except (IndexError, KeyError, TypeError, ValueError, RecursionError):
        raise ValueError("Unexpected newspaper calendar. Check the title and date in the archive.") from None
    return {"name": name, "date": day, "status": status, "gap": gap, "issues": issues, "calendar": url}
