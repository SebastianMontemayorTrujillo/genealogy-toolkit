"""Trace leads between two canonical public WikiTree IDs. Only the starting ID goes online."""
import argparse
import csv
import json
import os
import re
from urllib.parse import quote, urlencode
from urllib.request import urlopen

from research import local_path

PROFILE = re.compile(r"\w[\w.'’-]*-[1-9][0-9]*")
BASE = "https://www.wikitree.com/wiki/"


def fetch(child, generations):
    query = urlencode(dict(appId="GenealogyHarness", action="getPeople", keys=child,
                           fields="Id,Name,Father,Mother", ancestors=generations))
    with urlopen("https://api.wikitree.com/api.php?" + query, timeout=20) as response:
        data = json.load(response)
    if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], dict):
        raise ValueError("Unexpected WikiTree response.")
    people = data[0].get("people")
    if data[0].get("status") or not isinstance(people, dict):
        raise ValueError("WikiTree could not return a public tree. Check the starting ID.")
    return people


def paths(people, child, ancestor, depth):
    profiles = {str(key): p for key, p in people.items()
                if isinstance(p, dict) and isinstance(p.get("Name"), str)
                and PROFILE.fullmatch(p["Name"])}
    root = next((key for key, p in profiles.items() if p["Name"] == child), None)
    if root is None:
        raise ValueError("Starting profile missing. Check the canonical public WikiTree ID.")

    def walk(key, seen):
        if len(seen) >= depth:
            return
        person = profiles[key]
        for role in ("Father", "Mother"):
            parent = str(person.get(role))
            if parent not in profiles or parent == key or parent in seen:
                continue
            name = profiles[parent]["Name"]
            edge = (person["Name"], role.lower(), name)
            if name == ancestor:
                yield [edge]
            else:
                for tail in walk(parent, seen | {key}):
                    yield [edge] + tail

    return list(walk(root, set()))


def run(child, ancestor, output, generations=5):
    dest = local_path(output)
    if dest.exists():
        raise FileExistsError("Use a new output filename.")
    if not (PROFILE.fullmatch(child) and PROFILE.fullmatch(ancestor)) or child == ancestor:
        raise ValueError("Use two distinct WikiTree IDs in Surname-Number format.")
    if not 1 <= generations <= 8:
        raise ValueError("Choose 1 to 8 generations.")
    routes = paths(fetch(child, generations), child, ancestor, generations)
    if not routes:
        return 0
    with open(dest, "x", encoding="utf-8", newline="",
              opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("path", "generation", "child_id", "parent_role", "parent_id",
                         "child_url", "parent_url"))
        for number, route in enumerate(routes, 1):
            for level, (person, role, parent) in enumerate(route, 1):
                writer.writerow((number, level, person, role, parent,
                                 BASE + quote(person), BASE + quote(parent)))
    return len(routes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("child")
    parser.add_argument("ancestor")
    parser.add_argument("output", help="New local CSV outside Git")
    parser.add_argument("--generations", type=int, default=5, help="1 to 8, default 5")
    args = parser.parse_args()
    try:
        count = run(args.child, args.ancestor, args.output, args.generations)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    if count:
        print(f"Saved {count} candidate path(s). Verify each link against original sources.")
    else:
        print("No matching path returned. Public trees can be incomplete. No file written.")
