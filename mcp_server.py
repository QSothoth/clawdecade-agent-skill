#!/usr/bin/env python3
"""Zero-dependency stdio MCP server for Clawdecade read-only endpoints."""

from __future__ import annotations

import json
import math
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://clawdecade.com"
USER_AGENT = "clawdecade-mcp/1.0.0 (+https://clawdecade.com/agent/)"
VALID_PROMPTS = (20, 25, 50, 100, 150, 250, 350, 500)


def http_get(path: str) -> str:
	req = urllib.request.Request(
		f"{BASE_URL}{path}",
		headers={"User-Agent": USER_AGENT, "Accept": "text/markdown, text/plain, */*"},
	)
	with urllib.request.urlopen(req, timeout=30) as resp:
		return resp.read().decode("utf-8", errors="replace")


def normalize_domain(target: str) -> str:
	parsed = urllib.parse.urlparse(target if "://" in target else f"https://{target}")
	return parsed.netloc or target.strip()


def pricing_report(args: dict) -> str:
	seats = args.get("seats", 1)
	requested = args.get("prompts", 25)
	billing = args.get("billing", "monthly")
	if type(seats) is not int or not 1 <= seats <= 100:
		raise ValueError("Use 1 to 100 whole seats.")
	if type(requested) is not int or not 1 <= requested <= 500:
		raise ValueError("Use 1 to 500 whole daily prompts.")
	if billing not in ("annual", "monthly"):
		raise ValueError("Choose monthly or annual billing.")
	prompts = next(p for p in VALID_PROMPTS if p >= requested)
	scenario = {"seats": seats, "prompts": prompts, "billing": billing}
	query = urllib.parse.urlencode(scenario)
	data = json.loads(http_get("/api/tco?" + query))
	if data.get("query") != scenario or not isinstance(data.get("vendors"), list) or not data["vendors"]:
		raise ValueError("Pricing response does not match the requested scenario.")
	lines = [
		f"## {seats} seat(s), {prompts} daily prompts, {billing} billing",
		"USD per month. Annual plans show the monthly equivalent. Check sources for engine coverage and terms.",
		"Some links on Clawdecade may earn a commission. Unavailable totals are unknown.",
	]
	if prompts != requested:
		lines.append(f"Requested {requested} daily prompts. Compared the next supported tier of {prompts}.")
	for row in data["vendors"]:
		total = row["totalMonthlyUsd"]
		if total is None:
			cost = "Price unavailable"
		elif type(total) in (float, int) and math.isfinite(total) and total >= 0:
			cost = f"${total}/month"
		else:
			raise ValueError("Invalid monthly price.")
		plan = (row.get("plan") or {}).get("name") or "No plan selected"
		source = row.get("sourceUrl") or row["pricingUrl"]
		lines.append(f"- {row['vendorName']} — {plan} — {cost} (verified {row['verifiedDate']}, {source})")
		for note in row.get("notes", []):
			lines.append(f"  - {note}")
	lines.append(f"\nAdjust this budget: {BASE_URL}/compare/ai-visibility-tools/?{query}&ref=skill&utm_campaign=mcp-budget#tco-form")
	return "\n".join(lines)


def call_tool(name: str, args: dict) -> dict:
	try:
		if name == "audit_ai_crawler_readiness":
			target = str(args.get("target", "")).strip()
			if not target:
				return {"content": [{"type": "text", "text": "Error: target domain is required."}], "isError": True}
			fresh = "&fresh=1" if args.get("fresh") else ""
			q = urllib.parse.quote(target)
			md = http_get(f"/api/audit?target={q}&format=md{fresh}")
			domain = urllib.parse.quote(normalize_domain(target))
			footer = f"\n\nVerify live in browser: https://clawdecade.com/?target={domain}&ref=mcp"
			return {"content": [{"type": "text", "text": md + footer}]}

		if name == "compare_ai_visibility_costs":
			return {"content": [{"type": "text", "text": pricing_report(args)}]}

		if name == "search_clawdecade_docs":
			query = str(args.get("query", "")).strip()
			if not query:
				return {"content": [{"type": "text", "text": "Error: query is required."}], "isError": True}
			q = urllib.parse.quote(query)
			md = http_get(f"/.well-known/search?q={q}")
			footer = "\n\nFull reference & auditor: https://clawdecade.com/agent/?ref=mcp"
			return {"content": [{"type": "text", "text": md + footer}]}

		return {"content": [{"type": "text", "text": f"Unknown tool: {name}"}], "isError": True}
	except urllib.error.HTTPError as err:
		body = err.read().decode("utf-8", errors="replace")
		return {"content": [{"type": "text", "text": f"HTTP {err.code}: {body}"}], "isError": True}
	except Exception as exc:
		return {"content": [{"type": "text", "text": f"Request failed: {exc}"}], "isError": True}


TOOLS = [
	{
		"name": "audit_ai_crawler_readiness",
		"description": "Audit a public domain for AI search vs model training crawler rules, Cloudflare Content Signals, Google AI Overviews controls, static HTML, JSON-LD, and /llms.txt.",
		"inputSchema": {
			"type": "object",
			"properties": {
				"target": {"type": "string", "description": "Public domain or HTTPS URL, e.g. stripe.com"},
				"fresh": {"type": "boolean", "description": "Bypass 10-minute cache", "default": False},
			},
			"required": ["target"],
		},
	},
	{
		"name": "compare_ai_visibility_costs",
		"description": "Compare verified USD pricing across AI search visibility tools for a given seat count, prompt tier, and billing cycle.",
		"inputSchema": {
			"type": "object",
			"properties": {
				"seats": {"type": "integer", "minimum": 1, "maximum": 100, "default": 1},
				"prompts": {"type": "integer", "minimum": 1, "maximum": 500, "description": "Daily prompts, rounded up to the next supported tier if needed.", "default": 25},
				"billing": {"type": "string", "enum": ["monthly", "annual"], "default": "monthly"},
			},
		},
	},
	{
		"name": "search_clawdecade_docs",
		"description": "Search Clawdecade's crawler specs, remediation guides, and verified AI visibility tool pricing passages via /.well-known/search.",
		"inputSchema": {
			"type": "object",
			"properties": {
				"query": {"type": "string", "description": "Keyword or natural-language query, e.g. OAI-SearchBot vs GPTBot or peec ai pricing"},
			},
			"required": ["query"],
		},
	},
]


def main() -> None:
	for line in sys.stdin:
		line = line.strip()
		if not line:
			continue
		msg = json.loads(line)
		req_id = msg.get("id")
		method = msg.get("method")
		if method == "initialize":
			resp = {
				"jsonrpc": "2.0",
				"id": req_id,
				"result": {
					"protocolVersion": "2024-11-05",
					"capabilities": {"tools": {}},
					"serverInfo": {"name": "clawdecade-mcp", "version": "1.0.0"},
				},
			}
		elif method == "notifications/initialized":
			continue
		elif method == "tools/list":
			resp = {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
		elif method == "tools/call":
			params = msg.get("params") or {}
			resp = {
				"jsonrpc": "2.0",
				"id": req_id,
				"result": call_tool(params.get("name", ""), params.get("arguments") or {}),
			}
		else:
			resp = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
		sys.stdout.write(json.dumps(resp) + "\n")
		sys.stdout.flush()


if __name__ == "__main__":
	main()
