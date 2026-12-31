"""Expose read-only tools with actionable errors and no traceback for bad input."""
from functools import wraps

from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations


def read_only_tools(server, *, online):
    annotations = ToolAnnotations(read_only_hint=True, open_world_hint=online)

    def register(function, name=None):
        @wraps(function)
        def checked(*args, **kwargs):
            try:
                return function(*args, **kwargs)
            except ValueError as error:
                raise ToolError(str(error)) from None
            except OSError:
                raise ToolError("Provider unavailable. Retry this lookup later.") from None

        server.add_tool(checked, name=name, annotations=annotations)
        return function

    return register
