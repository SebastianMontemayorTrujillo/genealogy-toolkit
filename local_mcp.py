"""Search local genealogy CSV files over MCP stdio."""
import argparse
import stat
from datetime import date
from functools import lru_cache
from types import SimpleNamespace

from mcp.server import MCPServer

from mcp_tools import read_only_tools

from common import PAIR, REQUIRED, compare, trace_ancestry as trace_paths
from pedigree import render_kinship
from research import (ROOT, birth_window, evidence_index, evidence_keys, film_images, film_references,
                      full_text_link, local_path, read_csv, record_link, tokens)

RECORD_FIELDS = ("id", "person", "relative", "relation", "source", "access", "authority",
                 "collection", "locator", "url", "alternate_urls", "evidence_ids", "observation")
LINK_FIELDS = ("child_id", "child_name", "parent_id", "parent_name", "parent_role", "source",
               "verification_status", "candidate_status", "evidence_ids")
JOURNAL_FIELDS = ("date", "topic", "person_id", "evidence_ids", "finding", "next_step")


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


def journal_entries(path, by_id):
    rows = list(read_csv(local_path(path), JOURNAL_FIELDS))
    last = date.min
    for row in rows:
        day = date.fromisoformat(row["date"])
        if day.isoformat() != row["date"] or day < last:
            raise ValueError("Keep journal dates in ascending YYYY-MM-DD order.")
        if any(key.casefold() not in by_id for key in row["evidence_ids"].split()):
            raise ValueError("Unknown journal evidence ID.")
        last = day
    entries = searchable(reversed(rows), JOURNAL_FIELDS)
    latest = {}
    for row, words in entries:
        latest.setdefault((row["person_id"], row["topic"].casefold()), (row, words))
    return entries, list(latest.values())


def load_case(relationships, ledger, other, pairs, journal, references=None):
    links = list(read_csv(relationships, ("child_name", "parent_name")))
    second = list(read_csv(other, REQUIRED)) if other else links
    reviewed = list(read_csv(pairs, PAIR)) if pairs else None
    records = searchable(read_csv(ledger, ("id", "person", "url")), RECORD_FIELDS)
    individual = evidence_index(row for row, _ in records)
    groups, covered = [], {}
    if references:
        groups = searchable(read_csv(references, ("id", "person", "url", "evidence_ids")), RECORD_FIELDS)
        covered = evidence_index(row for row, _ in groups)
        if not covered.keys() <= individual.keys():
            raise ValueError("Unknown reference evidence ID.")
        if len(individual) != len(records):
            raise ValueError("Use an ungrouped ledger with --references.")
    for row, words in records + groups:
        for film, _ in film_references(row):
            words.update(("dgs", film, film.lstrip("0")))
    if groups:
        # Keep spelling variants and film numbers searchable even in a condensed citation.
        terms = {row["id"].casefold(): words for row, words in records}
        for row, words in groups:
            for key in evidence_keys(row):
                words.update(terms[key])
        records = groups + [(row, words) for row, words in records if row["id"].casefold() not in covered]
    by_id = individual | covered
    return SimpleNamespace(links=links, second=second, reviewed=reviewed, individual=individual,
                           families=searchable(links, LINK_FIELDS), records=records, by_id=by_id,
                           notes=journal_entries(journal, by_id) if journal else None)


def file_versions(paths):
    versions = []
    for path in paths:
        if path is None:
            continue
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or local_path(path) != path:
            raise ValueError("Keep the configured paths pointed at regular local files.")
        versions.append((info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns))
    return tuple(versions)


def serve(relationships, ledger, other=None, pairs=None, journal=None, references=None):
    if bool(other) != bool(pairs):
        raise ValueError("Use --other and --pairs together.")
    paths = tuple(local_path(p) if p is not None else None
                  for p in (relationships, ledger, other, pairs, journal, references))

    @lru_cache(maxsize=1)
    def load(versions):
        case = load_case(*paths)
        if file_versions(paths) != versions:
            raise ValueError("Files changed while loading. Retry after saving the case.")
        return case

    def current():
        try:
            return load(file_versions(paths))
        except OSError:
            raise ValueError("Cannot read the configured case files. Check the paths and retry.") from None

    current()
    sources = searchable(read_csv(ROOT / "sources.csv", ("key", "resource", "url")),
                         ("key", "resource", "record_type", "coverage", "access", "url", "notes"))

    server = MCPServer("Genealogy Toolkit · Local records", log_level="WARNING")
    tool = read_only_tools(server, online=False)

    tool(birth_window)
    tool(record_link)
    tool(full_text_link)

    if journal:
        @tool
        def resume_research(query: str = "", history: bool = False, offset: int = 0) -> dict[str, object]:
            """Read the latest finding per person and topic. Set history for earlier notes, newest first."""
            all_notes, latest = current().notes
            return search(all_notes if history else latest, query, offset, allow_empty=True)

    @tool
    def find_evidence(query: str, offset: int = 0) -> dict[str, object]:
        """Look up an exact evidence ID or match all keywords, including DGS numbers with or without leading zeros."""
        case = current()
        record = case.by_id.get(query.strip().casefold())
        if record is not None and offset >= 0:
            return {"matches": [record] if offset == 0 else [], "truncated": False}
        return search(case.records, query, offset)

    @tool
    def locate_film(evidence_id: str) -> dict[str, object]:
        """Build image and film-scoped search links offline. Verify coverage and numbering in the catalog."""
        case = current()
        record = case.by_id.get(evidence_id.strip().casefold())
        if record is None:
            raise ValueError("Unknown evidence ID.")
        pages = [case.individual[key] for key in evidence_keys(record)]
        result = {"id": record["id"], "candidates": film_images(record, *pages)}
        films = dict.fromkeys(film for film, _ in film_references(record, *pages))
        if films:
            result["searches"] = [
                {"film": film,
                 "catalog": f"https://www.familysearch.org/en/search/catalog/results?q.filmNumber={int(film)}",
                 "records": f"https://www.familysearch.org/en/search/record/results?q.filmNumber={int(film)}",
                 "full_text": f"https://www.familysearch.org/en/search/full-text/results?q.groupName={int(film)}&openEdit"}
                for film in films]
        return result

    @tool
    def get_evidence(ids: list[str], individual: bool = False) -> dict[str, object]:
        """Resolve up to 20 IDs. Set individual to read the ledger entries before grouping by document."""
        if not 1 <= len(ids) <= 20 or any(not key.strip() for key in ids):
            raise ValueError("Supply 1 to 20 nonblank IDs.")
        found, missing = {}, []
        case = current()
        by_id = case.individual if individual else case.by_id
        for key in ids:
            record = by_id.get(key.strip().casefold())
            if record:
                found[record["id"]] = record
            else:
                missing.append(key)
        return {"matches": list(found.values()), "missing_evidence_ids": missing}

    @tool
    def find_relationships(query: str, offset: int = 0) -> dict[str, object]:
        """Match names, evidence IDs or status in up to 20 child-parent links."""
        return search(current().families, query, offset)

    @tool
    def find_sources(query: str, offset: int = 0) -> dict[str, object]:
        """Find collections by place or record type in the offline source catalog."""
        return search(sources, query, offset)

    @tool
    def trace_ancestry(person_id: str, ancestor_id: str, statuses: list[str] | None = None) -> dict[str, object]:
        """Trace all routes in the first tree. Optionally keep only exact verification statuses."""
        case = current()
        count, steps = trace_paths(case.links, person_id, ancestor_id, statuses=statuses)
        ids = dict.fromkeys(key for step in steps for key in step["evidence_ids"].split())
        return {"path_count": count, "links": steps,
                "uncited_links": sum(not step["evidence_ids"] for step in steps),
                "missing_evidence_ids": [key for key in ids if key.casefold() not in case.by_id]}

    @tool
    def common_ancestors(left_id: str, right_id: str, include_svg: bool = False,
                         statuses: list[str] | None = None, stop_at: list[str] | None = None) -> dict[str, object]:
        """Find lowest shared ancestors by ID. Include evidence and uncertainty on both paths.

        With a second tree configured, right_id is from that tree. A match is a lead.
        Optionally keep only exact verification statuses in both trees before finding matches.
        Within one tree, stop_at keeps the specified IDs but skips their parents on both sides.
        A missing match only describes the supplied trees and reviewed identities.
        Set include_svg for a private comparison drawing when there are matches.
        """
        case = current()
        matches = compare(case.links, left_id, case.second, right_id, case.reviewed, statuses=statuses,
                          stop_at=stop_at)
        result = {"matches": matches, "separate_trees": case.reviewed is not None}
        if include_svg and matches:
            result["svg"] = render_kinship(matches)
        return result

    server.run(transport="stdio")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("relationships")
    parser.add_argument("ledger")
    parser.add_argument("--other", help="Second local relationships CSV")
    parser.add_argument("--pairs", help="Reviewed left_id,right_id links between trees")
    parser.add_argument("--journal", help="Local research journal CSV in chronological order")
    parser.add_argument("--references", help="Reviewed document groups for an ungrouped private ledger")
    args = parser.parse_args()
    if bool(args.other) != bool(args.pairs):
        parser.error("Use --other and --pairs together.")
    serve(args.relationships, args.ledger, args.other, args.pairs, args.journal, args.references)
