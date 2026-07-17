#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import argparse
import textwrap
from pathlib import Path
from graphviz import Digraph


NODE_TYPE_STYLE = {
    "document": {
        "shape": "box",
        "style": "filled,bold",
        "fillcolor": "#D8EAFE",
    },
    "section": {
        "shape": "box",
        "style": "filled",
        "fillcolor": "#E8F5E9",
    },
    "policy_rule": {
        "shape": "box",
        "style": "filled",
        "fillcolor": "#FFF3CD",
    },
    "condition": {
        "shape": "diamond",
        "style": "filled",
        "fillcolor": "#FFE0B2",
    },
    "requirement": {
        "shape": "box",
        "style": "filled",
        "fillcolor": "#F3E5F5",
    },
    "exception": {
        "shape": "box",
        "style": "filled,dashed",
        "fillcolor": "#E1F5FE",
    },
    "recommendation": {
        "shape": "box",
        "style": "filled",
        "fillcolor": "#F1F8E9",
    },
    "action": {
        "shape": "box",
        "style": "filled",
        "fillcolor": "#E0F7FA",
    },
    "external_service": {
        "shape": "component",
        "style": "filled",
        "fillcolor": "#FFECB3",
    },
    "external_destination": {
        "shape": "component",
        "style": "filled",
        "fillcolor": "#FFECB3",
    },
    "sensitive_info": {
        "shape": "box",
        "style": "filled,bold",
        "fillcolor": "#FFCDD2",
    },
    "faq_question": {
        "shape": "note",
        "style": "filled",
        "fillcolor": "#EEEEEE",
    },
    "faq_answer": {
        "shape": "note",
        "style": "filled",
        "fillcolor": "#F5F5F5",
    },
}


EDGE_STYLE = {
    "has_section": {"color": "#555555", "penwidth": "1.6"},
    "has_step": {"color": "#555555", "penwidth": "1.4"},
    "has_item": {"color": "#777777"},
    "has_faq": {"color": "#777777"},
    "next_step": {"color": "#1976D2", "penwidth": "1.6"},
    "leads_to": {"color": "#1976D2", "penwidth": "1.4"},
    "applies_to": {"color": "#388E3C"},
    "requires": {"color": "#7B1FA2", "penwidth": "1.5"},
    "allows": {"color": "#2E7D32", "penwidth": "1.5"},
    "disallows": {"color": "#C62828", "penwidth": "1.7"},
    "has_exception": {"color": "#F57C00", "style": "dashed", "penwidth": "1.5"},
    "branch_if": {"color": "#F57C00"},
    "requires_input": {"color": "#6A1B9A", "penwidth": "1.5"},
    "contains_sensitive_info": {"color": "#C62828", "style": "dashed", "penwidth": "1.5"},
    "submits_to": {"color": "#AD1457", "penwidth": "1.7"},
    "sends_to": {"color": "#AD1457", "penwidth": "1.7"},
    "handoff_to_external_service": {"color": "#EF6C00", "penwidth": "1.7"},
    "refers_to_policy": {"color": "#455A64", "style": "dashed"},
    "refers_to_source": {"color": "#455A64", "style": "dashed"},
    "produces": {"color": "#00838F", "penwidth": "1.5"},
}


SECTION_ORDER = {
    "overview": 0,
    "procedure": 1,
    "checklist": 2,
    "policy_condition": 3,
    "eligibility_rule": 4,
    "exception_rule": 5,
    "external_handoff": 6,
    "safety_advice": 7,
    "faq": 8,
    "privacy_policy": 9,
    "financial_policy": 10,
    "contact_or_address": 11,
}


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if "nodes" not in data or "edges" not in data:
        raise ValueError("JSON must contain 'nodes' and 'edges'.")

    return data


def wrap_text(text, width=36, max_lines=5):
    text = " ".join(str(text).split())
    lines = textwrap.wrap(text, width=width)

    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] += "..."

    return "\n".join(lines)


def make_label(node, show_text=True):
    node_id = node["id"]
    node_type = node.get("node_type", "")
    semantic_role = node.get("semantic_role", "")
    section_function = node.get("section_function", "")

    label_parts = [
        f"{node_id}",
        f"{node_type}",
        f"{semantic_role}",
        f"[{section_function}]",
    ]

    if show_text:
        label_parts.append(wrap_text(node.get("text", "")))

    if node.get("sensitive_entities"):
        label_parts.append("⚠ sensitive")

    return "\n".join(label_parts)


def get_node_style(node):
    node_type = node.get("node_type", "")

    style = NODE_TYPE_STYLE.get(
        node_type,
        {
            "shape": "box",
            "style": "filled",
            "fillcolor": "#FFFFFF",
        },
    ).copy()

    if node.get("sensitive_entities"):
        style["fillcolor"] = "#FFCDD2"
        style["color"] = "#B71C1C"
        style["penwidth"] = "2"

    return style


def get_edge_style(edge):
    edge_type = edge.get("edge_type", "")
    style = EDGE_STYLE.get(edge_type, {"color": "#666666"}).copy()
    style["label"] = edge_type
    style["fontsize"] = "9"
    return style


def filter_edges(edges, mode):
    """
    mode:
    - full: 保留全部边
    - structure: 只保留结构边，最清楚
    - risk: 只保留安全风险相关边
    - policy: 只保留规则/约束相关边
    """
    if mode == "full":
        return edges

    keep = {
        "structure": {
            "has_section",
            "has_step",
            "has_item",
            "has_faq",
            "next_step",
            "leads_to",
        },
        "risk": {
            "requires",
            "requires_input",
            "contains_sensitive_info",
            "submits_to",
            "sends_to",
            "handoff_to_external_service",
        },
        "policy": {
            "applies_to",
            "allows",
            "disallows",
            "has_exception",
            "branch_if",
            "refers_to_policy",
        },
    }

    return [e for e in edges if e.get("edge_type") in keep[mode]]


def draw_graph(data, output_prefix, mode="structure", show_text=True):
    nodes = data["nodes"]
    edges = filter_edges(data["edges"], mode)

    node_map = {n["id"]: n for n in nodes}

    dot = Digraph(
        name="semantic_graph",
        format="png",
        engine="dot",
    )

    dot.attr(
        rankdir="TB",
        splines="ortho",
        concentrate="true",
        overlap="false",
        nodesep="0.55",
        ranksep="0.85",
        fontsize="18",
        labelloc="t",
        label=f"Semantic Graph ({mode})",
    )

    dot.attr(
        "node",
        fontname="Arial",
        fontsize="10",
        margin="0.08",
    )

    dot.attr(
        "edge",
        fontname="Arial",
        fontsize="9",
        arrowsize="0.7",
    )

    # 按 section_function 分 cluster，视觉上更清楚
    grouped = {}
    for node in nodes:
        sf = node.get("section_function", "other")
        grouped.setdefault(sf, []).append(node)

    sorted_groups = sorted(
        grouped.items(),
        key=lambda x: SECTION_ORDER.get(x[0], 99),
    )

    for section_function, group_nodes in sorted_groups:
        with dot.subgraph(name=f"cluster_{section_function}") as c:
            c.attr(
                label=section_function,
                style="rounded,dashed",
                color="#BBBBBB",
                fontsize="14",
            )

            # 同一个 cluster 内，document 放前面
            group_nodes = sorted(
                group_nodes,
                key=lambda n: (n.get("node_type") != "document", n["id"]),
            )

            for node in group_nodes:
                c.node(
                    node["id"],
                    label=make_label(node, show_text=show_text),
                    **get_node_style(node),
                )

    for edge in edges:
        src = edge["source"]
        tgt = edge["target"]

        if src not in node_map or tgt not in node_map:
            continue

        dot.edge(src, tgt, **get_edge_style(edge))

    out_path = dot.render(output_prefix, cleanup=True)
    print(f"[OK] saved: {out_path}")

    # 同时输出 PDF，适合论文里看
    dot.format = "pdf"
    pdf_path = dot.render(output_prefix, cleanup=True)
    print(f"[OK] saved: {pdf_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("json_path")
    parser.add_argument("--output-prefix", default="semantic_graph")
    parser.add_argument(
        "--mode",
        choices=["structure", "risk", "policy", "full"],
        default="structure",
        help="structure 最清楚；risk 看安全风险边；policy 看规则边；full 保留全部边但可能较乱",
    )
    parser.add_argument(
        "--no-text",
        action="store_true",
        help="不显示长文本，只显示 id/type/role，图会更干净",
    )

    args = parser.parse_args()

    data = load_json(args.json_path)

    draw_graph(
        data=data,
        output_prefix=args.output_prefix,
        mode=args.mode,
        show_text=not args.no_text,
    )


if __name__ == "__main__":
    main()