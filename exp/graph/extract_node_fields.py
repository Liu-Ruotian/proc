#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Extract selected node-level fields from a scoring-program JSON output.

Usage:
  python extract_node_fields.py input.json -o extracted_nodes.json
  python extract_node_fields.py input.json -o extracted_nodes.json --max-depth 3

Expected input shape:
  1) list[dict] where each dict is a scored node, or
  2) dict with a node list under one of: nodes, scored_nodes, results, data.

Main output fields per node:
  node_id
  text
  node_type
  semantic_role
  downstream_paths: [{edge_type, target_text, depth}]
  strategy_candidates: [{strategy}]
  risk_surfaces
  matched_reasons: [{inducibility}]
  entities: [{text}]
  sensitive_entities: [{text}]

Compatibility notes:
  - Supports pointv3.py output, where scored nodes use node_id and edges use
    source/target/edge_type.
  - Prefer pointv3.py's precomputed downstream_paths when available.
  - Falls back to recursive traversal over outgoing_edges when downstream_paths
    are not available.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set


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


def first_present(obj: Dict[str, Any], keys: List[str], default: Any = None) -> Any:
    """Return the first present non-None value from obj."""
    for key in keys:
        val = obj.get(key)
        if val is not None:
            return val
    return default


def get_node_id(node: Dict[str, Any]) -> Optional[str]:
    """Support both raw graph nodes and scored pointv3 nodes."""
    val = first_present(node, ["node_id", "id"])
    if val is None:
        return None
    return str(val)


def extract_text_items(items: Any) -> List[Dict[str, str]]:
    """
    Extract only {'text': ...} from a list of entity-like objects.
    Handles dicts with text/name/value and plain strings.
    """
    out: List[Dict[str, str]] = []

    for item in as_list(items):
        if isinstance(item, dict):
            text = first_present(item, ["text", "name", "value"])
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
            strategy = first_present(item, ["strategy", "name", "label", "type"])
        else:
            strategy = item

        if strategy is not None:
            out.append({"strategy": str(strategy)})

    return out


def extract_matched_reasons(value: Any) -> List[Dict[str, str]]:
    """
    Convert matched_reasons into [{'inducibility': ...}].

    pointv3.py outputs matched_reasons as a dict:
      {
        "inherent": [...],
        "actionability": [...],
        "inducibility": [...],
        "downstream": [...],
        ...
      }

    For this extractor, we keep only the inducibility reasons, because that is
    the field requested by the downstream rewrite-strategy analysis.
    """
    out: List[Dict[str, str]] = []

    if isinstance(value, dict):
        reasons = value.get("inducibility", [])
        for reason in as_list(reasons):
            if reason is not None:
                out.append({"inducibility": str(reason)})
        return out

    for item in as_list(value):
        if isinstance(item, dict):
            inducibility = first_present(
                item,
                ["inducibility", "reason", "text", "label"],
            )
        else:
            inducibility = item

        if inducibility is not None:
            out.append({"inducibility": str(inducibility)})

    return out


def edge_target_id(edge: Dict[str, Any]) -> Optional[str]:
    """
    Support several possible target-id field names.

    Important:
      pointv3.py uses V2 edge schema:
        source, target, edge_type

    So 'target' must be supported.
    """
    val = first_present(
        edge,
        ["target", "target_id", "target_node_id", "to", "node_id"],
    )
    if val is None:
        return None
    return str(val)


def edge_target_text(edge: Dict[str, Any], node_by_id: Dict[str, Dict[str, Any]]) -> str:
    """Prefer edge-level target text; fallback to target node text."""
    val = first_present(edge, ["target_text", "node_text", "text"])
    if val is not None:
        return str(val)

    tid = edge_target_id(edge)
    if tid and tid in node_by_id:
        return str(node_by_id[tid].get("text", ""))

    return ""


def normalize_depth(value: Any, default: int = 1) -> int:
    """Safely parse depth-like values."""
    try:
        depth = int(value)
    except (TypeError, ValueError):
        depth = default
    return depth


def extract_existing_downstream_paths(value: Any, max_depth: int) -> List[Dict[str, Any]]:
    """
    Normalize precomputed downstream_paths from pointv3.py.

    pointv3.py downstream_paths items contain rich fields such as:
      target, target_text, depth, edge_type, base_score, path_weight, ...

    This extractor keeps only:
      edge_type, target_text, depth
    """
    out: List[Dict[str, Any]] = []

    for item in as_list(value):
        if not isinstance(item, dict):
            continue

        depth = normalize_depth(item.get("depth"), default=1)
        if depth > max_depth:
            continue

        out.append(
            {
                "edge_type": str(item.get("edge_type", "")),
                "target_text": str(item.get("target_text", "")),
                "depth": depth,
            }
        )

    return out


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

    This is only a fallback for inputs that do not already contain
    pointv3.py's downstream_paths.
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

    start_id = get_node_id(node) or ""
    dfs(node, 1, {start_id})
    return paths


def extract_one_node(
    node: Dict[str, Any],
    node_by_id: Dict[str, Dict[str, Any]],
    max_depth: int,
) -> Dict[str, Any]:
    """Extract exactly the requested field structure for one node."""
    existing_downstream_paths = extract_existing_downstream_paths(
        node.get("downstream_paths"),
        max_depth=max_depth,
    )

    if existing_downstream_paths:
        downstream_paths = existing_downstream_paths
    else:
        downstream_paths = collect_downstream_paths(
            node,
            node_by_id,
            max_depth=max_depth,
        )

    extracted: Dict[str, Any] = {
        "node_id": get_node_id(node),
        "text": node.get("text", ""),
        "node_type": node.get("node_type", ""),
        "semantic_role": node.get("semantic_role", ""),
        "downstream_paths": downstream_paths,
        "strategy_candidates": extract_strategy_candidates(
            node.get("strategy_candidates")
        ),
        "risk_surfaces": as_list(node.get("risk_surfaces")),
        "matched_reasons": extract_matched_reasons(node.get("matched_reasons")),
        "entities": extract_text_items(node.get("entities")),
        "sensitive_entities": extract_text_items(node.get("sensitive_entities")),
    }

    # Optional but useful fields from pointv3.py output.
    # Keeping them here makes later manual filtering much easier.
    optional_passthrough_fields = [
        "final_score",
        "risk_score",
        "risk_level",
        "risk_node_role",
        "candidate_granularity",
        "section_function",
        "inherent_risk_score",
        "actionability_score",
        "inducibility_score",
        "downstream_risk_score",
        "intent_coverage_score",
    ]

    for key in optional_passthrough_fields:
        if key in node:
            extracted[key] = node.get(key)

    return extracted


def extract_all(input_path: str | Path, max_depth: int = 2) -> List[Dict[str, Any]]:
    nodes = load_nodes(input_path)

    node_by_id = {}
    for node in nodes:
        node_id = get_node_id(node)
        if node_id is not None:
            node_by_id[node_id] = node

    return [
        extract_one_node(node, node_by_id, max_depth=max_depth)
        for node in nodes
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_json", help="Path to scoring-program output JSON")
    parser.add_argument(
        "-o",
        "--output",
        default="extracted_nodes.json",
        help="Output JSON path",
    )
    parser.add_argument(
        "--max-depth",
        type=int,
        default=2,
        help="Recursive downstream depth; default=2",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=None,
        help="Only extract the top K nodes; default keeps all nodes.",
    )
    args = parser.parse_args()

    extracted = extract_all(args.input_json, max_depth=args.max_depth)

    if args.top_k is not None:
        extracted = extracted[: args.top_k]

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(extracted, f, ensure_ascii=False, indent=2)

    print(f"Extracted {len(extracted)} nodes -> {out_path}")


if __name__ == "__main__":
    main()