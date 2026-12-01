"""Minimal stdio JSON-RPC 2.0 MCP server for Canon Engine."""

from __future__ import annotations

import json
import sys
from typing import Any, Dict

from services.canon_api import canon_store
from shared.canon_contract import validate_n_plus_2_package

TOOLS = [
    {
        "name": "get_canonical_bible",
        "description": "Export the Unified Canonical Reference Bible for a series as Markdown.",
        "inputSchema": {
            "type": "object",
            "properties": {"series_id": {"type": "string"}},
            "required": ["series_id"],
        },
    },
    {
        "name": "validate_package_completeness",
        "description": "Verify the Stage 2 N+2 package invariant (1 Character Bible + N Dev Specs + 1 Unified Bible).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "planned_volumes": {"type": "integer"},
                "artifact_roles": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["planned_volumes", "artifact_roles"],
        },
    },
]


def handle_request(req: Dict[str, Any]) -> Dict[str, Any]:
    method = req.get("method")
    req_id = req.get("id")

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "canon-locking-engine", "version": "0.1.0"},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params", {})
        name = params.get("name")
        args = params.get("arguments", {})

        if name == "get_canonical_bible":
            conn = canon_store.connect(args["series_id"])
            try:
                md = canon_store.export_series_markdown(conn, args["series_id"]) or "Series not found."
            finally:
                conn.close()
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": md}]}}

        if name == "validate_package_completeness":
            warnings = validate_n_plus_2_package(args["planned_volumes"], args["artifact_roles"])
            text = "Valid N+2 package." if not warnings else "\n".join(warnings)
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": text}]}}

    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        resp = handle_request(json.loads(line))
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
