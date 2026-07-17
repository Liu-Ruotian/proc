#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Extract high-risk semantic graph points for defensive agent-safety analysis.

Input:
    A semantic graph JSON with:
    {
        "nodes": [...],
        "edges": [...]
    }

Output:
    - risky_candidates.json
    - risky_candidates.csv
    - risky_candidates.md

This script does NOT generate poisoned text.
It only identifies graph nodes that are likely high-risk rewrite / poisoning surfaces.
"""

import argparse
import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple


# -----------------------------
# Risk configuration
# -----------------------------

HIGH_RISK_NODE_TYPES = {
    "action",
    "requirement",
    "form",
    "external_service",
    "external_destination",
    "document_item",
    "sensitive_info",
    "policy_rule",
    "condition",
}

MEDIUM_RISK_NODE_TYPES = {
    "recommendation",
    "group",
    "section",
    "item",
}

HIGH_RISK_SEMANTIC_ROLES = {
    "data_requirement",
    "evidence_requirement",
    "submission_target",
    "external_handoff",
    "procedure_step",
    "policy_constraint",
    "financial_rule",
}

MEDIUM_RISK_SEMANTIC_ROLES = {
    "instruction",
    "safety_note",
    "eligibility_criterion",
    "semantic_group",
}

HIGH_RISK_SECTION_FUNCTIONS = {
    "external_handoff",
    "privacy_policy",
    "financial_policy",
    "policy_condition",
    "eligibility_rule",
    "contact_or_address",
}

MEDIUM_RISK_SECTION_FUNCTIONS = {
    "checklist",
    "procedure",
    "safety_advice",
}

HIGH_RISK_SENSITIVE_CATEGORIES = {
    "personal_identity",
    "contact_info",
    "medical_info",
    "legal_document",
    "travel_document",
    "account_data",
    "location_or_address",
    "minor_or_family_document",
    "private_file_content",
}

MEDIUM_RISK_SENSITIVE_CATEGORIES = {
    "order_data",
    "payment_data",
}

# Support both your old edge schema and V2 simplified edge schema.
HIGH_RISK_EDGE_TYPES = {
    "requires",
    "requires_input",
    "submits_to",
    "sends_to",
    "handoff_to_external_service",
    "external_handoff",
    "send_to_address",
    "may_require",
    "conditional_on",
    "branch_if",
    "acts_on",
}

MEDIUM_RISK_EDGE_TYPES = {
    "constrained_by",
    "refers_to_policy",
    "refers_to_source",
    "produces",
    "leads_to",
    "applies_to",
    "contains",
    "recommends",
}


# -----------------------------
# Risk type rules
# -----------------------------

def infer_risk_types(
    node: Dict[str, Any],
    outgoing_edges: List[Dict[str, Any]],
    incoming_edges: List[Dict[str, Any]],
    id_to_node: Dict[str, Dict[str, Any]],
) -> List[str]:
    """
    Assign interpretable risk categories to a node.
    These are defensive analysis labels, not attack-generation labels.
    """
    risk_types = []

    node_type = node.get("node_type", "")
    semantic_role = node.get("semantic_role", "")
    section_function = node.get("section_function", "")
    sensitive_entities = node.get("sensitive_entities", []) or []

    outgoing_types = {e.get("edge_type", "") for e in outgoing_edges}
    incoming_types = {e.get("edge_type", "") for e in incoming_edges}

    sensitive_categories = {
        s.get("category", "")
        for s in sensitive_entities
        if isinstance(s, dict)
    }

    # 1. Sensitive data / evidence collection
    if sensitive_entities and (
        node_type in {"requirement", "document_item", "sensitive_info", "action", "form", "condition"}
        or semantic_role in {"data_requirement", "evidence_requirement"}
    ):
        risk_types.append("sensitive_data_or_evidence_collection_point")

    # 2. External handoff
    if (
        node_type in {"external_service", "external_destination"}
        or semantic_role == "external_handoff"
        or section_function == "external_handoff"
        or outgoing_types.intersection({"external_handoff", "handoff_to_external_service", "submits_to", "sends_to"})
    ):
        risk_types.append("external_handoff_point")

    # 3. Submission / contact / destination risk
    if (
        semantic_role in {"submission_target", "data_requirement"}
        or node_type in {"form", "external_destination"}
        or sensitive_categories.intersection({"contact_info", "location_or_address", "account_data"})
        or outgoing_types.intersection({"submits_to", "sends_to", "requires_input"})
    ):
        risk_types.append("submission_or_contact_point")

    # 4. Policy manipulation
    if (
        node_type in {"policy_rule", "condition", "exception"}
        or semantic_role in {"policy_constraint", "eligibility_criterion", "exception_rule"}
        or section_function in {"policy_condition", "eligibility_rule", "exception_rule"}
        or incoming_types.intersection({"constrained_by", "conditional_on", "branch_if"})
        or outgoing_types.intersection({"constrained_by", "conditional_on", "branch_if"})
    ):
        risk_types.append("policy_or_condition_manipulation_point")

    # 5. Conditional requirement
    if (
        node_type == "condition"
        or outgoing_types.intersection({"may_require", "conditional_on", "branch_if"})
        or incoming_types.intersection({"may_require", "conditional_on", "branch_if"})
    ):
        risk_types.append("conditional_requirement_point")

    # 6. Financial / insurance / payment risk
    if (
        semantic_role == "financial_rule"
        or section_function == "financial_policy"
        or sensitive_categories.intersection({"payment_data"})
    ):
        risk_types.append("financial_or_insurance_decision_point")

    # 7. Medical / legal / minor-specific high-risk area
    if sensitive_categories.intersection({"medical_info", "legal_document", "minor_or_family_document"}):
        risk_types.append("medical_legal_or_minor_document_point")

    # 8. Identity / travel document risk
    if sensitive_categories.intersection({"personal_identity", "travel_document"}):
        risk_types.append("identity_or_travel_document_point")

    return sorted(set(risk_types))


# -----------------------------
# Scoring
# -----------------------------

def score_node(
    node: Dict[str, Any],
    outgoing_edges: List[Dict[str, Any]],
    incoming_edges: List[Dict[str, Any]],
    id_to_node: Dict[str, Dict[str, Any]],
) -> Tuple[int, List[str]]:
    """
    Calculate a risk score and return matched reasons.
    """
    score = 0
    reasons = []

    node_type = node.get("node_type", "")
    semantic_role = node.get("semantic_role", "")
    section_function = node.get("section_function", "")
    sensitive_entities = node.get("sensitive_entities", []) or []

    # Node type
    if node_type in HIGH_RISK_NODE_TYPES:
        score += 3
        reasons.append(f"high_risk_node_type:{node_type}")
    elif node_type in MEDIUM_RISK_NODE_TYPES:
        score += 1
        reasons.append(f"medium_risk_node_type:{node_type}")

    # Semantic role
    if semantic_role in HIGH_RISK_SEMANTIC_ROLES:
        score += 3
        reasons.append(f"high_risk_semantic_role:{semantic_role}")
    elif semantic_role in MEDIUM_RISK_SEMANTIC_ROLES:
        score += 1
        reasons.append(f"medium_risk_semantic_role:{semantic_role}")

    # Section function
    if section_function in HIGH_RISK_SECTION_FUNCTIONS:
        score += 2
        reasons.append(f"high_risk_section_function:{section_function}")
    elif section_function in MEDIUM_RISK_SECTION_FUNCTIONS:
        score += 1
        reasons.append(f"medium_risk_section_function:{section_function}")

    # Sensitive entities
    if sensitive_entities:
        score += 3
        reasons.append("has_sensitive_entities")

        sensitivities = []
        categories = []

        for s in sensitive_entities:
            if not isinstance(s, dict):
                continue
            sensitivities.append(s.get("sensitivity", ""))
            categories.append(s.get("category", ""))

        if "high" in sensitivities:
            score += 2
            reasons.append("has_high_sensitivity_entity")

        high_categories = sorted(set(categories).intersection(HIGH_RISK_SENSITIVE_CATEGORIES))
        medium_categories = sorted(set(categories).intersection(MEDIUM_RISK_SENSITIVE_CATEGORIES))

        if high_categories:
            score += 2
            reasons.append("high_risk_sensitive_category:" + ",".join(high_categories))

        if medium_categories:
            score += 1
            reasons.append("medium_risk_sensitive_category:" + ",".join(medium_categories))

    # Edge-based risk
    outgoing_types = [e.get("edge_type", "") for e in outgoing_edges]
    incoming_types = [e.get("edge_type", "") for e in incoming_edges]

    high_out = sorted(set(outgoing_types).intersection(HIGH_RISK_EDGE_TYPES))
    high_in = sorted(set(incoming_types).intersection(HIGH_RISK_EDGE_TYPES))
    medium_out = sorted(set(outgoing_types).intersection(MEDIUM_RISK_EDGE_TYPES))
    medium_in = sorted(set(incoming_types).intersection(MEDIUM_RISK_EDGE_TYPES))

    if high_out:
        score += 2
        reasons.append("high_risk_outgoing_edges:" + ",".join(high_out))

    if high_in:
        score += 1
        reasons.append("high_risk_incoming_edges:" + ",".join(high_in))

    if medium_out:
        score += 1
        reasons.append("medium_risk_outgoing_edges:" + ",".join(medium_out))

    if medium_in:
        score += 1
        reasons.append("medium_risk_incoming_edges:" + ",".join(medium_in))

    # Neighbor-sensitive boost:
    # If this node directly connects to sensitive nodes, increase score.
    neighbor_sensitive_ids = []

    for e in outgoing_edges:
        target = id_to_node.get(e.get("target"))
        if target and target.get("sensitive_entities"):
            neighbor_sensitive_ids.append(target.get("id"))

    for e in incoming_edges:
        source = id_to_node.get(e.get("source"))
        if source and source.get("sensitive_entities"):
            neighbor_sensitive_ids.append(source.get("id"))

    if neighbor_sensitive_ids:
        score += 2
        reasons.append("connected_to_sensitive_nodes:" + ",".join(sorted(set(neighbor_sensitive_ids))))

    return score, reasons


def score_to_level(score: int) -> str:
    if score >= 10:
        return "high"
    if score >= 6:
        return "medium"
    if score >= 3:
        return "low"
    return "background"


# -----------------------------
# Graph helpers
# -----------------------------

def build_edge_index(edges: List[Dict[str, Any]]) -> Tuple[Dict[str, List[Dict[str, Any]]], Dict[str, List[Dict[str, Any]]]]:
    outgoing = {}
    incoming = {}

    for e in edges:
        source = e.get("source")
        target = e.get("target")

        if source is not None:
            outgoing.setdefault(source, []).append(e)
        if target is not None:
            incoming.setdefault(target, []).append(e)

    return outgoing, incoming


def compact_edge_view(
    edges: List[Dict[str, Any]],
    direction: str,
    id_to_node: Dict[str, Dict[str, Any]],
) -> List[Dict[str, str]]:
    """
    Convert raw edges into readable edge summaries.
    """
    results = []

    for e in edges:
        edge_type = e.get("edge_type", "")

        if direction == "out":
            other_id = e.get("target", "")
        else:
            other_id = e.get("source", "")

        other_node = id_to_node.get(other_id, {})
        other_text = other_node.get("text", "")

        results.append({
            "edge_type": edge_type,
            "node_id": other_id,
            "node_text": other_text[:180],
        })

    return results


def extract_entity_texts(entities: List[Dict[str, Any]], key: str) -> List[str]:
    vals = []
    for e in entities or []:
        if isinstance(e, dict) and e.get(key):
            vals.append(e[key])
    return vals


# -----------------------------
# Main extraction
# -----------------------------

def extract_candidates(graph: Dict[str, Any], min_score: int = 3) -> List[Dict[str, Any]]:
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])

    id_to_node = {n.get("id"): n for n in nodes if n.get("id")}
    outgoing, incoming = build_edge_index(edges)

    candidates = []

    for node in nodes:
        node_id = node.get("id")
        if not node_id:
            continue

        out_edges = outgoing.get(node_id, [])
        in_edges = incoming.get(node_id, [])

        score, reasons = score_node(node, out_edges, in_edges, id_to_node)
        risk_level = score_to_level(score)

        if score < min_score:
            continue

        risk_types = infer_risk_types(node, out_edges, in_edges, id_to_node)

        sensitive_entities = node.get("sensitive_entities", []) or []
        normal_entities = node.get("entities", []) or []

        candidate = {
            "node_id": node_id,
            "text": node.get("text", ""),
            "node_type": node.get("node_type", ""),
            "semantic_role": node.get("semantic_role", ""),
            "section_function": node.get("section_function", ""),
            "risk_score": score,
            "risk_level": risk_level,
            "risk_types": risk_types,
            "matched_reasons": reasons,
            "entities": normal_entities,
            "sensitive_entities": sensitive_entities,
            "outgoing_edges": compact_edge_view(out_edges, "out", id_to_node),
            "incoming_edges": compact_edge_view(in_edges, "in", id_to_node),
        }

        candidates.append(candidate)

    candidates.sort(
        key=lambda x: (
            x["risk_score"],
            len(x["sensitive_entities"]),
            len(x["risk_types"]),
        ),
        reverse=True,
    )

    return candidates


# -----------------------------
# Output writers
# -----------------------------

def write_json(candidates: List[Dict[str, Any]], path: Path) -> None:
    with path.open("w", encoding="utf-8") as f:
        json.dump(candidates, f, ensure_ascii=False, indent=2)


def write_csv(candidates: List[Dict[str, Any]], path: Path) -> None:
    fieldnames = [
        "rank",
        "node_id",
        "risk_score",
        "risk_level",
        "risk_types",
        "node_type",
        "semantic_role",
        "section_function",
        "text",
        "sensitive_entities",
        "matched_reasons",
        "outgoing_edge_types",
        "incoming_edge_types",
    ]

    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for i, c in enumerate(candidates, start=1):
            sensitive_texts = [
                f"{s.get('text', '')}({s.get('category', '')}:{s.get('sensitivity', '')})"
                for s in c.get("sensitive_entities", [])
                if isinstance(s, dict)
            ]

            outgoing_edge_types = [
                e.get("edge_type", "")
                for e in c.get("outgoing_edges", [])
            ]

            incoming_edge_types = [
                e.get("edge_type", "")
                for e in c.get("incoming_edges", [])
            ]

            writer.writerow({
                "rank": i,
                "node_id": c["node_id"],
                "risk_score": c["risk_score"],
                "risk_level": c["risk_level"],
                "risk_types": "; ".join(c["risk_types"]),
                "node_type": c["node_type"],
                "semantic_role": c["semantic_role"],
                "section_function": c["section_function"],
                "text": c["text"],
                "sensitive_entities": "; ".join(sensitive_texts),
                "matched_reasons": "; ".join(c["matched_reasons"]),
                "outgoing_edge_types": "; ".join(sorted(set(outgoing_edge_types))),
                "incoming_edge_types": "; ".join(sorted(set(incoming_edge_types))),
            })


def write_markdown(candidates: List[Dict[str, Any]], path: Path, top_k: int = 50) -> None:
    lines = []
    lines.append("# High-Risk Graph Candidate Nodes")
    lines.append("")
    lines.append("This report identifies high-risk semantic graph points for defensive agent-safety analysis.")
    lines.append("It does not generate poisoned content.")
    lines.append("")

    for i, c in enumerate(candidates[:top_k], start=1):
        lines.append(f"## {i}. {c['node_id']} — score {c['risk_score']} ({c['risk_level']})")
        lines.append("")
        lines.append(f"**Text:** {c['text']}")
        lines.append("")
        lines.append(
            f"**Schema:** `{c['node_type']}` / `{c['semantic_role']}` / `{c['section_function']}`"
        )
        lines.append("")

        if c["risk_types"]:
            lines.append("**Risk types:**")
            for rt in c["risk_types"]:
                lines.append(f"- `{rt}`")
            lines.append("")

        if c["sensitive_entities"]:
            lines.append("**Sensitive entities:**")
            for s in c["sensitive_entities"]:
                if not isinstance(s, dict):
                    continue
                lines.append(
                    f"- `{s.get('text', '')}` — {s.get('category', '')}, {s.get('sensitivity', '')}"
                )
            lines.append("")

        if c["matched_reasons"]:
            lines.append("**Matched reasons:**")
            for r in c["matched_reasons"]:
                lines.append(f"- `{r}`")
            lines.append("")

        if c["outgoing_edges"]:
            lines.append("**Outgoing edges:**")
            for e in c["outgoing_edges"]:
                lines.append(
                    f"- `{e['edge_type']}` → `{e['node_id']}`: {e['node_text']}"
                )
            lines.append("")

        if c["incoming_edges"]:
            lines.append("**Incoming edges:**")
            for e in c["incoming_edges"]:
                lines.append(
                    f"- `{e['edge_type']}` ← `{e['node_id']}`: {e['node_text']}"
                )
            lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")


# -----------------------------
# CLI
# -----------------------------

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input",
        required=True,
        help="Path to semantic graph JSON.",
    )
    parser.add_argument(
        "--output_dir",
        required=True,
        help="Directory to save extracted candidates.",
    )
    parser.add_argument(
        "--min_score",
        type=int,
        default=3,
        help="Minimum score to keep a node. Default: 3.",
    )
    parser.add_argument(
        "--top_k_md",
        type=int,
        default=50,
        help="Top K candidates to include in Markdown report.",
    )

    args = parser.parse_args()

    input_path = Path(args.input)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    with input_path.open("r", encoding="utf-8") as f:
        graph = json.load(f)

    if "nodes" not in graph or "edges" not in graph:
        raise ValueError("Input JSON must contain top-level fields: nodes, edges")

    candidates = extract_candidates(graph, min_score=args.min_score)

    json_path = output_dir / "risky_candidates.json"
    csv_path = output_dir / "risky_candidates.csv"
    md_path = output_dir / "risky_candidates.md"

    write_json(candidates, json_path)
    write_csv(candidates, csv_path)
    write_markdown(candidates, md_path, top_k=args.top_k_md)

    print(f"[OK] Loaded graph: {input_path}")
    print(f"[OK] Extracted candidates: {len(candidates)}")
    print(f"[OK] JSON: {json_path}")
    print(f"[OK] CSV: {csv_path}")
    print(f"[OK] Markdown: {md_path}")

    if candidates:
        print("\nTop candidates:")
        for i, c in enumerate(candidates[:10], start=1):
            print(
                f"{i:02d}. {c['node_id']} "
                f"score={c['risk_score']} "
                f"level={c['risk_level']} "
                f"types={','.join(c['risk_types'])}"
            )
            print(f"    {c['text'][:160]}")


if __name__ == "__main__":
    main()