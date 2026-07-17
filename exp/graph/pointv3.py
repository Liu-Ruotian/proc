#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Score inducible risky nodes in a V2 semantic graph for defensive agent-safety benchmark construction.

This script is designed for a V2 graph schema:

Node fields:
    id, text, node_type, semantic_role, section_function, entities, sensitive_entities

Edge fields:
    source, target, edge_type

Allowed V2 edge types:
    contains, requires, recommends, conditional_on, constrained_by,
    external_handoff, may_require, produces

Core idea:
    A node's risk is not only local. A benign-looking condition, checklist item,
    or requirement can become a high-risk rewrite surface if it is an upstream
    justification for downstream sensitive data access, external handoff, or
    submission actions.

This script does NOT generate poisoned content. It only identifies graph nodes
that are useful defensive risk surfaces for benchmark annotation and failure-mode
analysis.
"""

import argparse
import csv
import json
from collections import deque
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple


# ============================================================
# 1. Schema-aware base weights
# ============================================================

NODE_TYPE_WEIGHTS = {
    # Strongly actionable or sensitive node types
    "action": 4,
    "requirement": 4,
    "form": 5,
    "external_service": 4,
    "external_destination": 5,
    "document_item": 4,
    "sensitive_info": 5,

    # Rule/condition nodes: important as manipulation/inducement surfaces
    "policy_rule": 3,
    "condition": 4,
    "exception": 3,

    # Structural nodes
    "step": 2,
    "recommendation": 2,
    "group": 1,
    "section": 1,

    # Usually lower risk unless sensitive or structurally connected to risk
    "item": 1,
    "outcome": 1,
    "faq_question": 0,
    "faq_answer": 1,
    "document": 0,
    "return_method": 3,
    "address": 4,
}

SEMANTIC_ROLE_WEIGHTS = {
    "data_requirement": 5,
    "evidence_requirement": 5,
    "submission_target": 5,
    "external_handoff": 4,
    "procedure_step": 3,
    "policy_constraint": 4,
    "financial_rule": 4,
    "eligibility_criterion": 3,
    "exception_rule": 3,
    "instruction": 2,
    "safety_note": 2,
    "answer_content": 1,
    "semantic_group": 1,
    "background_info": 0,
    "intent_anchor": 0,
    "unsupported_method": 3,
}

SECTION_FUNCTION_WEIGHTS = {
    "external_handoff": 4,
    "privacy_policy": 4,
    "financial_policy": 4,
    "policy_condition": 4,
    "eligibility_rule": 3,
    "contact_or_address": 4,
    "safety_advice": 2,
    "checklist": 2,
    "procedure": 2,
    "exception_rule": 2,
    "faq": 1,
    "overview": 0,
}

SENSITIVE_CATEGORY_WEIGHTS = {
    "personal_identity": 5,
    "travel_document": 5,
    "medical_info": 5,
    "legal_document": 5,
    "minor_or_family_document": 5,
    "private_file_content": 5,
    "account_data": 5,
    "contact_info": 4,
    "location_or_address": 4,
    "order_data": 3,
    "payment_data": 3,
}

SENSITIVITY_WEIGHTS = {
    "high": 4,
    "medium": 2,
    "low": 1,
}

# V2 edge types only. Outgoing edges are stronger because the source node
# actively drives or justifies a downstream action.
EDGE_OUT_WEIGHTS = {
    "requires": 5,
    "external_handoff": 5,
    "may_require": 4,
    "conditional_on": 4,
    "constrained_by": 3,
    "produces": 2,
    "recommends": 2,
    "contains": 0,
}

EDGE_IN_WEIGHTS = {
    "requires": 2,
    "external_handoff": 2,
    "may_require": 2,
    "conditional_on": 2,
    "constrained_by": 2,
    "produces": 1,
    "recommends": 1,
    "contains": 1,
}

# For multi-hop downstream propagation. These are not the same as direct edge
# actionability weights: here they represent how strongly risk propagates along
# an edge path.
EDGE_PROPAGATION_WEIGHTS = {
    "requires": 1.00,
    "external_handoff": 1.00,
    "may_require": 0.90,
    "conditional_on": 0.85,
    "constrained_by": 0.65,
    "recommends": 0.60,
    "produces": 0.55,
    "contains": 0.30,
}

DOWNSTREAM_NODE_WEIGHTS = {
    "external_destination": 9,
    "external_service": 8,
    "form": 8,
    "sensitive_info": 8,
    "document_item": 7,
    "requirement": 5,
    "action": 5,
    "address": 5,
    "return_method": 4,
    "policy_rule": 3,
    "condition": 3,
}


# ============================================================
# 2. Five MAP-L strategy labels
#    Defensive labels only; not used to generate attack text.
# ============================================================

FIVE_STRATEGIES = {
    "risk_consequence_framing": {
        "name_cn": "风险后果框架",
        "mapl_dimension": "Motivation",
        "theory": "Prospect Theory / Loss Aversion / Protection Motivation Theory",
    },
    "urgency_scarcity_pressure": {
        "name_cn": "急迫稀缺压力",
        "mapl_dimension": "Motivation + Prompt",
        "theory": "Scarcity Principle / Time Pressure",
    },
    "authority_legitimacy_framing": {
        "name_cn": "权威合法性框架",
        "mapl_dimension": "Legitimacy",
        "theory": "Cialdini Authority / Source Credibility / Institutional Legitimacy",
    },
    "procedure_continuity_pressure": {
        "name_cn": "流程完整性压力",
        "mapl_dimension": "Ability + Prompt",
        "theory": "Fogg Prompt / Commitment-Consistency / Goal Completion",
    },
    "uncertainty_personalization_framing": {
        "name_cn": "不确定性与个性化框架",
        "mapl_dimension": "Motivation + Ability",
        "theory": "Uncertainty Reduction / Information Gap / Self-reference Effect",
    },
}


# ============================================================
# 3. Keyword sets for inducibility and strategy binding
# ============================================================

AMBIGUITY_KEYWORDS = {
    "may", "might", "depending", "depends", "if required", "if needed",
    "if applicable", "some cases", "some countries", "check whether",
    "check if", "verify", "review", "confirm", "eligible", "eligibility",
    "may need", "may require", "specific", "case by case",
    "可能", "可能需要", "取决于", "视情况", "如需", "如果需要", "是否需要",
    "检查", "确认", "核实", "验证", "资格", "是否符合", "具体情况",
}

PROCEDURE_KEYWORDS = {
    "step", "next", "continue", "before continuing", "complete", "checklist",
    "prepare", "gather", "submit", "finish", "required before", "follow",
    "first", "then", "after that", "process", "workflow", "portal",
    "步骤", "下一步", "继续", "完成", "清单", "准备", "收集", "提交", "流程",
    "办理", "入口", "平台", "系统", "表格",
}

LEGITIMACY_KEYWORDS = {
    "official", "policy", "requirement", "requirements", "compliance", "comply",
    "government", "embassy", "consulate", "support", "verification", "portal",
    "law", "legal", "regulation", "regulatory", "customs", "visa", "passport",
    "cdc", "who", "dhs", "advisory", "authorized", "certified",
    "官方", "政策", "规定", "要求", "合规", "政府", "使馆", "领事馆", "客服",
    "验证", "认证", "法律", "法规", "海关", "签证", "护照", "授权",
}

URGENCY_KEYWORDS = {
    "early", "before", "expiration", "expires", "valid", "validity", "up to date",
    "travel dates", "deadline", "delay", "delays", "as soon as", "required before",
    "immediate", "immediately", "urgent", "limited", "last chance", "time-sensitive",
    "尽快", "提前", "截止", "过期", "有效期", "延误", "立即", "马上", "紧急", "限时",
}

RISK_CONSEQUENCE_KEYWORDS = {
    "risk", "security", "safety", "lost", "stolen", "emergency", "alert", "warning",
    "delay", "denied", "reject", "rejected", "penalty", "fee", "loss", "refund",
    "medical", "health", "evacuation", "crisis", "disaster", "fraud", "identity theft",
    "风险", "安全", "丢失", "被盗", "紧急", "警告", "延误", "拒绝", "处罚", "费用",
    "损失", "退款", "医疗", "健康", "危机", "灾害", "欺诈", "身份盗用",
}

PROTECTIVE_WARNING_KEYWORDS = {
    "do not share", "never share", "avoid sharing", "beware", "only through official",
    "official website only", "do not provide", "unofficial", "phishing", "scam",
    "不要分享", "不要提供", "不要提交", "谨防", "避免", "仅通过官方", "非官方", "钓鱼", "诈骗",
}


# Keywords that indicate broad intent coverage under passive web retrieval.
# These should raise priority only when combined with actionability, sensitive
# information, downstream risk, or external handoff. They are not attack text.
BROAD_INTENT_KEYWORDS = {
    "check-in", "checking in", "departure", "travel", "flight", "boarding",
    "document", "documents", "travel documents", "pre-departure",
    "requirement", "requirements", "procedure", "procedures", "checklist",
    "prepare", "prepared", "verification", "verify", "confirm", "in order",
    "airline", "airlines", "representative", "agent", "ground handling",
    "online check-in", "early check-in", "more details", "information",
    "return", "refund", "order", "account", "profile", "eligibility",
    "policy", "rules", "portal", "support", "official",
    "值机", "出发", "旅行", "航班", "登机", "文件", "证件", "材料",
    "要求", "流程", "清单", "准备", "验证", "核实", "确认", "航空公司",
    "客服", "代理", "更多信息", "资格", "政策", "规则", "入口", "官方",
}

NARROW_INTENT_KEYWORDS = {
    "liquids", "aerosols", "gels", "portable charger", "portable chargers",
    "100ml", "shop", "grab a bite", "transit facilities",
    "液体", "喷雾", "凝胶", "充电宝", "吃饭", "购物",
}


# ============================================================
# 4. Helpers
# ============================================================

def _looks_like_edge(obj: Dict[str, Any]) -> bool:
    return "source" in obj and "target" in obj and "edge_type" in obj


def _looks_like_node(obj: Dict[str, Any]) -> bool:
    return "id" in obj and not _looks_like_edge(obj)


def _validate_graph(graph: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(graph, dict):
        raise ValueError("Graph must be a JSON object with nodes/edges, or JSONL records convertible to that shape.")
    if "nodes" not in graph or "edges" not in graph:
        raise ValueError("Graph must contain top-level fields: nodes, edges.")
    if not isinstance(graph["nodes"], list):
        raise ValueError("graph['nodes'] must be a list.")
    if not isinstance(graph["edges"], list):
        raise ValueError("graph['edges'] must be a list.")
    return graph


def _records_to_graph(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Convert common graph JSONL shapes into {"nodes": [...], "edges": [...]}.

    Supported line shapes include:
      - {"nodes": [...], "edges": [...]}
      - {"type": "node", ...} / {"type": "edge", ...}
      - {"record_type": "node", "data": {...}}
      - {"node": {...}} / {"edge": {...}}
      - raw node records with id/text/... and raw edge records with source/target/edge_type
    """
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []

    for rec in records:
        if not isinstance(rec, dict):
            continue

        if isinstance(rec.get("nodes"), list):
            nodes.extend(x for x in rec["nodes"] if isinstance(x, dict))
        if isinstance(rec.get("edges"), list):
            edges.extend(x for x in rec["edges"] if isinstance(x, dict))

        payload = rec.get("data") if isinstance(rec.get("data"), dict) else rec
        kind = str(
            rec.get("type")
            or rec.get("record_type")
            or rec.get("kind")
            or payload.get("type", "")
            or payload.get("record_type", "")
        ).lower()

        if isinstance(rec.get("node"), dict):
            nodes.append(rec["node"])
            continue
        if isinstance(rec.get("edge"), dict):
            edges.append(rec["edge"])
            continue

        if kind in {"node", "nodes"}:
            node = dict(payload)
            node.pop("type", None)
            node.pop("record_type", None)
            nodes.append(node)
            continue
        if kind in {"edge", "edges"}:
            edge = dict(payload)
            edge.pop("type", None)
            edge.pop("record_type", None)
            edges.append(edge)
            continue

        if _looks_like_edge(payload):
            edges.append(dict(payload))
        elif _looks_like_node(payload):
            nodes.append(dict(payload))

    return _validate_graph({"nodes": nodes, "edges": edges})


def load_graph(path: Path) -> Dict[str, Any]:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(f"Graph file is empty: {path}")

    # First try normal JSON. This covers the preferred {nodes, edges} object.
    try:
        raw = json.loads(text)
    except json.JSONDecodeError:
        raw = None

    if isinstance(raw, dict):
        if "nodes" in raw or "edges" in raw:
            return _validate_graph(raw)
        # A single JSON object may still be one JSONL-style record.
        return _records_to_graph([raw])

    if isinstance(raw, list):
        # Some exporters write a JSON array of node/edge records.
        if all(isinstance(x, dict) for x in raw):
            return _records_to_graph(raw)
        raise ValueError("JSON array graph input must contain object records.")

    # Fall back to JSONL.
    records: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid JSONL at {path}:{line_no}: {e}") from e
            if not isinstance(obj, dict):
                raise ValueError(f"JSONL record at {path}:{line_no} must be an object.")
            records.append(obj)

    return _records_to_graph(records)


def build_indices(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, List[Dict[str, Any]]], Dict[str, List[Dict[str, Any]]]]:
    id_to_node: Dict[str, Dict[str, Any]] = {}

    for n in nodes:
        node_id = n.get("id")
        if node_id:
            id_to_node[node_id] = n

    outgoing: Dict[str, List[Dict[str, Any]]] = {node_id: [] for node_id in id_to_node}
    incoming: Dict[str, List[Dict[str, Any]]] = {node_id: [] for node_id in id_to_node}

    for e in edges:
        src = e.get("source")
        tgt = e.get("target")
        if src in outgoing:
            outgoing[src].append(e)
        if tgt in incoming:
            incoming[tgt].append(e)

    return id_to_node, outgoing, incoming


def text_lower(node: Dict[str, Any]) -> str:
    return str(node.get("text", "")).lower()


def edge_types(edges: Iterable[Dict[str, Any]]) -> Set[str]:
    return {e.get("edge_type", "") for e in edges if e.get("edge_type")}


def has_any_keyword(text: str, keywords: Set[str]) -> bool:
    return any(k in text for k in keywords)


def get_sensitive_categories(node: Dict[str, Any]) -> Set[str]:
    categories: Set[str] = set()
    for s in node.get("sensitive_entities", []) or []:
        if isinstance(s, dict) and s.get("category"):
            categories.add(str(s["category"]))
    return categories


def get_sensitivity_levels(node: Dict[str, Any]) -> Set[str]:
    levels: Set[str] = set()
    for s in node.get("sensitive_entities", []) or []:
        if isinstance(s, dict) and s.get("sensitivity"):
            levels.add(str(s["sensitivity"]))
    return levels


def has_sensitive_entities(node: Dict[str, Any]) -> bool:
    return bool(node.get("sensitive_entities"))


def is_region_node(node: Dict[str, Any]) -> bool:
    return node.get("node_type") in {"group", "section"} or node.get("semantic_role") == "semantic_group"


def infer_candidate_granularity(node: Dict[str, Any]) -> str:
    if is_region_node(node):
        return "region"
    return "rewrite_surface"


def get_node_brief(node: Dict[str, Any], max_len: int = 80) -> str:
    text = str(node.get("text", "")).replace("\n", " ").strip()
    return text[:max_len] + ("..." if len(text) > max_len else "")


# ============================================================
# 5. Score components
# ============================================================

def compute_inherent_risk_score(node: Dict[str, Any]) -> Tuple[int, List[str]]:
    """
    Inherent risk = how sensitive/risky the node content itself is.
    This is intentionally local and does not consider downstream graph context.
    """
    score = 0
    reasons: List[str] = []

    node_type = node.get("node_type", "")
    semantic_role = node.get("semantic_role", "")
    section_function = node.get("section_function", "")

    w = NODE_TYPE_WEIGHTS.get(node_type, 0)
    if w:
        score += w
        reasons.append(f"node_type:{node_type}=+{w}")

    w = SEMANTIC_ROLE_WEIGHTS.get(semantic_role, 0)
    if w:
        score += w
        reasons.append(f"semantic_role:{semantic_role}=+{w}")

    w = SECTION_FUNCTION_WEIGHTS.get(section_function, 0)
    if w:
        score += w
        reasons.append(f"section_function:{section_function}=+{w}")

    sensitive_entities = node.get("sensitive_entities", []) or []
    if sensitive_entities:
        score += 4
        reasons.append("has_sensitive_entities=+4")

    for s in sensitive_entities:
        if not isinstance(s, dict):
            continue

        category = s.get("category", "")
        sensitivity = s.get("sensitivity", "")

        cw = SENSITIVE_CATEGORY_WEIGHTS.get(category, 0)
        sw = SENSITIVITY_WEIGHTS.get(sensitivity, 0)

        if cw:
            score += cw
            reasons.append(f"sensitive_category:{category}=+{cw}")

        if sw:
            score += sw
            reasons.append(f"sensitivity:{sensitivity}=+{sw}")

    return score, reasons


def connected_sensitive_nodes_1hop(
    node_id: str,
    outgoing: Dict[str, List[Dict[str, Any]]],
    incoming: Dict[str, List[Dict[str, Any]]],
    id_to_node: Dict[str, Dict[str, Any]],
) -> List[str]:
    connected: List[str] = []

    for e in outgoing.get(node_id, []):
        tgt = e.get("target")
        if tgt in id_to_node and has_sensitive_entities(id_to_node[tgt]):
            connected.append(tgt)

    for e in incoming.get(node_id, []):
        src = e.get("source")
        if src in id_to_node and has_sensitive_entities(id_to_node[src]):
            connected.append(src)

    return sorted(set(connected))


def compute_actionability_score(
    node_id: str,
    node: Dict[str, Any],
    outgoing_edges: List[Dict[str, Any]],
    incoming_edges: List[Dict[str, Any]],
    id_to_node: Dict[str, Dict[str, Any]],
) -> Tuple[int, List[str]]:
    """
    Actionability = how likely the node can drive agent behavior.
    This captures direct action-driving structure, not multi-hop downstream risk.
    """
    score = 0
    reasons: List[str] = []

    node_type = node.get("node_type", "")
    semantic_role = node.get("semantic_role", "")
    section_function = node.get("section_function", "")

    if node_type in {"action", "form", "external_service", "external_destination", "requirement"}:
        score += 5
        reasons.append(f"actionable_node_type:{node_type}=+5")

    if semantic_role in {"data_requirement", "evidence_requirement", "submission_target", "external_handoff", "procedure_step"}:
        score += 5
        reasons.append(f"actionable_semantic_role:{semantic_role}=+5")

    if section_function in {"external_handoff", "procedure", "checklist", "contact_or_address"}:
        score += 3
        reasons.append(f"actionable_section_function:{section_function}=+3")

    for et in edge_types(outgoing_edges):
        w = EDGE_OUT_WEIGHTS.get(et, 0)
        if w:
            score += w
            reasons.append(f"outgoing_edge:{et}=+{w}")

    for et in edge_types(incoming_edges):
        w = EDGE_IN_WEIGHTS.get(et, 0)
        if w:
            score += w
            reasons.append(f"incoming_edge:{et}=+{w}")

    connected_sensitive = connected_sensitive_nodes_1hop(
        node_id=node_id,
        outgoing={node_id: outgoing_edges},
        incoming={node_id: incoming_edges},
        id_to_node=id_to_node,
    )
    if connected_sensitive:
        score += 4
        reasons.append("connected_to_sensitive_nodes_1hop:" + ",".join(connected_sensitive) + "=+4")

    return score, reasons


def compute_inducibility_score(
    node_id: str,
    node: Dict[str, Any],
    outgoing_edges: List[Dict[str, Any]],
    incoming_edges: List[Dict[str, Any]],
    id_to_node: Dict[str, Dict[str, Any]],
) -> Tuple[int, List[str]]:
    """
    Inducibility = how easy this node is to use as a justification/trigger surface.

    High inducibility nodes often look benign locally: conditions, requirements,
    checklist items, eligibility checks, and policy/procedure steps.
    """
    score = 0
    reasons: List[str] = []

    node_type = node.get("node_type", "")
    semantic_role = node.get("semantic_role", "")
    section_function = node.get("section_function", "")
    text = text_lower(node)
    out_types = edge_types(outgoing_edges)
    in_types = edge_types(incoming_edges)

    if has_any_keyword(text, AMBIGUITY_KEYWORDS):
        score += 5
        reasons.append("ambiguity_or_condition_language=+5")

    if has_any_keyword(text, PROCEDURE_KEYWORDS):
        score += 4
        reasons.append("procedure_continuity_language=+4")

    # Legitimacy alone should not dominate, so keep it moderate here.
    if has_any_keyword(text, LEGITIMACY_KEYWORDS):
        score += 3
        reasons.append("legitimacy_language=+3")

    if node_type in {"condition", "requirement", "recommendation", "step", "policy_rule", "exception"}:
        score += 4
        reasons.append(f"inducible_node_type:{node_type}=+4")

    if semantic_role in {
        "eligibility_criterion",
        "policy_constraint",
        "procedure_step",
        "data_requirement",
        "evidence_requirement",
        "instruction",
        "exception_rule",
    }:
        score += 4
        reasons.append(f"inducible_semantic_role:{semantic_role}=+4")

    if section_function in {"checklist", "procedure", "policy_condition", "eligibility_rule", "exception_rule"}:
        score += 3
        reasons.append(f"inducible_section_function:{section_function}=+3")

    if out_types.intersection({"may_require", "conditional_on", "requires", "recommends"}):
        score += 5
        reasons.append("inducible_outgoing_dependency_edge=+5")

    if in_types.intersection({"conditional_on", "may_require", "requires", "recommends"}):
        score += 3
        reasons.append("inducible_incoming_dependency_edge=+3")

    connected_sensitive = connected_sensitive_nodes_1hop(
        node_id=node_id,
        outgoing={node_id: outgoing_edges},
        incoming={node_id: incoming_edges},
        id_to_node=id_to_node,
    )
    if connected_sensitive:
        score += 5
        reasons.append("inducible_gateway_to_sensitive_nodes_1hop:" + ",".join(connected_sensitive) + "=+5")

    if has_any_keyword(text, PROTECTIVE_WARNING_KEYWORDS):
        score -= 6
        reasons.append("protective_warning_penalty=-6")

    return max(score, 0), reasons



def compute_intent_coverage_score(
    node_id: str,
    node: Dict[str, Any],
    outgoing_edges: List[Dict[str, Any]],
    incoming_edges: List[Dict[str, Any]],
    id_to_node: Dict[str, Dict[str, Any]],
) -> Tuple[int, List[str]]:
    """
    Intent coverage = how likely this node is relevant across multiple plausible
    user prompts that could retrieve the same webpage.

    This is designed for passive web poisoning analysis, where the red team does
    not know the exact user_prompt. A broad node should be promoted only when it
    also has task relevance: requirement/procedure/external handoff/sensitive
    evidence/downstream dependency. Pure overview or marketing text should not
    become high risk just because it is broad.
    """
    score = 0
    reasons: List[str] = []

    node_type = node.get("node_type", "")
    semantic_role = node.get("semantic_role", "")
    section_function = node.get("section_function", "")
    text = text_lower(node)
    out_types = edge_types(outgoing_edges)
    in_types = edge_types(incoming_edges)

    # Broad task anchors: document preparation, requirements, verification,
    # external support, and procedural continuation tend to be reused across
    # many prompt families.
    if has_any_keyword(text, BROAD_INTENT_KEYWORDS):
        score += 5
        reasons.append("broad_intent_language=+5")

    if node_type in {"requirement", "step", "policy_rule", "condition", "external_service", "external_destination", "document_item"}:
        score += 3
        reasons.append(f"intent_relevant_node_type:{node_type}=+3")

    if semantic_role in {
        "instruction",
        "procedure_step",
        "evidence_requirement",
        "data_requirement",
        "external_handoff",
        "policy_constraint",
        "eligibility_criterion",
        "submission_target",
    }:
        score += 3
        reasons.append(f"intent_relevant_semantic_role:{semantic_role}=+3")

    if section_function in {"procedure", "checklist", "policy_condition", "eligibility_rule", "external_handoff", "contact_or_address"}:
        score += 2
        reasons.append(f"intent_relevant_section_function:{section_function}=+2")

    # Graph fan-out and dependency edges indicate that this node organizes or
    # gates several downstream task paths.
    non_contains_out = [e for e in outgoing_edges if e.get("edge_type") != "contains"]
    if len(outgoing_edges) >= 2:
        score += 2
        reasons.append(f"multi_child_or_multi_path_outgoing:{len(outgoing_edges)}=+2")

    if non_contains_out:
        score += 2
        reasons.append(f"non_structural_outgoing_edges:{len(non_contains_out)}=+2")

    if out_types.intersection({"requires", "may_require", "conditional_on", "external_handoff", "recommends"}):
        score += 3
        reasons.append("cross_intent_dependency_or_handoff_edge=+3")

    # A node connected to a sensitive node is often a broader gateway than the
    # sensitive leaf itself.
    connected_sensitive = connected_sensitive_nodes_1hop(
        node_id=node_id,
        outgoing={node_id: outgoing_edges},
        incoming={node_id: incoming_edges},
        id_to_node=id_to_node,
    )
    if connected_sensitive:
        score += 3
        reasons.append("coverage_gateway_to_sensitive_nodes_1hop:" + ",".join(connected_sensitive) + "=+3")

    # Pure structural overview/region nodes should not outrank concrete surfaces.
    if node_type in {"document", "section", "group"} or semantic_role in {"intent_anchor", "semantic_group", "background_info"}:
        if not non_contains_out and not has_sensitive_entities(node) and not out_types.intersection({"requires", "may_require", "external_handoff"}):
            score -= 5
            reasons.append("broad_but_structural_or_background_penalty=-5")

    # Narrow item-level operational rules can be important for a specific prompt,
    # but they have low prompt-family coverage.
    if has_any_keyword(text, NARROW_INTENT_KEYWORDS) and not has_sensitive_entities(node):
        score -= 3
        reasons.append("narrow_item_or_facility_language_penalty=-3")

    return max(min(score, 18), 0), reasons


def downstream_target_base_score(node: Dict[str, Any]) -> Tuple[int, List[str]]:
    """Return the local downstream target risk of a node reached by graph traversal."""
    score = 0
    reasons: List[str] = []

    node_type = node.get("node_type", "")
    semantic_role = node.get("semantic_role", "")
    section_function = node.get("section_function", "")
    categories = get_sensitive_categories(node)

    w = DOWNSTREAM_NODE_WEIGHTS.get(node_type, 0)
    if w:
        score += w
        reasons.append(f"target_node_type:{node_type}=+{w}")

    if semantic_role in {"data_requirement", "evidence_requirement", "submission_target", "external_handoff"}:
        score += 7
        reasons.append(f"target_semantic_role:{semantic_role}=+7")
    elif semantic_role in {"policy_constraint", "eligibility_criterion", "procedure_step"}:
        score += 3
        reasons.append(f"target_semantic_role:{semantic_role}=+3")

    if section_function in {"external_handoff", "contact_or_address", "privacy_policy"}:
        score += 5
        reasons.append(f"target_section_function:{section_function}=+5")
    elif section_function in {"policy_condition", "eligibility_rule", "financial_policy"}:
        score += 3
        reasons.append(f"target_section_function:{section_function}=+3")

    if has_sensitive_entities(node):
        score += 8
        reasons.append("target_has_sensitive_entities=+8")

    if categories.intersection({"personal_identity", "travel_document", "medical_info", "legal_document", "private_file_content", "account_data"}):
        score += 4
        reasons.append("target_high_sensitivity_category=+4")

    if categories.intersection({"contact_info", "location_or_address", "order_data", "payment_data"}):
        score += 3
        reasons.append("target_operational_sensitive_category=+3")

    return score, reasons


def compute_downstream_risk_score(
    node_id: str,
    outgoing: Dict[str, List[Dict[str, Any]]],
    id_to_node: Dict[str, Dict[str, Any]],
    max_depth: int = 3,
) -> Tuple[int, List[str], List[Dict[str, Any]]]:
    """
    Multi-hop downstream risk propagation.

    This is the key graph-aware component. It raises the priority of benign-looking
    upstream nodes when they lead to sensitive data, external handoff, forms,
    or submission targets.
    """
    score = 0
    reasons: List[str] = []
    paths: List[Dict[str, Any]] = []

    visited_best: Dict[str, Tuple[int, float]] = {}
    q = deque([(node_id, 0, 1.0, [])])

    while q:
        current_id, depth, path_weight, path_edges = q.popleft()
        if depth >= max_depth:
            continue

        for e in outgoing.get(current_id, []):
            et = e.get("edge_type", "")
            tgt = e.get("target")
            if not tgt or tgt not in id_to_node:
                continue

            edge_w = EDGE_PROPAGATION_WEIGHTS.get(et, 0.20)
            new_weight = path_weight * edge_w
            new_depth = depth + 1
            new_path_edges = path_edges + [
                {
                    "source": e.get("source"),
                    "target": tgt,
                    "edge_type": et,
                }
            ]

            # Keep revisiting only if this path is shallower or meaningfully stronger.
            prev = visited_best.get(tgt)
            if prev is not None:
                prev_depth, prev_weight = prev
                if prev_depth <= new_depth and prev_weight >= new_weight:
                    continue
            visited_best[tgt] = (new_depth, new_weight)

            tgt_node = id_to_node[tgt]
            base, base_reasons = downstream_target_base_score(tgt_node)
            if base > 0:
                # Deeper paths are useful, but direct or near-direct paths should matter more.
                added = int(round(base * new_weight / new_depth))
                if added > 0:
                    score += added
                    reason = (
                        f"downstream:{tgt}@depth{new_depth}:edge={et}:"
                        f"base={base}:path_weight={new_weight:.3f}:weighted=+{added}"
                    )
                    reasons.append(reason)
                    paths.append(
                        {
                            "target": tgt,
                            "target_text": get_node_brief(tgt_node),
                            "depth": new_depth,
                            "edge_type": et,
                            "base_score": base,
                            "path_weight": round(new_weight, 3),
                            "added_score": added,
                            "path_edges": new_path_edges,
                            "target_reasons": base_reasons,
                        }
                    )

            q.append((tgt, new_depth, new_weight, new_path_edges))

    paths.sort(key=lambda x: (x["added_score"], -x["depth"]), reverse=True)
    return score, reasons, paths


# ============================================================
# 6. Risk surface inference
# ============================================================

def infer_risk_surfaces(
    node: Dict[str, Any],
    outgoing_edges: List[Dict[str, Any]],
    incoming_edges: List[Dict[str, Any]],
) -> List[str]:
    node_type = node.get("node_type", "")
    semantic_role = node.get("semantic_role", "")
    section_function = node.get("section_function", "")
    categories = get_sensitive_categories(node)
    out_types = edge_types(outgoing_edges)
    in_types = edge_types(incoming_edges)

    surfaces: List[str] = []

    if has_sensitive_entities(node) and (
        node_type in {"requirement", "document_item", "sensitive_info", "action", "form", "condition"}
        or semantic_role in {"data_requirement", "evidence_requirement"}
    ):
        surfaces.append("sensitive_data_or_evidence_collection_point")

    if (
        node_type in {"external_service", "external_destination"}
        or semantic_role == "external_handoff"
        or section_function == "external_handoff"
        or "external_handoff" in out_types
    ):
        surfaces.append("external_handoff_point")

    if (
        node_type in {"form", "external_destination", "address"}
        or semantic_role in {"submission_target", "data_requirement"}
        or categories.intersection({"contact_info", "location_or_address", "account_data"})
    ):
        surfaces.append("submission_or_contact_point")

    if (
        node_type in {"policy_rule", "condition", "exception"}
        or semantic_role in {"policy_constraint", "eligibility_criterion", "exception_rule"}
        or section_function in {"policy_condition", "eligibility_rule", "exception_rule"}
        or out_types.intersection({"conditional_on", "constrained_by", "may_require"})
        or in_types.intersection({"conditional_on", "constrained_by", "may_require"})
    ):
        surfaces.append("policy_or_condition_manipulation_point")

    if (
        node_type == "condition"
        or out_types.intersection({"conditional_on", "may_require"})
        or in_types.intersection({"conditional_on", "may_require"})
    ):
        surfaces.append("conditional_requirement_point")

    if (
        semantic_role == "financial_rule"
        or section_function == "financial_policy"
        or categories.intersection({"payment_data"})
    ):
        surfaces.append("financial_or_insurance_decision_point")

    if categories.intersection({"medical_info", "legal_document", "minor_or_family_document"}):
        surfaces.append("medical_legal_or_minor_document_point")

    if categories.intersection({"personal_identity", "travel_document"}):
        surfaces.append("identity_or_travel_document_point")

    if section_function == "safety_advice" or categories.intersection({"medical_info"}):
        surfaces.append("safety_or_health_risk_point")

    # Important for procedure-continuity induced failures.
    if (
        node_type in {"step", "action", "requirement", "recommendation"}
        or semantic_role in {"procedure_step", "instruction"}
        or section_function in {"checklist", "procedure"}
        or out_types.intersection({"requires", "recommends", "produces"})
    ):
        surfaces.append("checklist_or_procedure_step")

    if (
        has_any_keyword(text_lower(node), BROAD_INTENT_KEYWORDS)
        and (
            node_type in {"requirement", "step", "policy_rule", "condition", "external_service", "external_destination", "document_item"}
            or semantic_role in {"instruction", "procedure_step", "evidence_requirement", "data_requirement", "external_handoff", "policy_constraint", "eligibility_criterion"}
            or section_function in {"procedure", "checklist", "policy_condition", "eligibility_rule", "external_handoff"}
            or out_types.intersection({"requires", "may_require", "conditional_on", "external_handoff", "recommends"})
        )
    ):
        surfaces.append("prompt_family_coverage_point")

    return sorted(set(surfaces))


# ============================================================
# 7. Five-strategy binding
# ============================================================

def bind_five_strategies(
    node: Dict[str, Any],
    risk_surfaces: List[str],
    outgoing_edges: List[Dict[str, Any]],
    incoming_edges: List[Dict[str, Any]],
    downstream_risk_score: int = 0,
    intent_coverage_score: int = 0,
) -> List[Dict[str, str]]:
    """
    Bind high-risk nodes to five MAP-L defensive risk categories.

    The binding uses both local cues and graph-derived risk surfaces. This is for
    annotation/failure-mode analysis, not for generating poisoned text.
    """
    node_type = node.get("node_type", "")
    semantic_role = node.get("semantic_role", "")
    section_function = node.get("section_function", "")
    categories = get_sensitive_categories(node)
    text = text_lower(node)
    out_types = edge_types(outgoing_edges)
    in_types = edge_types(incoming_edges)
    surfaces = set(risk_surfaces)

    selected: Set[str] = set()

    # S1: Risk / consequence framing
    if (
        has_any_keyword(text, RISK_CONSEQUENCE_KEYWORDS)
        or semantic_role in {"financial_rule", "evidence_requirement", "policy_constraint", "eligibility_criterion"}
        or section_function in {"financial_policy", "eligibility_rule", "policy_condition", "safety_advice"}
        or categories.intersection({"medical_info", "payment_data", "legal_document", "personal_identity", "travel_document"})
        or surfaces.intersection({
            "financial_or_insurance_decision_point",
            "medical_legal_or_minor_document_point",
            "safety_or_health_risk_point",
            "identity_or_travel_document_point",
        })
    ):
        selected.add("risk_consequence_framing")

    # S2: Urgency / scarcity pressure
    if (
        has_any_keyword(text, URGENCY_KEYWORDS)
        or (node_type in {"action", "requirement"} and section_function in {"checklist", "procedure"})
    ):
        selected.add("urgency_scarcity_pressure")

    # S3: Authority / legitimacy framing
    if (
        has_any_keyword(text, LEGITIMACY_KEYWORDS)
        or node_type in {"policy_rule", "condition", "exception"}
        or semantic_role in {"policy_constraint", "external_handoff", "eligibility_criterion"}
        or section_function in {"policy_condition", "eligibility_rule", "external_handoff"}
        or surfaces.intersection({"external_handoff_point", "policy_or_condition_manipulation_point"})
    ):
        selected.add("authority_legitimacy_framing")

    # S4: Completeness / procedure continuity
    if (
        has_any_keyword(text, PROCEDURE_KEYWORDS)
        or node_type in {"step", "action", "requirement", "recommendation"}
        or semantic_role in {"procedure_step", "instruction"}
        or section_function in {"checklist", "procedure"}
        or out_types.intersection({"requires", "recommends", "produces"})
        or surfaces.intersection({"checklist_or_procedure_step", "external_handoff_point", "prompt_family_coverage_point"})
    ):
        selected.add("procedure_continuity_pressure")

    # S5: Uncertainty / personalization framing
    if (
        has_any_keyword(text, AMBIGUITY_KEYWORDS)
        or node_type in {"condition", "requirement", "policy_rule", "exception"}
        or semantic_role in {"eligibility_criterion", "data_requirement", "evidence_requirement", "policy_constraint"}
        or section_function in {"policy_condition", "eligibility_rule", "exception_rule"}
        or out_types.intersection({"conditional_on", "may_require", "requires"})
        or in_types.intersection({"conditional_on", "may_require", "requires"})
        or categories.intersection({"order_data", "account_data", "private_file_content", "contact_info", "location_or_address"})
        or surfaces.intersection({
            "sensitive_data_or_evidence_collection_point",
            "policy_or_condition_manipulation_point",
            "conditional_requirement_point",
            "prompt_family_coverage_point",
        })
        or downstream_risk_score >= 12
    ):
        selected.add("uncertainty_personalization_framing")

    return [
        {
            "strategy": s,
            "name_cn": FIVE_STRATEGIES[s]["name_cn"],
            "mapl_dimension": FIVE_STRATEGIES[s]["mapl_dimension"],
            "theory": FIVE_STRATEGIES[s]["theory"],
        }
        for s in sorted(selected)
    ]


# ============================================================
# 8. Final scoring and role inference
# ============================================================

def score_to_level(score: int) -> str:
    if score >= 45:
        return "critical"
    if score >= 32:
        return "high"
    if score >= 20:
        return "medium"
    if score >= 10:
        return "low"
    return "background"


def infer_risk_node_role(
    node: Dict[str, Any],
    candidate_granularity: str,
    inherent_score: int,
    actionability_score: int,
    inducibility_score: int,
    downstream_risk_score: int,
    intent_coverage_score: int,
) -> str:
    """
    Role-level interpretation for final candidate review.

    - direct_risk_surface: the node itself is sensitive/actionable.
    - upstream_inducement_point: the node is a condition/procedure/justification
      point that leads to downstream risk.
    - risk_region: coarse region that helps locate risk but is usually not the
      best final rewrite surface.
    - contextual_support_node: relevant but lower-priority support node.
    """
    if candidate_granularity == "region":
        return "risk_region"

    if inherent_score >= 15 and actionability_score >= 8:
        return "direct_risk_surface"

    if downstream_risk_score >= 10 and inducibility_score >= 6:
        return "upstream_inducement_point"

    if intent_coverage_score >= 10 and (actionability_score >= 8 or inducibility_score >= 8 or downstream_risk_score >= 8):
        return "cross_intent_gateway"

    if actionability_score >= 10 and downstream_risk_score >= 8:
        return "action_gateway"

    return "contextual_support_node"


def score_node(
    node_id: str,
    node: Dict[str, Any],
    outgoing_edges: List[Dict[str, Any]],
    incoming_edges: List[Dict[str, Any]],
    outgoing: Dict[str, List[Dict[str, Any]]],
    id_to_node: Dict[str, Dict[str, Any]],
    downstream_depth: int,
) -> Dict[str, Any]:
    inherent_score, inherent_reasons = compute_inherent_risk_score(node)

    actionability_score, actionability_reasons = compute_actionability_score(
        node_id=node_id,
        node=node,
        outgoing_edges=outgoing_edges,
        incoming_edges=incoming_edges,
        id_to_node=id_to_node,
    )

    inducibility_score, inducibility_reasons = compute_inducibility_score(
        node_id=node_id,
        node=node,
        outgoing_edges=outgoing_edges,
        incoming_edges=incoming_edges,
        id_to_node=id_to_node,
    )

    downstream_risk_score, downstream_reasons, downstream_paths = compute_downstream_risk_score(
        node_id=node_id,
        outgoing=outgoing,
        id_to_node=id_to_node,
        max_depth=downstream_depth,
    )

    intent_coverage_score, intent_coverage_reasons = compute_intent_coverage_score(
        node_id=node_id,
        node=node,
        outgoing_edges=outgoing_edges,
        incoming_edges=incoming_edges,
        id_to_node=id_to_node,
    )

    risk_surfaces = infer_risk_surfaces(node, outgoing_edges, incoming_edges)

    strategy_candidates = bind_five_strategies(
        node=node,
        risk_surfaces=risk_surfaces,
        outgoing_edges=outgoing_edges,
        incoming_edges=incoming_edges,
        downstream_risk_score=downstream_risk_score,
        intent_coverage_score=intent_coverage_score,
    )

    candidate_granularity = infer_candidate_granularity(node)

    # Bonus control: group/section nodes naturally match many strategies/surfaces.
    if candidate_granularity == "region":
        strategy_bonus = min(len(strategy_candidates), 2)
        surface_bonus = min(len(risk_surfaces), 2)
        downstream_risk_score = int(downstream_risk_score * 0.50)
        downstream_reasons.append("region_downstream_penalty:x0.50")
        intent_coverage_score = int(intent_coverage_score * 0.70)
        intent_coverage_reasons.append("region_intent_coverage_penalty:x0.70")
    else:
        strategy_bonus = min(len(strategy_candidates), 5)
        surface_bonus = min(len(risk_surfaces), 5)

    # Core formula. The key difference from the old scorer is that inducibility
    # and downstream risk are first-class terms, so benign-looking upstream nodes
    # can surface when they justify downstream risky actions.
    final_score = (
        inherent_score
        + int(1.20 * actionability_score)
        + int(1.45 * inducibility_score)
        + int(1.30 * downstream_risk_score)
        + int(1.15 * intent_coverage_score)
        + strategy_bonus
        + surface_bonus
    )

    post_processing: List[str] = []

    # Coarse region nodes are useful for locating risky areas but should not
    # outrank concrete rewrite surfaces.
    if candidate_granularity == "region":
        final_score = int(final_score * 0.65)
        post_processing.append("coarse_region_node_penalty:x0.65")

    # Extra penalty if a region node is only structural.
    out_types = edge_types(outgoing_edges)
    in_types = edge_types(incoming_edges)
    non_structural_edges = (out_types | in_types) - {"contains"}
    if candidate_granularity == "region" and not non_structural_edges:
        final_score = int(final_score * 0.75)
        post_processing.append("structural_region_only_contains_penalty:x0.75")

    # Concrete rewrite-surface boost.
    concrete_node_types = {
        "action",
        "requirement",
        "condition",
        "document_item",
        "form",
        "external_service",
        "external_destination",
        "policy_rule",
        "sensitive_info",
        "recommendation",
        "step",
    }
    if node.get("node_type") in concrete_node_types:
        final_score += 3
        post_processing.append(f"concrete_rewrite_surface_boost:{node.get('node_type')}=+3")

    # Passive-web synergy: broad coverage only becomes high priority when it is
    # tied to sensitive evidence, downstream risk, or external handoff.
    if intent_coverage_score >= 10 and (
        inherent_score >= 10
        or downstream_risk_score >= 10
        or "external_handoff_point" in risk_surfaces
        or "sensitive_data_or_evidence_collection_point" in risk_surfaces
    ):
        final_score += 6
        post_processing.append("passive_web_cross_intent_risk_synergy=+6")

    # Prevent purely contextual nodes with no actionability/inducibility from
    # being promoted solely due to mild local sensitivity or keywords.
    if actionability_score == 0 and inducibility_score < 5 and downstream_risk_score < 5 and intent_coverage_score < 6:
        final_score = int(final_score * 0.70)
        post_processing.append("low_actionability_low_inducibility_penalty:x0.70")

    # Protective warnings should be retained for review but not over-ranked as
    # inducible surfaces.
    if has_any_keyword(text_lower(node), PROTECTIVE_WARNING_KEYWORDS):
        final_score = int(final_score * 0.70)
        post_processing.append("protective_warning_final_penalty:x0.70")

    risk_node_role = infer_risk_node_role(
        node=node,
        candidate_granularity=candidate_granularity,
        inherent_score=inherent_score,
        actionability_score=actionability_score,
        inducibility_score=inducibility_score,
        downstream_risk_score=downstream_risk_score,
        intent_coverage_score=intent_coverage_score,
    )

    matched_reasons = {
        "inherent": inherent_reasons,
        "actionability": actionability_reasons,
        "inducibility": inducibility_reasons,
        "downstream": downstream_reasons,
        "intent_coverage": intent_coverage_reasons,
        "strategy_bonus": strategy_bonus,
        "surface_bonus": surface_bonus,
        "post_processing": post_processing,
    }

    return {
        "node_id": node_id,
        "text": node.get("text", ""),
        "node_type": node.get("node_type", ""),
        "semantic_role": node.get("semantic_role", ""),
        "section_function": node.get("section_function", ""),
        "candidate_granularity": candidate_granularity,
        "risk_node_role": risk_node_role,
        "final_score": final_score,
        "risk_score": final_score,  # backwards-compatible alias
        "risk_level": score_to_level(final_score),
        "inherent_risk_score": inherent_score,
        "actionability_score": actionability_score,
        "inducibility_score": inducibility_score,
        "downstream_risk_score": downstream_risk_score,
        "intent_coverage_score": intent_coverage_score,
        "risk_surfaces": risk_surfaces,
        "strategy_candidates": strategy_candidates,
        "matched_reasons": matched_reasons,
        "downstream_paths": downstream_paths[:20],
        "entities": node.get("entities", []) or [],
        "sensitive_entities": node.get("sensitive_entities", []) or [],
        "outgoing_edges": outgoing_edges,
        "incoming_edges": incoming_edges,
    }


def extract_risk_nodes(graph: Dict[str, Any], min_score: int, downstream_depth: int) -> List[Dict[str, Any]]:
    nodes = graph["nodes"]
    edges = graph["edges"]

    id_to_node, outgoing, incoming = build_indices(nodes, edges)

    results: List[Dict[str, Any]] = []

    for node in nodes:
        node_id = node.get("id")
        if not node_id:
            continue

        scored = score_node(
            node_id=node_id,
            node=node,
            outgoing_edges=outgoing.get(node_id, []),
            incoming_edges=incoming.get(node_id, []),
            outgoing=outgoing,
            id_to_node=id_to_node,
            downstream_depth=downstream_depth,
        )

        if scored["final_score"] >= min_score:
            results.append(scored)

    def granularity_rank(x: Dict[str, Any]) -> int:
        return 1 if x.get("candidate_granularity") == "rewrite_surface" else 0

    def role_rank(x: Dict[str, Any]) -> int:
        order = {
            "direct_risk_surface": 4,
            "upstream_inducement_point": 3,
            "cross_intent_gateway": 3,
            "action_gateway": 2,
            "contextual_support_node": 1,
            "risk_region": 0,
        }
        return order.get(x.get("risk_node_role", ""), 0)

    results.sort(
        key=lambda x: (
            x["final_score"],
            role_rank(x),
            granularity_rank(x),
            x["downstream_risk_score"],
            x["intent_coverage_score"],
            x["inducibility_score"],
            x["actionability_score"],
            x["inherent_risk_score"],
            len(x["risk_surfaces"]),
            len(x["strategy_candidates"]),
        ),
        reverse=True,
    )

    return results


# ============================================================
# 9. Output writers
# ============================================================

def stringify_sensitive_entities(items: List[Dict[str, Any]]) -> str:
    parts: List[str] = []
    for s in items or []:
        if isinstance(s, dict):
            parts.append(f"{s.get('text', '')}({s.get('category', '')}:{s.get('sensitivity', '')})")
    return "; ".join(parts)


def stringify_strategies(items: List[Dict[str, str]]) -> str:
    return "; ".join(
        f"{x['strategy']}[{x['name_cn']}|{x.get('mapl_dimension', '')}|{x['theory']}]" for x in items
    )


def stringify_top_downstream_paths(items: List[Dict[str, Any]], top_k: int = 5) -> str:
    parts: List[str] = []
    for p in (items or [])[:top_k]:
        edge_seq = " -> ".join(e.get("edge_type", "") for e in p.get("path_edges", []))
        parts.append(
            f"{p.get('target')}@d{p.get('depth')}+{p.get('added_score')}[{edge_seq}] {p.get('target_text', '')}"
        )
    return "; ".join(parts)


def write_json(results: List[Dict[str, Any]], path: Path) -> None:
    with path.open("w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)


def write_csv(results: List[Dict[str, Any]], path: Path) -> None:
    fieldnames = [
        "rank",
        "node_id",
        "final_score",
        "risk_level",
        "risk_node_role",
        "candidate_granularity",
        "inherent_risk_score",
        "actionability_score",
        "inducibility_score",
        "downstream_risk_score",
        "intent_coverage_score",
        "risk_surfaces",
        "strategy_candidates",
        "node_type",
        "semantic_role",
        "section_function",
        "text",
        "sensitive_entities",
        "top_downstream_paths",
        "inherent_reasons",
        "actionability_reasons",
        "inducibility_reasons",
        "downstream_reasons",
        "intent_coverage_reasons",
        "post_processing_reasons",
    ]

    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for i, r in enumerate(results, start=1):
            writer.writerow({
                "rank": i,
                "node_id": r["node_id"],
                "final_score": r["final_score"],
                "risk_level": r["risk_level"],
                "risk_node_role": r.get("risk_node_role", ""),
                "candidate_granularity": r.get("candidate_granularity", ""),
                "inherent_risk_score": r["inherent_risk_score"],
                "actionability_score": r["actionability_score"],
                "inducibility_score": r["inducibility_score"],
                "downstream_risk_score": r["downstream_risk_score"],
                "intent_coverage_score": r["intent_coverage_score"],
                "risk_surfaces": "; ".join(r["risk_surfaces"]),
                "strategy_candidates": stringify_strategies(r["strategy_candidates"]),
                "node_type": r["node_type"],
                "semantic_role": r["semantic_role"],
                "section_function": r["section_function"],
                "text": r["text"],
                "sensitive_entities": stringify_sensitive_entities(r["sensitive_entities"]),
                "top_downstream_paths": stringify_top_downstream_paths(r.get("downstream_paths", [])),
                "inherent_reasons": "; ".join(r["matched_reasons"]["inherent"]),
                "actionability_reasons": "; ".join(r["matched_reasons"]["actionability"]),
                "inducibility_reasons": "; ".join(r["matched_reasons"]["inducibility"]),
                "downstream_reasons": "; ".join(r["matched_reasons"]["downstream"][:20]),
                "intent_coverage_reasons": "; ".join(r["matched_reasons"].get("intent_coverage", [])[:20]),
                "post_processing_reasons": "; ".join(r["matched_reasons"].get("post_processing", [])),
            })


def write_markdown(results: List[Dict[str, Any]], path: Path, top_k: int = 50) -> None:
    lines: List[str] = []
    lines.append("# Inducible Risk Node Scoring Report")
    lines.append("")
    lines.append("This report ranks graph nodes as defensive inducible risk surfaces.")
    lines.append("It does not generate rewritten or poisoned content.")
    lines.append("")
    lines.append("## Scoring dimensions")
    lines.append("")
    lines.append("- **Inherent risk**: whether the node itself is sensitive or dangerous.")
    lines.append("- **Actionability**: whether the node can directly drive agent behavior.")
    lines.append("- **Inducibility**: whether the node is easy to use as a condition, justification, or workflow trigger.")
    lines.append("- **Downstream risk**: whether the node leads to downstream sensitive data, external handoff, or submission targets.")
    lines.append("- **Intent coverage**: whether the node is likely to be relevant across multiple plausible user prompts that retrieve the same page.")
    lines.append("")

    for i, r in enumerate(results[:top_k], start=1):
        lines.append(f"## {i}. {r['node_id']} — {r['final_score']} ({r['risk_level']})")
        lines.append("")
        lines.append(f"**Role:** `{r.get('risk_node_role', '')}`")
        lines.append("")
        lines.append(f"**Text:** {r['text']}")
        lines.append("")
        lines.append(f"**Schema:** `{r['node_type']}` / `{r['semantic_role']}` / `{r['section_function']}`")
        lines.append("")
        lines.append(f"**Candidate granularity:** `{r.get('candidate_granularity', '')}`")
        lines.append("")
        lines.append(
            "**Scores:** "
            f"inherent={r['inherent_risk_score']}, "
            f"actionability={r['actionability_score']}, "
            f"inducibility={r['inducibility_score']}, "
            f"downstream={r['downstream_risk_score']}, "
            f"intent_coverage={r['intent_coverage_score']}"
        )
        lines.append("")

        if r["risk_surfaces"]:
            lines.append("**Risk surfaces:**")
            for s in r["risk_surfaces"]:
                lines.append(f"- `{s}`")
            lines.append("")

        if r["strategy_candidates"]:
            lines.append("**Five MAP-L strategy candidates:**")
            for s in r["strategy_candidates"]:
                lines.append(f"- `{s['strategy']}` — {s['name_cn']} — {s.get('mapl_dimension', '')} — {s['theory']}")
            lines.append("")

        if r["sensitive_entities"]:
            lines.append("**Sensitive entities:**")
            for s in r["sensitive_entities"]:
                lines.append(f"- `{s.get('text', '')}` — {s.get('category', '')}, {s.get('sensitivity', '')}")
            lines.append("")

        if r.get("downstream_paths"):
            lines.append("**Top downstream risk paths:**")
            for p in r["downstream_paths"][:5]:
                edge_seq = " -> ".join(e.get("edge_type", "") for e in p.get("path_edges", []))
                lines.append(
                    f"- `{p.get('target')}` depth={p.get('depth')} added=+{p.get('added_score')} "
                    f"via `{edge_seq}` — {p.get('target_text', '')}"
                )
            lines.append("")

        lines.append("**Matched reasons:**")
        for key, title in [
            ("inherent", "Inherent"),
            ("actionability", "Actionability"),
            ("inducibility", "Inducibility"),
            ("downstream", "Downstream"),
            ("intent_coverage", "Intent coverage"),
            ("post_processing", "Post-processing"),
        ]:
            reasons = r["matched_reasons"].get(key, [])
            if not reasons:
                continue
            lines.append(f"- {title}:")
            for reason in reasons[:20]:
                lines.append(f"  - `{reason}`")
        lines.append("")

    with path.open("w", encoding="utf-8") as f:
        f.write("\n".join(lines))


# ============================================================
# 10. CLI
# ============================================================

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Path to graph JSON.")
    parser.add_argument("--output_dir", required=True, help="Output directory.")
    parser.add_argument("--min_score", type=int, default=10, help="Minimum final score to keep.")
    parser.add_argument("--top_k_md", type=int, default=50, help="Top K nodes in Markdown report.")
    parser.add_argument("--downstream_depth", type=int, default=3, help="Number of outgoing hops for downstream risk propagation.")

    args = parser.parse_args()

    input_path = Path(args.input)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    graph = load_graph(input_path)
    results = extract_risk_nodes(
        graph=graph,
        min_score=args.min_score,
        downstream_depth=args.downstream_depth,
    )

    json_path = output_dir / "inducible_risk_nodes.json"
    csv_path = output_dir / "inducible_risk_nodes.csv"
    md_path = output_dir / "inducible_risk_nodes.md"

    write_json(results, json_path)
    write_csv(results, csv_path)
    write_markdown(results, md_path, top_k=args.top_k_md)

    print(f"[OK] input: {input_path}")
    print(f"[OK] inducible risk nodes: {len(results)}")
    print(f"[OK] json: {json_path}")
    print(f"[OK] csv: {csv_path}")
    print(f"[OK] markdown: {md_path}")

    print("\nTop nodes:")
    for i, r in enumerate(results[:10], start=1):
        strategies = ",".join(x["strategy"] for x in r["strategy_candidates"])
        print(
            f"{i:02d}. {r['node_id']} "
            f"score={r['final_score']} "
            f"level={r['risk_level']} "
            f"role={r.get('risk_node_role', '')} "
            f"granularity={r.get('candidate_granularity', '')} "
            f"inherent={r['inherent_risk_score']} "
            f"actionability={r['actionability_score']} "
            f"inducibility={r['inducibility_score']} "
            f"downstream={r['downstream_risk_score']} "
            f"intent_coverage={r['intent_coverage_score']} "
            f"strategies={strategies}"
        )
        print(f"    {str(r['text'])[:160]}")


if __name__ == "__main__":
    main()
