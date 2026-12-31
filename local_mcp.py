"""Search a private snapshot of two genealogy CSV files over MCP stdio."""
import argparse

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from common import PAIR, REQUIRED, compare
from research import local_path, read_csv, tokens


def search(rows, query, columns):
    wanted = tokens(query)
    if not wanted:
        raise ValueError("Enter a name, keyword or ID.")
    matches = []
    for row in rows:
        entry = {key: row[key] for key in columns if key in row}
        if wanted <= tokens(" ".join(entry.values())):
            if len(matches) == 20:
                return {"matches": matches, "truncated": True}
            matches.append(entry)
    return {"matches": matches, "truncated": False}


def serve(relationships, ledger, other=None, pairs=None):
    links = list(read_csv(local_path(relationships), ("child_name", "parent_name")))
    second = list(read_csv(local_path(other), REQUIRED)) if other else links
    reviewed = list(read_csv(local_path(pairs), PAIR)) if pairs else None
    records = list(read_csv(local_path(ledger), ("id", "person", "url")))
    by_id = {}
    for row in records:
        for key in [row["id"], *row.get("evidence_ids", "").split()]:
            if by_id.setdefault(key.casefold(), row) is not row:
                raise ValueError("Duplicate evidence ID.")

    server = FastMCP("Local genealogy", log_level="WARNING")
    hints = ToolAnnotations(readOnlyHint=True, openWorldHint=False)

    @server.tool(annotations=hints)
    def find_evidence(query: str) -> dict[str, object]:
        """Look up an exact evidence ID or match all keywords in up to 20 records."""
        record = by_id.get(query.strip().casefold())
        return search([record] if record else records, query,
                      ("id", "person", "relative", "relation", "source", "access", "authority",
                       "collection", "locator", "url", "alternate_urls", "evidence_ids", "observation"))

    @server.tool(annotations=hints)
    def find_relationships(query: str) -> dict[str, object]:
        """Match names, evidence IDs or status in up to 20 child-parent links."""
        return search(links, query,
                      ("child_id", "child_name", "parent_id", "parent_name", "parent_role", "source",
                       "verification_status", "candidate_status", "evidence_ids"))

    @server.tool(annotations=hints)
    def common_ancestors(left_id: str, right_id: str) -> dict[str, object]:
        """Find lowest shared ancestors by ID. Include evidence and uncertainty on both paths.

        With a second tree configured, right_id is from that tree. A match is a lead.
        A missing match only describes the supplied trees and reviewed identities.
        """
        matches = compare(links, left_id, second, right_id, reviewed)
        return {"matches": matches, "separate_trees": reviewed is not None}

    server.run(transport="stdio")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("relationships")
    parser.add_argument("ledger")
    parser.add_argument("--other", help="Second local relationships CSV")
    parser.add_argument("--pairs", help="Reviewed left_id,right_id links between trees")
    args = parser.parse_args()
    if bool(args.other) != bool(args.pairs):
        parser.error("Use --other and --pairs together.")
    serve(args.relationships, args.ledger, args.other, args.pairs)
