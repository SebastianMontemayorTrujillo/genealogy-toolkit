"""Read-only public lookups. This server has no case directory or private ledger."""
from mcp.server import MCPServer

import banrep
import dataviva
import guadalajara
import monterrey
import news_archive
import popayan
import rosario
import uanl
import wikitree
from mcp_tools import read_only_tools

server = MCPServer("Genealogy Toolkit · Public archives", log_level="WARNING")
tool = read_only_tools(server, online=True)


@tool
def search_monterrey(keyword: str, offset: int = 0) -> dict[str, object]:
    """Send one public historical phrase to Monterrey. Return up to 20 locators from offset."""
    if offset < 0:
        raise ValueError("Use a nonnegative offset.")
    rows = monterrey.search(keyword)
    fields = ("collection", "volume", "expediente", "folio", "url")
    return {"total": len(rows), "matches": [dict(zip(fields, r)) for r in rows[offset:offset + 20]]}


tool(monterrey.read_record, name="read_monterrey_record")
tool(guadalajara.search_guadalajara)
tool(rosario.search_rosario)
tool(dataviva.search_dataviva)
tool(popayan.search_popayan)
tool(banrep.search_banrep)
tool(news_archive.find_newspaper_issues)


@tool
def wikitree_paths(child: str, ancestor: str, generations: int = 5) -> dict[str, object]:
    """Send only the public starting WikiTree ID and depth (1–8). Check the target locally."""
    routes = wikitree.find_paths(child, ancestor, generations)
    fields = ("child_id", "parent_role", "parent_id")
    return {"paths": [[dict(zip(fields, edge)) for edge in route] for route in routes]}


@tool
def find_uanl_issues(period: str, page: int = 1) -> dict[str, object]:
    """Look up UANL issue metadata by YYYY-MM or YYYY-MM-DD. Start at page 1. No full text."""
    return {"page": page, "issues": uanl.issues(period, page)}


if __name__ == "__main__":
    server.run(transport="stdio")
