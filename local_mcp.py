"""Search a private snapshot of two genealogy CSV files over MCP stdio."""
import argparse

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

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


def serve(relationships, ledger):
    links = list(read_csv(local_path(relationships), ("child_name", "parent_name")))
    records = list(read_csv(local_path(ledger), ("id", "person", "url")))
    by_id = {row["id"].casefold(): row for row in records}
    if len(by_id) != len(records):
        raise ValueError("Duplicate evidence ID.")

    server = FastMCP("Local genealogy", log_level="WARNING")
    hints = ToolAnnotations(readOnlyHint=True, openWorldHint=False)

    @server.tool(annotations=hints)
    def find_evidence(query: str) -> dict[str, object]:
        """Look up an exact evidence ID or match all keywords in up to 20 records."""
        record = by_id.get(query.strip().casefold())
        return search([record] if record else records, query,
                      ("id", "person", "relative", "relation", "source", "access",
                       "locator", "url", "observation"))

    @server.tool(annotations=hints)
    def find_relationships(query: str) -> dict[str, object]:
        """Match names, evidence IDs or status in up to 20 child-parent links."""
        return search(links, query,
                      ("child_id", "child_name", "parent_id", "parent_name", "parent_role", "source",
                       "verification_status", "candidate_status", "evidence_ids"))

    server.run(transport="stdio")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("relationships")
    parser.add_argument("ledger")
    args = parser.parse_args()
    serve(args.relationships, args.ledger)
