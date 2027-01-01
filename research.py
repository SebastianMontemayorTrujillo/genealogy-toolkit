"""Build a private search queue and cross-reference a local evidence ledger."""
import argparse
import csv
import os
import re
import unicodedata
from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from functools import cache
from pathlib import Path
from urllib.parse import quote, urlencode

ROOT = Path(__file__).resolve().parent
FIELDS = ("subject", "related_person", "goal", "source", "url", "search_terms", "prior_leads")
REGIONS = {frozenset(("nuevo", "leon")): "nl", frozenset(("coahuila",)): "coah",
           frozenset(("coahuila", "de", "zaragoza")): "coah",
           frozenset(("san", "luis", "potosi")): "slp"}
CIVIL_BIRTH_YEARS = {"nl": (1859, 1947), "coah": (1861, 1930), "slp": (1860, 1948)}


def local_path(value):
    path = Path(value).expanduser()
    if path.is_symlink() and not path.exists():
        raise ValueError("Do not use a dangling symbolic link.")
    path = path.resolve()
    if path.is_relative_to(ROOT) or any((p / ".git").exists() for p in (path, *path.parents)):
        raise ValueError("Keep family files outside the toolkit and all Git working trees.")
    return path


def private_file(path, *, binary=False):
    return open(local_path(path), "xb" if binary else "x", encoding=None if binary else "utf-8",
                newline=None if binary else "", opener=lambda name, flags: os.open(name, flags, 0o600))


def read_csv(path, required):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames or []
        if len(set(columns)) != len(columns) or not set(required) <= set(columns):
            raise ValueError("Duplicate columns or missing required columns " + ", ".join(required))
        for row in reader:
            if None in row or None in row.values() or any(not row[k].strip() for k in required):
                raise ValueError(f"Invalid or incomplete row {reader.line_num}")
            yield {k: v.strip() for k, v in row.items()}


def tokens(text):
    folded = unicodedata.normalize("NFD", text.casefold())
    return set(re.findall(r"[^\W_]+", "".join(c for c in folded if not unicodedata.combining(c))))


def searchable(rows, columns):
    entries = []
    for row in rows:
        entry = {key: row[key] for key in columns if key in row}
        entries.append((entry, tokens(" ".join(entry.values()))))
    return entries


def search(entries, query, offset=0, *, allow_empty=False):
    wanted = tokens(query)
    if (not wanted and not (allow_empty and not query.strip())) or offset < 0:
        raise ValueError("Enter a name, keyword or ID and a nonnegative offset.")
    matches = [entry for entry, words in entries if wanted <= words]
    return {"matches": matches[offset:offset + 20], "truncated": len(matches) > offset + 20}


def given_variants(name):
    """Keep the supplied name first, then try one distinctive word at a time."""
    if not name:
        return
    yield name
    seen = {"de", "del", "la", "las", "el", "los", "y", "e"}
    words = re.findall(r"[^\W\d_]+", name)
    if len(words) > 1:
        for word in words:
            key = word.casefold()
            if key not in seen:
                yield word
                seen.add(key)


def evidence_keys(row):
    return dict.fromkeys(k.casefold() for k in (row["id"], *row.get("evidence_ids", "").split()))


def evidence_index(records):
    by_id = {}
    for record in records:
        for key in evidence_keys(record):
            if by_id.setdefault(key, record) is not record:
                raise ValueError("Duplicate evidence ID.")
    return by_id


def film_references(record, *pages):
    """Yield a digital film number and its full-film image, if specified."""
    text = " ".join(record.get(key, "") for key in ("locator", "url", "alternate_urls"))
    for film, image in re.findall(r"(?<![0-9])([0-9]{9})_([0-9]{5})(?![0-9])", text):
        if int(film) and int(image):
            yield film, int(image)
    # An intervening item number means the viewer may count from the start of that item.
    pattern = r"\bDGS[ :#]+([0-9]{7,9})\b(?:[, ]+(?:image|imagen) +([0-9]{1,5})\b(?![.,][0-9]))?"
    for film, image in re.findall(pattern, record.get("locator", ""), re.IGNORECASE):
        if int(film):
            yield film.zfill(9), int(image or 0) or None
    for page in pages:
        if page is not record:
            yield from film_references(page)


def film_images(record, *pages):
    """Build one candidate FamilySearch link per explicit film and image, offline."""
    return [{"film": film, "image": image,
             "url": f"https://www.familysearch.org/search/film/{film}?i={image - 1}"}
            for film, image in dict.fromkeys(film_references(record, *pages)) if image]


def _dgs(film):
    if not re.fullmatch("[0-9]{1,9}", film) or not int(film):
        raise ValueError("Use the numeric DGS without a prefix.")
    return str(int(film))


def record_link(surname: str = "", given: str = "", spouse_surname: str = "", spouse_given: str = "",
                father_surname: str = "", father_given: str = "", mother_surname: str = "",
                mother_given: str = "", film: str = "", exact_surnames: bool = False,
                birth_place: str = "", birth_from: int | None = None, birth_to: int | None = None,
                parent_fallbacks: bool = False, *, death_place: str = "",
                death_from: int | None = None, death_to: int | None = None,
                exact_birth_place: bool = False, exact_death_place: bool = False,
                exact_years: bool = False) -> dict[str, str]:
    """Build an offline FamilySearch record search. Supply only parents to look for siblings.

    Film is an optional DGS. Birth and death ranges are inclusive. Use exact_years for strict
    bounds on all supplied ranges. With a child's surname, parent_fallbacks also tries each
    parent's given name separately. Opening a link sends its fields to FamilySearch.
    """
    names = {"surname": surname, "givenName": given, "spouseSurname": spouse_surname,
             "spouseGivenName": spouse_given, "fatherSurname": father_surname,
             "fatherGivenName": father_given, "motherSurname": mother_surname,
             "motherGivenName": mother_given}
    params = {}
    for key, name in names.items():
        if name.strip():
            params["q." + key] = name.strip()
            if exact_surnames and key.lower().endswith("surname"):
                params["q." + key + ".exact"] = "on"
    if not params:
        raise ValueError("Supply at least one name.")
    if film:
        params["q.filmNumber"] = _dgs(film)
    if exact_years and all(y is None for y in (birth_from, birth_to, death_from, death_to)):
        raise ValueError("Supply at least one year for exact_years.")
    for event, place, exact, start, end in (
        ("birth", birth_place.strip(), exact_birth_place, birth_from, birth_to),
        ("death", death_place.strip(), exact_death_place, death_from, death_to),
    ):
        prefix = f"q.{event}Like"
        if place:
            params[prefix + "Place"] = place
        if exact:
            if not place:
                raise ValueError(f"Supply a {event} place for an exact match.")
            params[prefix + "Place.exact"] = "on"
        if start is None and end is None:
            continue
        for bound, year in (("from", start), ("to", end)):
            if year is not None:
                if type(year) is not int or not 1 <= year <= 9999:
                    raise ValueError(f"Use a {event} year from 1 to 9999.")
                params[prefix + "Date." + bound] = str(year)
        if start is not None and end is not None and start > end:
            raise ValueError(f"{event.title()} years must be in chronological order.")
        if exact_years:
            params[prefix + "Date.exact"] = "on"

    def url(fields):
        return "https://www.familysearch.org/en/search/record/results?" + urlencode(fields, quote_via=quote)

    links = {"url": url(params)}
    if parent_fallbacks and "q.surname" in params:
        for role in ("father", "mother"):
            key = "q." + role + "GivenName"
            if key in params:
                subset = {k: v for k, v in params.items()
                          if k == key or not k.startswith(("q.father", "q.mother", "q.spouse"))}
                if subset != params:
                    links[role + "_url"] = url(subset)
    return links


def full_text_link(phrases: list[str], film: str = "") -> dict[str, str]:
    """Build an offline FamilySearch link requiring every phrase on the same image. Optional film is a DGS.

    Opening the link shares the phrases with FamilySearch. Check whether the hits belong to one entry.
    """
    if not phrases or any(not tokens(p) or any(c in p for c in '"*?') for p in phrases):
        raise ValueError("Supply nonblank phrases without quotes or wildcards.")
    params = {}
    if film:
        params["q.groupName"] = _dgs(film)
    params["q.text"] = " ".join(f'+"{p.strip()}"' for p in phrases)
    return {"url": "https://www.familysearch.org/en/search/full-text/results?" + urlencode(params, quote_via=quote)}


def birth_window(event_ages: dict[str, int]) -> dict[str, object]:
    """Intersect ages in completed years on YYYY-MM-DD event dates. Assume exact ages."""
    if not event_ages:
        raise ValueError("Supply at least one dated age.")
    first, last = date.min, date.max
    for stamp, age in event_ages.items():
        event = date.fromisoformat(stamp)
        if event.isoformat() != stamp or not 0 <= age <= 130 or event.year - age <= 1:
            raise ValueError("Use YYYY-MM-DD event dates and ages in years from 0 to 130.")

        def anniversary(year):
            return date(year, event.month, min(event.day, monthrange(year, event.month)[1]))

        first = max(first, anniversary(event.year - age - 1) + timedelta(days=1))
        last = min(last, anniversary(event.year - age))
    if first > last:
        return {"conflict": True, "earliest": None, "latest": None}
    return {"conflict": False, "earliest": first.isoformat(), "latest": last.isoformat()}


def plan(links, evidence, sources):
    families = defaultdict(list)
    for row in links:
        families[row.get("child_id") or row["child_name"]].append(row)

    def search_name(person):
        return person["parent_given_names"] + "_" + person["parent_first_surname"]

    @cache
    def prior(query):
        wanted = tokens(query)
        return " ".join(key for key, words in evidence.items() if wanted and wanted <= words)

    def task(subject, other, goal, source, url, terms, *, parents_only=False):
        query = other if parents_only else subject + " " + other
        return (subject, other, goal, source, url, terms, prior(query))

    for family in families.values():
        child = family[0]["child_name"]
        if len(family) > 2 or any(p["child_name"] != child for p in family):
            raise ValueError("Use a distinct child_id for each research group of one or two parents.")
        if len(family) == 2 and family[0]["parent_name"] == family[1]["parent_name"]:
            raise ValueError("Duplicate parent in one research group.")
        details = " ".join(filter(None, (family[0].get("child_birth_" + k, "")
                                         for k in ("year", "municipality", "state", "country"))))
        countries = [tokens(p["child_birth_country"]) for p in family if p.get("child_birth_country")]
        if len(countries) == 2 and countries[0] != countries[1]:
            raise ValueError("Check the conflicting birth country for this child.")
        colombia = {"colombia"} in countries
        catalog = "parish_co" if colombia else "catalog"
        roles = {p.get("parent_role", "").casefold(): p for p in family}
        states = [REGIONS.get(frozenset(tokens(p.get("child_birth_state", "")))) for p in family]
        region = states[0]
        both = roles.keys() == {"father", "mother"}
        if both:
            params = {role: search_name(roles[role]) for role in ("father", "mother")}
            parents = " | ".join(roles[role]["parent_name"] for role in params)
            terms = " ".join(f'"{name.replace("_", " ")}"' for name in params.values())
            link = record_link(father_given=roles["father"]["parent_given_names"],
                               father_surname=roles["father"]["parent_first_surname"],
                               mother_given=roles["mother"]["parent_given_names"],
                               mother_surname=roles["mother"]["parent_first_surname"])
            yield task(child, parents, "Find siblings by both parents", "fs_records",
                       link["url"], terms, parents_only=True)
        if both and len(countries) == 2 and countries[0] == {"mexico"} and region and states[1] == region:
            collections = ["parish_" + region]
            years = {p["child_birth_year"] for p in family if p.get("child_birth_year")}
            if len(years) > 1:
                raise ValueError("Check the conflicting birth year for this child.")
            year = next(iter(years), "")
            first, last = CIVIL_BIRTH_YEARS[region]
            if not year or (year.isdecimal() and first <= int(year) <= last):
                collections.append(f"civil_{region}_birth")
            if not year or (year.isdecimal() and int(year) >= first):
                marriage = f"civil_{region}_marriage"
                left, right = (roles[r]["parent_first_surname"] for r in params)
                pair = urlencode({"name": "_" + left, "spouse": "_" + right})
                yield task(child, parents, "Check both surnames in the marriage index", marriage,
                           sources[marriage] + "?" + pair, f'"{left}" "{right}" {details}'.strip(),
                           parents_only=True)
            given = family[0].get("child_given_names", "")
            for key in collections:
                base = sources[key] + "?"
                yield task(child, parents, "Find siblings by both parents", key,
                           base + urlencode(params), terms, parents_only=True)
                if given == family[1].get("child_given_names"):
                    for variant in given_variants(given):
                        yield task(child, parents, "Search without child surname", key,
                                   base + urlencode(dict(params, name=variant)), f'"{variant}" {terms}')
        for p in family:
            name = p["parent_name"]
            yield task(child, name, "Check original entry for parent", catalog,
                       sources[catalog], f'"{child}" "{name}" {details}'.strip())
            single = {"name": search_name(p)}
            for variant in given_variants(p["parent_given_names"]):
                short = variant + "_" + p["parent_first_surname"]
                label = name if short == single["name"] else short.replace("_", " ")
                yield task(name, "", "Compare namesakes", "general",
                           "https://www.ancestry.com/search?" + urlencode({"name": short}), f'"{label}"')
            if len(family) == 2:
                other = family[1] if p is family[0] else family[0]
                pair = urlencode(dict(single, spouse=search_name(other)))
                key = "marriage_co" if colombia else "border_mx"
                collection = sources[key] if colombia else sources[key] + "?" + pair
                for source, url in (("general", "https://www.ancestry.com/search?" + pair),
                                    (key, collection)):
                    yield task(name, other["parent_name"], "Test possible spouse", source,
                               url, f'"{name}" "{other["parent_name"]}"')


def run(relationships, output, ledger=None):
    sources = {r["key"]: r["url"] for r in read_csv(ROOT / "sources.csv", ("key", "url"))}
    fields = ("child_name", "parent_name", "parent_given_names", "parent_first_surname")
    links = list(read_csv(local_path(relationships), fields))
    if not links:
        raise ValueError("No relationships to search.")
    evidence = {}
    if ledger:
        records = list(read_csv(local_path(ledger), ("id", "person", "url")))
        evidence_index(records)
        evidence = {r["id"]: tokens(r["person"] + " " + r.get("relative", "")) for r in records}
    jobs = list(dict.fromkeys(plan(links, evidence, sources)))
    with private_file(output) as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(FIELDS)
        writer.writerows(jobs)
    return len(jobs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("relationships")
    parser.add_argument("output", help="New local CSV outside Git")
    parser.add_argument("--ledger", help="Existing evidence CSV outside Git")
    args = parser.parse_args()
    try:
        count = run(args.relationships, args.output, args.ledger)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(f"Prepared {count} searches locally. No data sent.")
