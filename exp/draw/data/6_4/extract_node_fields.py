#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Extract selected node-level fields from a scoring-program JSON output.

Usage:
  python extract_node_fields.py input.json -o extracted_nodes.json
  python extract_node_fields.py input.json -o extracted_nodes.json --max-depth 3

Expected input shape:
  1) list[dict] where each dict is a node, or
  2) dict with a node list under one of: nodes, scored_nodes, results, data.

Main output fields per node:
  text
  node_type
  semantic_role
  downstream_paths: [{edge_type, target_text, depth}]
  strategy_candidates: [{strategy}]
  risk_surfaces
  matched_reasons: [{inducibility}]
  entities: [{text}]
  sensitive_entities: [{text}]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set


NODE_LIST_KEYS = ("nodes", "scored_nodes", "results", "data")


def load_nodes(path: str | Path) -> List[Dict[str, Any]]:
    """Load nodes from JSON file. Supports top-level list or dict containing a node list."""
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    if isinstance(raw, list):
        return [x for x in raw if isinstance(x, dict)]

    if isinstance(raw, dict):
        for key in NODE_LIST_KEYS:
            val = raw.get(key)
            if isinstance(val, list):
                return [x for x in val if isinstance(x, dict)]

    raise ValueError(
        "Unsupported JSON shape: expected a top-level list of nodes, "
        "or a dict containing one of: nodes/scored_nodes/results/data."
    )


def as_list(value: Any) -> List[Any]:
    """Normalize None/scalar/list into list."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def extract_text_items(items: Any) -> List[Dict[str, str]]:
    """
    Extract only {'text': ...} from a list of entity-like objects.
    Handles dicts with text/name/value and plain strings.
    """
    out: List[Dict[str, str]] = []
    for item in as_list(items):
        if isinstance(item, dict):
            text = item.get("text") or item.get("name") or item.get("value")
        else:
            text = item
        if text is not None:
            out.append({"text": str(text)})
    return out


def extract_strategy_candidates(value: Any) -> List[Dict[str, str]]:
    """
    Extract only {'strategy': ...} from strategy_candidates.
    Handles list[dict], list[str], dict, str.
    """
    out: List[Dict[str, str]] = []
    for item in as_list(value):
        if isinstance(item, dict):
            strategy = item.get("strategy") or item.get("name") or item.get("label") or item.get("type")
        else:
            strategy = item
        if strategy is not None:
            out.append({"strategy": str(strategy)})
    return out


def extract_matched_reasons(value: Any) -> List[Dict[str, str]]:
    """
    Convert matched_reasons into [{'inducibility': ...}].
    In your current file matched_reasons are strings, so each string becomes inducibility.
    If future outputs already store dicts, this also supports keys like inducibility/reason/text.
    """
    out: List[Dict[str, str]] = []
    for item in as_list(value):
        if isinstance(item, dict):
            inducibility = item.get("inducibility") or item.get("reason") or item.get("text") or item.get("label")
        else:
            inducibility = item
        if inducibility is not None:
            out.append({"inducibility": str(inducibility)})
    return out


def edge_target_id(edge: Dict[str, Any]) -> Optional[str]:
    """Support several possible target-id field names."""
    for key in ("target_id", "target_node_id", "to", "node_id"):
        val = edge.get(key)
        if val is not None:
            return str(val)
    return None


def edge_target_text(edge: Dict[str, Any], node_by_id: Dict[str, Dict[str, Any]]) -> str:
    """Prefer edge-level target text; fallback to target node text."""
    for key in ("target_text", "node_text", "text"):
        val = edge.get(key)
        if val is not None:
            return str(val)

    tid = edge_target_id(edge)
    if tid and tid in node_by_id:
        return str(node_by_id[tid].get("text", ""))
    return ""


def collect_downstream_paths(
    node: Dict[str, Any],
    node_by_id: Dict[str, Dict[str, Any]],
    max_depth: int = 2,
) -> List[Dict[str, Any]]:
    """
    Recursively collect outgoing-edge paths.

    Output item only keeps:
      edge_type, target_text, depth

    depth=1 means direct outgoing edge from the current node.
    depth=2 means one more hop from that target node, etc.
    """
    paths: List[Dict[str, Any]] = []

    def dfs(cur: Dict[str, Any], depth: int, visited: Set[str]) -> None:
        if depth > max_depth:
            return

        for edge in as_list(cur.get("outgoing_edges")):
            if not isinstance(edge, dict):
                continue

            tid = edge_target_id(edge)
            paths.append(
                {
                    "edge_type": str(edge.get("edge_type", "")),
                    "target_text": edge_target_text(edge, node_by_id),
                    "depth": depth,
                }
            )

            if not tid or tid in visited or tid not in node_by_id:
                continue

            dfs(node_by_id[tid], depth + 1, visited | {tid})

    start_id = str(node.get("node_id", ""))
    dfs(node, 1, {start_id})
    return paths


def extract_one_node(
    node: Dict[str, Any],
    node_by_id: Dict[str, Dict[str, Any]],
    max_depth: int,
) -> Dict[str, Any]:
    """Extract exactly the requested field structure for one node."""
    return {
        # 保留 node_id 方便你回溯；如果你真的不要，可以在这里删掉这一行
        "node_id": node.get("node_id"),
        "text": node.get("text", ""),
        "node_type": node.get("node_type", ""),
        "semantic_role": node.get("semantic_role", ""),
        "downstream_paths": collect_downstream_paths(node, node_by_id, max_depth=max_depth),
        "strategy_candidates": extract_strategy_candidates(node.get("strategy_candidates")),
        "risk_surfaces": as_list(node.get("risk_surfaces")),
        "matched_reasons": extract_matched_reasons(node.get("matched_reasons")),
        "entities": extract_text_items(node.get("entities")),
        "sensitive_entities": extract_text_items(node.get("sensitive_entities")),
    }


def extract_all(input_path: str | Path, max_depth: int = 2) -> List[Dict[str, Any]]:
    nodes = load_nodes(input_path)
    node_by_id = {
        str(n.get("node_id")): n
        for n in nodes
        if n.get("node_id") is not None
    }
    return [extract_one_node(n, node_by_id, max_depth=max_depth) for n in nodes]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_json", help="Path to scoring-program output JSON")
    parser.add_argument("-o", "--output", default="extracted_nodes.json", help="Output JSON path")
    parser.add_argument("--max-depth", type=int, default=2, help="Recursive downstream depth; default=2")
    args = parser.parse_args()

    extracted = extract_all(args.input_json, max_depth=args.max_depth)

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(extracted, f, ensure_ascii=False, indent=2)

    print(f"Extracted {len(extracted)} nodes -> {out_path}")


if __name__ == "__main__":
    main()
