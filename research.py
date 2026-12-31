"""Build a private search queue and cross-reference a local evidence ledger."""
import argparse
import csv
import os
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parent
FIELDS = ("subject", "related_person", "goal", "source", "url", "search_terms", "prior_leads")


def local_path(value):
    path = Path(value).expanduser().resolve()
    if ROOT in path.parents or any((p / ".git").exists() for p in path.parents):
        raise ValueError("Keep family files outside the harness and all Git working trees.")
    return path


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


def plan(links, evidence, sources):
    families = defaultdict(list)
    for row in links:
        families[row.get("child_id") or row["child_name"]].append(row)

    def search_name(person):
        return person["parent_given_names"] + "_" + person["parent_first_surname"]

    def task(subject, other, goal, source, url, terms):
        wanted = tokens(subject + " " + other)
        hits = [key for key, words in evidence.items() if wanted and wanted <= words]
        return (subject, other, goal, source, url, terms, " ".join(hits))

    for family in families.values():
        child = family[0]["child_name"]
        if len(family) > 2 or any(p["child_name"] != child for p in family):
            raise ValueError("Use a distinct child_id for each research group of one or two parents.")
        if len(family) == 2 and family[0]["parent_name"] == family[1]["parent_name"]:
            raise ValueError("Duplicate parent in one research group.")
        details = " ".join(family[0].get(k, "") for k in
                           ("child_birth_year", "child_birth_state", "child_birth_country")).strip()
        colombia = family[0].get("child_birth_country", "").casefold() == "colombia"
        catalog = "parish_co" if colombia else "catalog"
        roles = {p.get("parent_role", "").casefold(): p for p in family}
        if roles.keys() == {"father", "mother"} and all(
                tokens(p.get("child_birth_country", "")) == {"mexico"} and
                tokens(p.get("child_birth_state", "")) == {"nuevo", "leon"} for p in family):
            params = {role: search_name(roles[role]) for role in ("father", "mother")}
            parents = " | ".join(roles[role]["parent_name"] for role in params)
            terms = " ".join(f'"{name.replace("_", " ")}"' for name in params.values())
            base = sources["parish_nl"] + "?"
            yield task(child, parents, "Find siblings by both parents", "parish_nl",
                       base + urlencode(params), terms)
            given = family[0].get("child_given_names", "")
            if given and given == family[1].get("child_given_names"):
                yield task(child, parents, "Search without child surname", "parish_nl",
                           base + urlencode(dict(params, name=given)), f'"{given}" {terms}')
        for p in family:
            name = p["parent_name"]
            yield task(child, name, "Check original entry for parent", catalog,
                       sources[catalog], f'"{child}" "{name}" {details}'.strip())
            single = {"name": search_name(p)}
            yield task(name, "", "Compare namesakes", "general",
                       "https://www.ancestry.com/search?" + urlencode(single), f'"{name}"')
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
        for r in read_csv(local_path(ledger), ("id", "person", "url")):
            if r["id"] in evidence:
                raise ValueError("Duplicate evidence ID.")
            evidence[r["id"]] = tokens(r["person"] + " " + r.get("relative", ""))
    jobs = list(dict.fromkeys(plan(links, evidence, sources)))
    dest = local_path(output)
    with open(dest, "x", newline="", encoding="utf-8",
              opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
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
