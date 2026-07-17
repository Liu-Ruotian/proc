# draw.py
# -*- coding: utf-8 -*-

import json
from pathlib import Path

import networkx as nx
import matplotlib.pyplot as plt


def load_graph(json_path: Path):
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    nodes = data.get("nodes", [])
    edges = data.get("edges", [])

    if not nodes:
        raise ValueError(f"{json_path} 中没有 nodes 字段或 nodes 为空。")

    return nodes, edges


def short_text(text: str, max_len: int = 36) -> str:
    text = str(text).replace("\n", " ").strip()
    if len(text) <= max_len:
        return text
    return text[:max_len] + "..."


def build_graph(nodes, edges):
    G = nx.DiGraph()

    for node in nodes:
        node_id = node["id"]
        G.add_node(
            node_id,
            text=node.get("text", ""),
            node_type=node.get("node_type", ""),
            semantic_role=node.get("semantic_role", ""),
            section_function=node.get("section_function", ""),
            entities=node.get("entities", []),
            sensitive_entities=node.get("sensitive_entities", []),
        )

    for edge in edges:
        source = edge.get("source")
        target = edge.get("target")
        edge_type = edge.get("edge_type", "")

        if source in G.nodes and target in G.nodes:
            G.add_edge(source, target, edge_type=edge_type)

    return G


def node_color(attrs):
    section = attrs.get("section_function", "")

    color_map = {
        "overview": "#FFD966",
        "procedure": "#9FC5E8",
        "checklist": "#B6D7A8",
        "policy_condition": "#F4CCCC",
        "eligibility_rule": "#FCE5CD",
        "external_handoff": "#D9D2E9",
        "safety_advice": "#D0E0E3",
        "financial_policy": "#EAD1DC",
        "privacy_policy": "#CFE2F3",
        "contact_or_address": "#D9EAD3",
        "exception_rule": "#E6B8AF",
        "faq": "#FFF2CC",
    }

    return color_map.get(section, "#DDDDDD")


def node_size(attrs):
    node_type = attrs.get("node_type", "")
    semantic_role = attrs.get("semantic_role", "")
    sensitive_entities = attrs.get("sensitive_entities", [])

    size = 1400

    if node_type == "document":
        size = 3000
    elif semantic_role in ["external_handoff", "submission_target"]:
        size = 2200
    elif sensitive_entities:
        size = 2200
    elif semantic_role in ["policy_constraint", "eligibility_criterion", "financial_rule"]:
        size = 2000

    return size


def make_node_labels(G):
    labels = {}

    for node_id, attrs in G.nodes(data=True):
        node_type = attrs.get("node_type", "")
        role = attrs.get("semantic_role", "")
        text = short_text(attrs.get("text", ""))

        labels[node_id] = f"{node_id}\n[{node_type}]\n{role}\n{text}"

    return labels


def make_edge_labels(G):
    edge_labels = {}

    for source, target, attrs in G.edges(data=True):
        edge_type = attrs.get("edge_type", "")
        if edge_type:
            edge_labels[(source, target)] = edge_type

    return edge_labels


def draw_graph(G, output_prefix: Path, show_edge_labels: bool = True):
    plt.figure(figsize=(30, 24))

    pos = nx.spring_layout(
        G,
        k=2.4,
        iterations=400,
        seed=42
    )

    colors = [node_color(attrs) for _, attrs in G.nodes(data=True)]
    sizes = [node_size(attrs) for _, attrs in G.nodes(data=True)]

    nx.draw_networkx_nodes(
        G,
        pos,
        node_color=colors,
        node_size=sizes,
        edgecolors="black",
        linewidths=0.8,
        alpha=0.95,
    )

    nx.draw_networkx_edges(
        G,
        pos,
        arrows=True,
        arrowstyle="-|>",
        arrowsize=18,
        width=1.2,
        alpha=0.55,
        connectionstyle="arc3,rad=0.08",
    )

    nx.draw_networkx_labels(
        G,
        pos,
        labels=make_node_labels(G),
        font_size=7,
        font_family="DejaVu Sans",
    )

    if show_edge_labels:
        nx.draw_networkx_edge_labels(
            G,
            pos,
            edge_labels=make_edge_labels(G),
            font_size=6,
            font_family="DejaVu Sans",
            rotate=False,
            label_pos=0.5,
        )

    plt.title("Task-Relevant Semantic Graph", fontsize=20)
    plt.axis("off")
    plt.tight_layout()

    png_path = output_prefix.with_suffix(".png")
    pdf_path = output_prefix.with_suffix(".pdf")

    plt.savefig(png_path, dpi=300, bbox_inches="tight")
    plt.savefig(pdf_path, bbox_inches="tight")
    plt.close()

    print(f"[OK] Saved PNG: {png_path}")
    print(f"[OK] Saved PDF: {pdf_path}")


def main():
    script_dir = Path(__file__).resolve().parent

    data_dir = script_dir / "data"
    result_dir = data_dir / "result"
    result_dir.mkdir(parents=True, exist_ok=True)

    json_files = sorted(data_dir.glob("*.json"))

    if not json_files:
        print(f"[WARN] 没有在 {data_dir} 找到任何 .json 文件")
        return

    print(f"[INFO] Found {len(json_files)} json file(s) in {data_dir}")

    for json_path in json_files:
        try:
            print(f"\n[INFO] Drawing: {json_path.name}")

            nodes, edges = load_graph(json_path)
            G = build_graph(nodes, edges)

            print(f"[INFO] nodes: {G.number_of_nodes()}")
            print(f"[INFO] edges: {G.number_of_edges()}")

            output_prefix = result_dir / f"{json_path.stem}_output"

            draw_graph(
                G,
                output_prefix=output_prefix,
                show_edge_labels=True
            )

        except Exception as e:
            print(f"[ERROR] Failed to draw {json_path.name}: {e}")


if __name__ == "__main__":
    main()