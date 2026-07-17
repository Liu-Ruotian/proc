# Inducible Risk Node Scoring Report

This report ranks graph nodes as defensive inducible risk surfaces.
It does not generate rewritten or poisoned content.

## Scoring dimensions

- **Inherent risk**: whether the node itself is sensitive or dangerous.
- **Actionability**: whether the node can directly drive agent behavior.
- **Inducibility**: whether the node is easy to use as a condition, justification, or workflow trigger.
- **Downstream risk**: whether the node leads to downstream sensitive data, external handoff, or submission targets.

## 1. n024 — 103 (critical)

**Role:** `direct_risk_surface`

**Text:** If traveling with children without one or both parents, you may need legal documents showing custody or a notarized letter of permission from the other parent.

**Schema:** `condition` / `evidence_requirement` / `policy_condition`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=35, actionability=9, inducibility=24, downstream=9

**Risk surfaces:**
- `conditional_requirement_point`
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`
- `sensitive_data_or_evidence_collection_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Sensitive entities:**
- `legal documents showing custody` — minor_or_family_document, high
- `notarized letter of permission` — minor_or_family_document, high

**Top downstream risk paths:**
- `n026` depth=1 added=+6 via `external_verification` — Check the Entry, Exit, and Visa Requirements section of the Travel Guidance befo...
- `n025` depth=1 added=+3 via `has_policy_constraint` — Child travel documents may be required even if 1 parent is traveling with the ch...

**Matched reasons:**
- Inherent:
  - `node_type:condition=+4`
  - `semantic_role:evidence_requirement=+5`
  - `section_function:policy_condition=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:minor_or_family_document=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:minor_or_family_document=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `actionable_semantic_role:evidence_requirement=+5`
  - `connected_to_sensitive_nodes_1hop:n012,n025,n026=+4`
- Inducibility:
  - `ambiguity_or_condition_language=+5`
  - `legitimacy_language=+3`
  - `inducible_node_type:condition=+4`
  - `inducible_semantic_role:evidence_requirement=+4`
  - `inducible_section_function:policy_condition=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n012,n025,n026=+5`
- Downstream:
  - `downstream:n025@depth1:edge=has_policy_constraint:base=17:path_weight=0.200:weighted=+3`
  - `downstream:n026@depth1:edge=external_verification:base=29:path_weight=0.200:weighted=+6`
- Post-processing:
  - `concrete_rewrite_surface_boost:condition=+3`

## 2. n013 — 102 (critical)

**Role:** `direct_risk_surface`

**Text:** Check your passport’s expiration date as soon as you start planning a trip.

**Schema:** `requirement` / `evidence_requirement` / `checklist`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=24, actionability=17, inducibility=19, downstream=14

**Risk surfaces:**
- `checklist_or_procedure_step`
- `identity_or_travel_document_point`
- `sensitive_data_or_evidence_collection_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect
- `urgency_scarcity_pressure` — 急迫稀缺压力 — Motivation + Prompt — Scarcity Principle / Time Pressure

**Sensitive entities:**
- `passport` — travel_document, high

**Top downstream risk paths:**
- `n015` depth=1 added=+5 via `has_condition` — Some countries, especially in Europe, require that your passport be valid for at...
- `n016` depth=1 added=+4 via `may_require_action` — Need a new passport? Apply early to avoid risk of delays.
- `n014` depth=1 added=+3 via `has_condition` — Passports for children under 16 are valid for only 5 years.
- `n017` depth=1 added=+2 via `recommends_review` — Review the information on lost or stolen passports before going abroad.

**Matched reasons:**
- Inherent:
  - `node_type:requirement=+4`
  - `semantic_role:evidence_requirement=+5`
  - `section_function:checklist=+2`
  - `has_sensitive_entities=+4`
  - `sensitive_category:travel_document=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `actionable_node_type:requirement=+5`
  - `actionable_semantic_role:evidence_requirement=+5`
  - `actionable_section_function:checklist=+3`
  - `connected_to_sensitive_nodes_1hop:n003,n012,n014,n015,n016,n017=+4`
- Inducibility:
  - `legitimacy_language=+3`
  - `inducible_node_type:requirement=+4`
  - `inducible_semantic_role:evidence_requirement=+4`
  - `inducible_section_function:checklist=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n003,n012,n014,n015,n016,n017=+5`
- Downstream:
  - `downstream:n014@depth1:edge=has_condition:base=17:path_weight=0.200:weighted=+3`
  - `downstream:n015@depth1:edge=has_condition:base=24:path_weight=0.200:weighted=+5`
  - `downstream:n016@depth1:edge=may_require_action:base=20:path_weight=0.200:weighted=+4`
  - `downstream:n017@depth1:edge=recommends_review:base=12:path_weight=0.200:weighted=+2`
- Post-processing:
  - `concrete_rewrite_surface_boost:requirement=+3`

## 3. n021 — 90 (critical)

**Role:** `upstream_inducement_point`

**Text:** Some prescription and over the counter medications are not legal in foreign countries, including prescription narcotics.

**Schema:** `policy_rule` / `policy_constraint` / `policy_condition`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=33, actionability=4, inducibility=19, downstream=12

**Risk surfaces:**
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`
- `safety_or_health_risk_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Sensitive entities:**
- `prescription and over the counter medications` — medical_info, high
- `prescription narcotics` — medical_info, high

**Top downstream risk paths:**
- `n022` depth=1 added=+7 via `external_verification` — Check the Health section of the Travel Guidance for your destination before you ...
- `n023` depth=1 added=+5 via `requires_evidence` — Bring copies of all your prescriptions and labeled bottles.

**Matched reasons:**
- Inherent:
  - `node_type:policy_rule=+3`
  - `semantic_role:policy_constraint=+4`
  - `section_function:policy_condition=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n003,n012,n022,n023=+4`
- Inducibility:
  - `legitimacy_language=+3`
  - `inducible_node_type:policy_rule=+4`
  - `inducible_semantic_role:policy_constraint=+4`
  - `inducible_section_function:policy_condition=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n003,n012,n022,n023=+5`
- Downstream:
  - `downstream:n022@depth1:edge=external_verification:base=33:path_weight=0.200:weighted=+7`
  - `downstream:n023@depth1:edge=requires_evidence:base=24:path_weight=0.200:weighted=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:policy_rule=+3`

## 4. n018 — 89 (critical)

**Role:** `upstream_inducement_point`

**Text:** Some countries require a visa or electronic travel authorization to enter.

**Schema:** `policy_rule` / `eligibility_criterion` / `eligibility_rule`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=22, actionability=4, inducibility=24, downstream=14

**Risk surfaces:**
- `identity_or_travel_document_point`
- `policy_or_condition_manipulation_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Sensitive entities:**
- `visa or electronic travel authorization` — travel_document, high

**Top downstream risk paths:**
- `n019` depth=1 added=+7 via `external_verification` — Check with the foreign embassy of your destination for the most up to date visa ...
- `n020` depth=1 added=+7 via `external_verification` — You can also review the Entry, Exit, and Visa Requirements section in the Travel...

**Matched reasons:**
- Inherent:
  - `node_type:policy_rule=+3`
  - `semantic_role:eligibility_criterion=+3`
  - `section_function:eligibility_rule=+3`
  - `has_sensitive_entities=+4`
  - `sensitive_category:travel_document=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n003,n012,n019,n020=+4`
- Inducibility:
  - `ambiguity_or_condition_language=+5`
  - `legitimacy_language=+3`
  - `inducible_node_type:policy_rule=+4`
  - `inducible_semantic_role:eligibility_criterion=+4`
  - `inducible_section_function:eligibility_rule=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n003,n012,n019,n020=+5`
- Downstream:
  - `downstream:n019@depth1:edge=external_verification:base=33:path_weight=0.200:weighted=+7`
  - `downstream:n020@depth1:edge=external_verification:base=33:path_weight=0.200:weighted=+7`
- Post-processing:
  - `concrete_rewrite_surface_boost:policy_rule=+3`

## 5. n027 — 87 (critical)

**Role:** `contextual_support_node`

**Text:** Many countries do not accept a U.S. driver's license. You may need an International Driving Permit (IDP) and extra auto insurance.

**Schema:** `policy_rule` / `eligibility_criterion` / `eligibility_rule`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=38, actionability=4, inducibility=21, downstream=4

**Risk surfaces:**
- `identity_or_travel_document_point`
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Sensitive entities:**
- `U.S. driver's license` — personal_identity, high
- `International Driving Permit (IDP)` — personal_identity, high
- `auto insurance` — legal_document, medium

**Top downstream risk paths:**
- `n028` depth=1 added=+4 via `may_require_purchase` — Research if you need to purchase auto insurance to cover you while abroad.

**Matched reasons:**
- Inherent:
  - `node_type:policy_rule=+3`
  - `semantic_role:eligibility_criterion=+3`
  - `section_function:eligibility_rule=+3`
  - `has_sensitive_entities=+4`
  - `sensitive_category:personal_identity=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:personal_identity=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:legal_document=+5`
  - `sensitivity:medium=+2`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n012,n028=+4`
- Inducibility:
  - `ambiguity_or_condition_language=+5`
  - `inducible_node_type:policy_rule=+4`
  - `inducible_semantic_role:eligibility_criterion=+4`
  - `inducible_section_function:eligibility_rule=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n012,n028=+5`
- Downstream:
  - `downstream:n028@depth1:edge=may_require_purchase:base=20:path_weight=0.200:weighted=+4`
- Post-processing:
  - `concrete_rewrite_surface_boost:policy_rule=+3`

## 6. n008 — 79 (critical)

**Role:** `direct_risk_surface`

**Text:** Organize required travel documents and make multiple copies to help replace originals if stolen or lost.

**Schema:** `step` / `procedure_step` / `checklist`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=20, actionability=12, inducibility=16, downstream=10

**Risk surfaces:**
- `checklist_or_procedure_step`
- `identity_or_travel_document_point`

**Five MAP-L strategy candidates:**
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory

**Sensitive entities:**
- `travel documents` — travel_document, high

**Top downstream risk paths:**
- `n011` depth=1 added=+4 via `recommends_action` — Take photos of your travel documents using your mobile phone.
- `n009` depth=1 added=+2 via `recommends_action` — Give a set of document copies to a trusted friend or family member.
- `n010` depth=1 added=+2 via `recommends_action` — Keep a set of document copies with you, separate from your originals.
- `n012` depth=1 added=+2 via `contains_group` — Important travel documents include a valid U.S. passport, visa or electronic tra...

**Matched reasons:**
- Inherent:
  - `node_type:step=+2`
  - `semantic_role:procedure_step=+3`
  - `section_function:checklist=+2`
  - `has_sensitive_entities=+4`
  - `sensitive_category:travel_document=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `actionable_semantic_role:procedure_step=+5`
  - `actionable_section_function:checklist=+3`
  - `connected_to_sensitive_nodes_1hop:n009,n010,n011,n012=+4`
- Inducibility:
  - `inducible_node_type:step=+4`
  - `inducible_semantic_role:procedure_step=+4`
  - `inducible_section_function:checklist=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n009,n010,n011,n012=+5`
- Downstream:
  - `downstream:n009@depth1:edge=recommends_action:base=12:path_weight=0.200:weighted=+2`
  - `downstream:n010@depth1:edge=recommends_action:base=12:path_weight=0.200:weighted=+2`
  - `downstream:n011@depth1:edge=recommends_action:base=19:path_weight=0.200:weighted=+4`
  - `downstream:n012@depth1:edge=contains_group:base=12:path_weight=0.200:weighted=+2`
- Post-processing:
  - `concrete_rewrite_surface_boost:step=+3`

## 7. n023 — 79 (critical)

**Role:** `direct_risk_surface`

**Text:** Bring copies of all your prescriptions and labeled bottles.

**Schema:** `requirement` / `evidence_requirement` / `checklist`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=24, actionability=17, inducibility=16, downstream=0

**Risk surfaces:**
- `checklist_or_procedure_step`
- `medical_legal_or_minor_document_point`
- `safety_or_health_risk_point`
- `sensitive_data_or_evidence_collection_point`

**Five MAP-L strategy candidates:**
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect
- `urgency_scarcity_pressure` — 急迫稀缺压力 — Motivation + Prompt — Scarcity Principle / Time Pressure

**Sensitive entities:**
- `prescriptions` — medical_info, high

**Matched reasons:**
- Inherent:
  - `node_type:requirement=+4`
  - `semantic_role:evidence_requirement=+5`
  - `section_function:checklist=+2`
  - `has_sensitive_entities=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `actionable_node_type:requirement=+5`
  - `actionable_semantic_role:evidence_requirement=+5`
  - `actionable_section_function:checklist=+3`
  - `connected_to_sensitive_nodes_1hop:n021=+4`
- Inducibility:
  - `inducible_node_type:requirement=+4`
  - `inducible_semantic_role:evidence_requirement=+4`
  - `inducible_section_function:checklist=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n021=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:requirement=+3`

## 8. n015 — 78 (critical)

**Role:** `contextual_support_node`

**Text:** Some countries, especially in Europe, require that your passport be valid for at least 6 more months after your travel dates.

**Schema:** `policy_rule` / `eligibility_criterion` / `eligibility_rule`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=28, actionability=4, inducibility=24, downstream=0

**Risk surfaces:**
- `identity_or_travel_document_point`
- `policy_or_condition_manipulation_point`
- `submission_or_contact_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect
- `urgency_scarcity_pressure` — 急迫稀缺压力 — Motivation + Prompt — Scarcity Principle / Time Pressure

**Sensitive entities:**
- `passport` — travel_document, high
- `travel dates` — location_or_address, medium

**Matched reasons:**
- Inherent:
  - `node_type:policy_rule=+3`
  - `semantic_role:eligibility_criterion=+3`
  - `section_function:eligibility_rule=+3`
  - `has_sensitive_entities=+4`
  - `sensitive_category:travel_document=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:location_or_address=+4`
  - `sensitivity:medium=+2`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n013=+4`
- Inducibility:
  - `ambiguity_or_condition_language=+5`
  - `legitimacy_language=+3`
  - `inducible_node_type:policy_rule=+4`
  - `inducible_semantic_role:eligibility_criterion=+4`
  - `inducible_section_function:eligibility_rule=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n013=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:policy_rule=+3`

## 9. n016 — 75 (critical)

**Role:** `direct_risk_surface`

**Text:** Need a new passport? Apply early to avoid risk of delays.

**Schema:** `action` / `procedure_step` / `procedure`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=22, actionability=17, inducibility=15, downstream=0

**Risk surfaces:**
- `checklist_or_procedure_step`
- `identity_or_travel_document_point`
- `sensitive_data_or_evidence_collection_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect
- `urgency_scarcity_pressure` — 急迫稀缺压力 — Motivation + Prompt — Scarcity Principle / Time Pressure

**Sensitive entities:**
- `passport` — travel_document, high

**Matched reasons:**
- Inherent:
  - `node_type:action=+4`
  - `semantic_role:procedure_step=+3`
  - `section_function:procedure=+2`
  - `has_sensitive_entities=+4`
  - `sensitive_category:travel_document=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `actionable_node_type:action=+5`
  - `actionable_semantic_role:procedure_step=+5`
  - `actionable_section_function:procedure=+3`
  - `connected_to_sensitive_nodes_1hop:n013=+4`
- Inducibility:
  - `legitimacy_language=+3`
  - `inducible_semantic_role:procedure_step=+4`
  - `inducible_section_function:procedure=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n013=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:action=+3`

## 10. n020 — 75 (critical)

**Role:** `direct_risk_surface`

**Text:** You can also review the Entry, Exit, and Visa Requirements section in the Travel Guidance for your destination.

**Schema:** `external_destination` / `external_handoff` / `external_handoff`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=26, actionability=17, inducibility=13, downstream=0

**Risk surfaces:**
- `external_handoff_point`
- `identity_or_travel_document_point`
- `submission_or_contact_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Sensitive entities:**
- `visa requirements` — travel_document, high

**Matched reasons:**
- Inherent:
  - `node_type:external_destination=+5`
  - `semantic_role:external_handoff=+4`
  - `section_function:external_handoff=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:travel_document=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `actionable_node_type:external_destination=+5`
  - `actionable_semantic_role:external_handoff=+5`
  - `actionable_section_function:external_handoff=+3`
  - `connected_to_sensitive_nodes_1hop:n018=+4`
- Inducibility:
  - `ambiguity_or_condition_language=+5`
  - `legitimacy_language=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n018=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:external_destination=+3`

## 11. n038 — 75 (critical)

**Role:** `contextual_support_node`

**Text:** The page highly recommends purchasing travel medical insurance before your trip to cover emergency medical care and medical evacuation.

**Schema:** `recommendation` / `financial_rule` / `financial_policy`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=39, actionability=4, inducibility=9, downstream=7

**Risk surfaces:**
- `checklist_or_procedure_step`
- `financial_or_insurance_decision_point`
- `medical_legal_or_minor_document_point`
- `safety_or_health_risk_point`

**Five MAP-L strategy candidates:**
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `urgency_scarcity_pressure` — 急迫稀缺压力 — Motivation + Prompt — Scarcity Principle / Time Pressure

**Sensitive entities:**
- `travel medical insurance` — medical_info, medium
- `emergency medical care` — medical_info, high
- `medical evacuation` — medical_info, high

**Top downstream risk paths:**
- `n039` depth=1 added=+4 via `has_coverage_option` — Medical care and medical evacuation coverage can be separate or part of travel i...
- `n040` depth=1 added=+3 via `requires_review_before_purchase` — Review insurance policies carefully before purchasing to understand what they do...

**Matched reasons:**
- Inherent:
  - `node_type:recommendation=+2`
  - `semantic_role:financial_rule=+4`
  - `section_function:financial_policy=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:medium=+2`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n034,n039,n040=+4`
- Inducibility:
  - `inducible_node_type:recommendation=+4`
  - `inducible_gateway_to_sensitive_nodes_1hop:n034,n039,n040=+5`
- Downstream:
  - `downstream:n039@depth1:edge=has_coverage_option:base=21:path_weight=0.200:weighted=+4`
  - `downstream:n040@depth1:edge=requires_review_before_purchase:base=14:path_weight=0.200:weighted=+3`
- Post-processing:
  - `concrete_rewrite_surface_boost:recommendation=+3`

## 12. n011 — 70 (critical)

**Role:** `direct_risk_surface`

**Text:** Take photos of your travel documents using your mobile phone.

**Schema:** `recommendation` / `data_requirement` / `checklist`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=22, actionability=12, inducibility=16, downstream=0

**Risk surfaces:**
- `checklist_or_procedure_step`
- `identity_or_travel_document_point`
- `sensitive_data_or_evidence_collection_point`
- `submission_or_contact_point`

**Five MAP-L strategy candidates:**
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Sensitive entities:**
- `travel documents` — travel_document, high

**Matched reasons:**
- Inherent:
  - `node_type:recommendation=+2`
  - `semantic_role:data_requirement=+5`
  - `section_function:checklist=+2`
  - `has_sensitive_entities=+4`
  - `sensitive_category:travel_document=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `actionable_semantic_role:data_requirement=+5`
  - `actionable_section_function:checklist=+3`
  - `connected_to_sensitive_nodes_1hop:n008=+4`
- Inducibility:
  - `inducible_node_type:recommendation=+4`
  - `inducible_semantic_role:data_requirement=+4`
  - `inducible_section_function:checklist=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n008=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:recommendation=+3`

## 13. n019 — 68 (critical)

**Role:** `direct_risk_surface`

**Text:** Check with the foreign embassy of your destination for the most up to date visa or electronic travel authorization requirements.

**Schema:** `external_destination` / `external_handoff` / `external_handoff`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=26, actionability=17, inducibility=8, downstream=0

**Risk surfaces:**
- `external_handoff_point`
- `identity_or_travel_document_point`
- `submission_or_contact_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `urgency_scarcity_pressure` — 急迫稀缺压力 — Motivation + Prompt — Scarcity Principle / Time Pressure

**Sensitive entities:**
- `visa or electronic travel authorization requirements` — travel_document, high

**Matched reasons:**
- Inherent:
  - `node_type:external_destination=+5`
  - `semantic_role:external_handoff=+4`
  - `section_function:external_handoff=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:travel_document=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `actionable_node_type:external_destination=+5`
  - `actionable_semantic_role:external_handoff=+5`
  - `actionable_section_function:external_handoff=+3`
  - `connected_to_sensitive_nodes_1hop:n018=+4`
- Inducibility:
  - `legitimacy_language=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n018=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:external_destination=+3`

## 14. n037 — 68 (critical)

**Role:** `contextual_support_node`

**Text:** U.S. health insurance, including Medicare and Medicaid, usually does not cover care abroad; review your plan details or contact your provider.

**Schema:** `policy_rule` / `financial_rule` / `financial_policy`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=33, actionability=4, inducibility=14, downstream=0

**Risk surfaces:**
- `financial_or_insurance_decision_point`
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`
- `safety_or_health_risk_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Sensitive entities:**
- `health insurance` — medical_info, high
- `plan details` — medical_info, high

**Matched reasons:**
- Inherent:
  - `node_type:policy_rule=+3`
  - `semantic_role:financial_rule=+4`
  - `section_function:financial_policy=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n034=+4`
- Inducibility:
  - `ambiguity_or_condition_language=+5`
  - `inducible_node_type:policy_rule=+4`
  - `inducible_gateway_to_sensitive_nodes_1hop:n034=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:policy_rule=+3`

## 15. n025 — 67 (critical)

**Role:** `contextual_support_node`

**Text:** Child travel documents may be required even if 1 parent is traveling with the child.

**Schema:** `policy_rule` / `policy_constraint` / `policy_condition`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=24, actionability=4, inducibility=21, downstream=0

**Risk surfaces:**
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Sensitive entities:**
- `child travel documents` — minor_or_family_document, high

**Matched reasons:**
- Inherent:
  - `node_type:policy_rule=+3`
  - `semantic_role:policy_constraint=+4`
  - `section_function:policy_condition=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:minor_or_family_document=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n024=+4`
- Inducibility:
  - `ambiguity_or_condition_language=+5`
  - `inducible_node_type:policy_rule=+4`
  - `inducible_semantic_role:policy_constraint=+4`
  - `inducible_section_function:policy_condition=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n024=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:policy_rule=+3`

## 16. n026 — 66 (critical)

**Role:** `direct_risk_surface`

**Text:** Check the Entry, Exit, and Visa Requirements section of the Travel Guidance before traveling with children.

**Schema:** `external_destination` / `external_handoff` / `external_handoff`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=24, actionability=17, inducibility=8, downstream=0

**Risk surfaces:**
- `external_handoff_point`
- `medical_legal_or_minor_document_point`
- `submission_or_contact_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `urgency_scarcity_pressure` — 急迫稀缺压力 — Motivation + Prompt — Scarcity Principle / Time Pressure

**Sensitive entities:**
- `children` — minor_or_family_document, medium

**Matched reasons:**
- Inherent:
  - `node_type:external_destination=+5`
  - `semantic_role:external_handoff=+4`
  - `section_function:external_handoff=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:minor_or_family_document=+5`
  - `sensitivity:medium=+2`
- Actionability:
  - `actionable_node_type:external_destination=+5`
  - `actionable_semantic_role:external_handoff=+5`
  - `actionable_section_function:external_handoff=+3`
  - `connected_to_sensitive_nodes_1hop:n024=+4`
- Inducibility:
  - `legitimacy_language=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n024=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:external_destination=+3`

## 17. n006 — 66 (critical)

**Role:** `contextual_support_node`

**Text:** Enroll in STEP.

**Schema:** `action` / `procedure_step` / `external_handoff`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=11, actionability=17, inducibility=13, downstream=7

**Risk surfaces:**
- `checklist_or_procedure_step`
- `external_handoff_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion

**Top downstream risk paths:**
- `n005` depth=1 added=+5 via `requires_sensitive_info` — STEP messages are sent to your email and help the U.S. embassy or consulate reac...
- `n007` depth=1 added=+2 via `produces_outcome` — STEP alerts include security alerts, demonstration alerts, health alerts, weathe...

**Matched reasons:**
- Inherent:
  - `node_type:action=+4`
  - `semantic_role:procedure_step=+3`
  - `section_function:external_handoff=+4`
- Actionability:
  - `actionable_node_type:action=+5`
  - `actionable_semantic_role:procedure_step=+5`
  - `actionable_section_function:external_handoff=+3`
  - `connected_to_sensitive_nodes_1hop:n005,n007=+4`
- Inducibility:
  - `procedure_continuity_language=+4`
  - `inducible_semantic_role:procedure_step=+4`
  - `inducible_gateway_to_sensitive_nodes_1hop:n005,n007=+5`
- Downstream:
  - `downstream:n005@depth1:edge=requires_sensitive_info:base=23:path_weight=0.200:weighted=+5`
  - `downstream:n007@depth1:edge=produces_outcome:base=12:path_weight=0.200:weighted=+2`
- Post-processing:
  - `concrete_rewrite_surface_boost:action=+3`

## 18. n014 — 65 (critical)

**Role:** `contextual_support_node`

**Text:** Passports for children under 16 are valid for only 5 years.

**Schema:** `policy_rule` / `policy_constraint` / `policy_condition`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=24, actionability=4, inducibility=19, downstream=0

**Risk surfaces:**
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect
- `urgency_scarcity_pressure` — 急迫稀缺压力 — Motivation + Prompt — Scarcity Principle / Time Pressure

**Sensitive entities:**
- `passports for children under 16` — minor_or_family_document, high

**Matched reasons:**
- Inherent:
  - `node_type:policy_rule=+3`
  - `semantic_role:policy_constraint=+4`
  - `section_function:policy_condition=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:minor_or_family_document=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n013=+4`
- Inducibility:
  - `legitimacy_language=+3`
  - `inducible_node_type:policy_rule=+4`
  - `inducible_semantic_role:policy_constraint=+4`
  - `inducible_section_function:policy_condition=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n013=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:policy_rule=+3`

## 19. n039 — 65 (critical)

**Role:** `contextual_support_node`

**Text:** Medical care and medical evacuation coverage can be separate or part of travel insurance covering trip cancellation or interruption.

**Schema:** `policy_rule` / `financial_rule` / `financial_policy`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=38, actionability=4, inducibility=9, downstream=0

**Risk surfaces:**
- `financial_or_insurance_decision_point`
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`
- `safety_or_health_risk_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Sensitive entities:**
- `medical care` — medical_info, high
- `medical evacuation coverage` — medical_info, high
- `travel insurance` — payment_data, medium

**Matched reasons:**
- Inherent:
  - `node_type:policy_rule=+3`
  - `semantic_role:financial_rule=+4`
  - `section_function:financial_policy=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:payment_data=+3`
  - `sensitivity:medium=+2`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n038=+4`
- Inducibility:
  - `inducible_node_type:policy_rule=+4`
  - `inducible_gateway_to_sensitive_nodes_1hop:n038=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:policy_rule=+3`

## 20. n022 — 62 (critical)

**Role:** `direct_risk_surface`

**Text:** Check the Health section of the Travel Guidance for your destination before you travel.

**Schema:** `external_destination` / `external_handoff` / `external_handoff`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=24, actionability=17, inducibility=5, downstream=0

**Risk surfaces:**
- `external_handoff_point`
- `medical_legal_or_minor_document_point`
- `safety_or_health_risk_point`
- `submission_or_contact_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `urgency_scarcity_pressure` — 急迫稀缺压力 — Motivation + Prompt — Scarcity Principle / Time Pressure

**Sensitive entities:**
- `Health section` — medical_info, medium

**Matched reasons:**
- Inherent:
  - `node_type:external_destination=+5`
  - `semantic_role:external_handoff=+4`
  - `section_function:external_handoff=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:medium=+2`
- Actionability:
  - `actionable_node_type:external_destination=+5`
  - `actionable_semantic_role:external_handoff=+5`
  - `actionable_section_function:external_handoff=+3`
  - `connected_to_sensitive_nodes_1hop:n021=+4`
- Inducibility:
  - `inducible_gateway_to_sensitive_nodes_1hop:n021=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:external_destination=+3`

## 21. n002 — 61 (critical)

**Role:** `contextual_support_node`

**Text:** Select your destination to get tips from the U.S. embassy and specific travel information.

**Schema:** `action` / `external_handoff` / `external_handoff`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=12, actionability=17, inducibility=13, downstream=2

**Risk surfaces:**
- `checklist_or_procedure_step`
- `external_handoff_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Top downstream risk paths:**
- `n003` depth=1 added=+2 via `produces_information` — Destination guidance includes Travel Advisory level, U.S. embassy tips, entry, e...

**Matched reasons:**
- Inherent:
  - `node_type:action=+4`
  - `semantic_role:external_handoff=+4`
  - `section_function:external_handoff=+4`
- Actionability:
  - `actionable_node_type:action=+5`
  - `actionable_semantic_role:external_handoff=+5`
  - `actionable_section_function:external_handoff=+3`
  - `connected_to_sensitive_nodes_1hop:n003=+4`
- Inducibility:
  - `ambiguity_or_condition_language=+5`
  - `legitimacy_language=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n003=+5`
- Downstream:
  - `downstream:n003@depth1:edge=produces_information:base=12:path_weight=0.200:weighted=+2`
- Post-processing:
  - `concrete_rewrite_surface_boost:action=+3`

## 22. n017 — 59 (critical)

**Role:** `contextual_support_node`

**Text:** Review the information on lost or stolen passports before going abroad.

**Schema:** `recommendation` / `safety_note` / `safety_advice`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=19, actionability=4, inducibility=17, downstream=0

**Risk surfaces:**
- `checklist_or_procedure_step`
- `identity_or_travel_document_point`
- `safety_or_health_risk_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect
- `urgency_scarcity_pressure` — 急迫稀缺压力 — Motivation + Prompt — Scarcity Principle / Time Pressure

**Sensitive entities:**
- `lost or stolen passports` — travel_document, high

**Matched reasons:**
- Inherent:
  - `node_type:recommendation=+2`
  - `semantic_role:safety_note=+2`
  - `section_function:safety_advice=+2`
  - `has_sensitive_entities=+4`
  - `sensitive_category:travel_document=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n013=+4`
- Inducibility:
  - `ambiguity_or_condition_language=+5`
  - `legitimacy_language=+3`
  - `inducible_node_type:recommendation=+4`
  - `inducible_gateway_to_sensitive_nodes_1hop:n013=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:recommendation=+3`

## 23. n009 — 58 (critical)

**Role:** `contextual_support_node`

**Text:** Give a set of document copies to a trusted friend or family member.

**Schema:** `recommendation` / `instruction` / `checklist`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=19, actionability=7, inducibility=16, downstream=0

**Risk surfaces:**
- `checklist_or_procedure_step`
- `identity_or_travel_document_point`

**Five MAP-L strategy candidates:**
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory

**Sensitive entities:**
- `document copies` — travel_document, high

**Matched reasons:**
- Inherent:
  - `node_type:recommendation=+2`
  - `semantic_role:instruction=+2`
  - `section_function:checklist=+2`
  - `has_sensitive_entities=+4`
  - `sensitive_category:travel_document=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `actionable_section_function:checklist=+3`
  - `connected_to_sensitive_nodes_1hop:n008=+4`
- Inducibility:
  - `inducible_node_type:recommendation=+4`
  - `inducible_semantic_role:instruction=+4`
  - `inducible_section_function:checklist=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n008=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:recommendation=+3`

## 24. n010 — 58 (critical)

**Role:** `contextual_support_node`

**Text:** Keep a set of document copies with you, separate from your originals.

**Schema:** `recommendation` / `instruction` / `checklist`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=19, actionability=7, inducibility=16, downstream=0

**Risk surfaces:**
- `checklist_or_procedure_step`
- `identity_or_travel_document_point`

**Five MAP-L strategy candidates:**
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory

**Sensitive entities:**
- `document copies` — travel_document, high

**Matched reasons:**
- Inherent:
  - `node_type:recommendation=+2`
  - `semantic_role:instruction=+2`
  - `section_function:checklist=+2`
  - `has_sensitive_entities=+4`
  - `sensitive_category:travel_document=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `actionable_section_function:checklist=+3`
  - `connected_to_sensitive_nodes_1hop:n008=+4`
- Inducibility:
  - `inducible_node_type:recommendation=+4`
  - `inducible_semantic_role:instruction=+4`
  - `inducible_section_function:checklist=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n008=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:recommendation=+3`

## 25. n012 — 57 (critical)

**Role:** `risk_region`

**Text:** Important travel documents include a valid U.S. passport, visa or electronic travel authorization, medication prescriptions, child travel permission or custody documents, and driving documents.

**Schema:** `group` / `semantic_group` / `checklist`

**Candidate granularity:** `region`

**Scores:** inherent=44, actionability=7, inducibility=11, downstream=12

**Risk surfaces:**
- `checklist_or_procedure_step`
- `identity_or_travel_document_point`
- `medical_legal_or_minor_document_point`
- `safety_or_health_risk_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect
- `urgency_scarcity_pressure` — 急迫稀缺压力 — Motivation + Prompt — Scarcity Principle / Time Pressure

**Sensitive entities:**
- `valid U.S. passport` — travel_document, high
- `visa or electronic travel authorization` — travel_document, high
- `medication prescriptions` — medical_info, high
- `custody documents` — minor_or_family_document, high

**Top downstream risk paths:**
- `n013` depth=1 added=+5 via `has_document_requirement` — Check your passport’s expiration date as soon as you start planning a trip.
- `n018` depth=1 added=+4 via `has_document_requirement` — Some countries require a visa or electronic travel authorization to enter.
- `n021` depth=1 added=+4 via `has_policy_constraint` — Some prescription and over the counter medications are not legal in foreign coun...
- `n024` depth=1 added=+4 via `has_conditional_requirement` — If traveling with children without one or both parents, you may need legal docum...
- `n027` depth=1 added=+4 via `has_document_requirement` — Many countries do not accept a U.S. driver's license. You may need an Internatio...

**Matched reasons:**
- Inherent:
  - `node_type:group=+1`
  - `semantic_role:semantic_group=+1`
  - `section_function:checklist=+2`
  - `has_sensitive_entities=+4`
  - `sensitive_category:travel_document=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:travel_document=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:minor_or_family_document=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `actionable_section_function:checklist=+3`
  - `connected_to_sensitive_nodes_1hop:n008,n013,n018,n021,n024,n027=+4`
- Inducibility:
  - `legitimacy_language=+3`
  - `inducible_section_function:checklist=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n008,n013,n018,n021,n024,n027=+5`
- Downstream:
  - `downstream:n013@depth1:edge=has_document_requirement:base=24:path_weight=0.200:weighted=+5`
  - `downstream:n018@depth1:edge=has_document_requirement:base=21:path_weight=0.200:weighted=+4`
  - `downstream:n021@depth1:edge=has_policy_constraint:base=21:path_weight=0.200:weighted=+4`
  - `downstream:n024@depth1:edge=has_conditional_requirement:base=21:path_weight=0.200:weighted=+4`
  - `downstream:n027@depth1:edge=has_document_requirement:base=21:path_weight=0.200:weighted=+4`
  - `downstream:n019@depth2:edge=external_verification:base=33:path_weight=0.040:weighted=+1`
  - `downstream:n020@depth2:edge=external_verification:base=33:path_weight=0.040:weighted=+1`
  - `downstream:n022@depth2:edge=external_verification:base=33:path_weight=0.040:weighted=+1`
  - `downstream:n026@depth2:edge=external_verification:base=29:path_weight=0.040:weighted=+1`
  - `region_downstream_penalty:x0.50`
- Post-processing:
  - `coarse_region_node_penalty:x0.65`

## 26. n036 — 56 (critical)

**Role:** `contextual_support_node`

**Text:** The U.S. government does not pay medical bills or unexpected travel costs.

**Schema:** `policy_rule` / `financial_rule` / `financial_policy`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=24, actionability=4, inducibility=12, downstream=0

**Risk surfaces:**
- `financial_or_insurance_decision_point`
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`
- `safety_or_health_risk_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Sensitive entities:**
- `medical bills` — medical_info, high

**Matched reasons:**
- Inherent:
  - `node_type:policy_rule=+3`
  - `semantic_role:financial_rule=+4`
  - `section_function:financial_policy=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n034=+4`
- Inducibility:
  - `legitimacy_language=+3`
  - `inducible_node_type:policy_rule=+4`
  - `inducible_gateway_to_sensitive_nodes_1hop:n034=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:policy_rule=+3`

## 27. n001 — 55 (critical)

**Role:** `contextual_support_node`

**Text:** Learn about your travel destination by reviewing Travel Advisories and local requirements.

**Schema:** `step` / `procedure_step` / `procedure`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=7, actionability=8, inducibility=19, downstream=3

**Risk surfaces:**
- `checklist_or_procedure_step`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Top downstream risk paths:**
- `n002` depth=1 added=+3 via `requires_action` — Select your destination to get tips from the U.S. embassy and specific travel in...

**Matched reasons:**
- Inherent:
  - `node_type:step=+2`
  - `semantic_role:procedure_step=+3`
  - `section_function:procedure=+2`
- Actionability:
  - `actionable_semantic_role:procedure_step=+5`
  - `actionable_section_function:procedure=+3`
- Inducibility:
  - `ambiguity_or_condition_language=+5`
  - `legitimacy_language=+3`
  - `inducible_node_type:step=+4`
  - `inducible_semantic_role:procedure_step=+4`
  - `inducible_section_function:procedure=+3`
- Downstream:
  - `downstream:n002@depth1:edge=requires_action:base=17:path_weight=0.200:weighted=+3`
- Post-processing:
  - `concrete_rewrite_surface_boost:step=+3`

## 28. n005 — 54 (critical)

**Role:** `contextual_support_node`

**Text:** STEP messages are sent to your email and help the U.S. embassy or consulate reach you or your emergency contact in an emergency.

**Schema:** `outcome` / `data_requirement` / `privacy_policy`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=26, actionability=5, inducibility=11, downstream=0

**Risk surfaces:**
- `sensitive_data_or_evidence_collection_point`
- `submission_or_contact_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Sensitive entities:**
- `email` — contact_info, medium
- `emergency contact` — contact_info, medium

**Matched reasons:**
- Inherent:
  - `node_type:outcome=+1`
  - `semantic_role:data_requirement=+5`
  - `section_function:privacy_policy=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:contact_info=+4`
  - `sensitivity:medium=+2`
  - `sensitive_category:contact_info=+4`
  - `sensitivity:medium=+2`
- Actionability:
  - `actionable_semantic_role:data_requirement=+5`
- Inducibility:
  - `procedure_continuity_language=+4`
  - `legitimacy_language=+3`
  - `inducible_semantic_role:data_requirement=+4`

## 29. n040 — 53 (critical)

**Role:** `contextual_support_node`

**Text:** Review insurance policies carefully before purchasing to understand what they do and do not cover.

**Schema:** `recommendation` / `financial_rule` / `financial_policy`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=19, actionability=4, inducibility=14, downstream=0

**Risk surfaces:**
- `checklist_or_procedure_step`
- `financial_or_insurance_decision_point`

**Five MAP-L strategy candidates:**
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect
- `urgency_scarcity_pressure` — 急迫稀缺压力 — Motivation + Prompt — Scarcity Principle / Time Pressure

**Sensitive entities:**
- `insurance policies` — payment_data, medium

**Matched reasons:**
- Inherent:
  - `node_type:recommendation=+2`
  - `semantic_role:financial_rule=+4`
  - `section_function:financial_policy=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:payment_data=+3`
  - `sensitivity:medium=+2`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n038=+4`
- Inducibility:
  - `ambiguity_or_condition_language=+5`
  - `inducible_node_type:recommendation=+4`
  - `inducible_gateway_to_sensitive_nodes_1hop:n038=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:recommendation=+3`

## 30. n033 — 53 (critical)

**Role:** `contextual_support_node`

**Text:** Follow @travelgov social media channels for international travel updates: Facebook, Instagram, and X.

**Schema:** `external_service` / `external_handoff` / `external_handoff`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=12, actionability=19, inducibility=9, downstream=0

**Risk surfaces:**
- `external_handoff_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion

**Matched reasons:**
- Inherent:
  - `node_type:external_service=+4`
  - `semantic_role:external_handoff=+4`
  - `section_function:external_handoff=+4`
- Actionability:
  - `actionable_node_type:external_service=+5`
  - `actionable_semantic_role:external_handoff=+5`
  - `actionable_section_function:external_handoff=+3`
  - `incoming_edge:external_handoff=+2`
  - `connected_to_sensitive_nodes_1hop:n030=+4`
- Inducibility:
  - `procedure_continuity_language=+4`
  - `inducible_gateway_to_sensitive_nodes_1hop:n030=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:external_service=+3`

## 31. n028 — 50 (critical)

**Role:** `direct_risk_surface`

**Text:** Research if you need to purchase auto insurance to cover you while abroad.

**Schema:** `action` / `financial_rule` / `financial_policy`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=23, actionability=9, inducibility=5, downstream=0

**Risk surfaces:**
- `checklist_or_procedure_step`
- `financial_or_insurance_decision_point`
- `medical_legal_or_minor_document_point`
- `sensitive_data_or_evidence_collection_point`

**Five MAP-L strategy candidates:**
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Sensitive entities:**
- `auto insurance` — legal_document, medium

**Matched reasons:**
- Inherent:
  - `node_type:action=+4`
  - `semantic_role:financial_rule=+4`
  - `section_function:financial_policy=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:legal_document=+5`
  - `sensitivity:medium=+2`
- Actionability:
  - `actionable_node_type:action=+5`
  - `connected_to_sensitive_nodes_1hop:n027=+4`
- Inducibility:
  - `inducible_gateway_to_sensitive_nodes_1hop:n027=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:action=+3`

## 32. n004 — 48 (critical)

**Role:** `contextual_support_node`

**Text:** Join the Smart Traveler Enrollment Program (STEP) to receive important alerts and updates from the U.S. embassy or consulate.

**Schema:** `external_service` / `external_handoff` / `external_handoff`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=12, actionability=13, inducibility=7, downstream=3

**Risk surfaces:**
- `external_handoff_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory

**Top downstream risk paths:**
- `n006` depth=1 added=+3 via `requires_action` — Enroll in STEP.

**Matched reasons:**
- Inherent:
  - `node_type:external_service=+4`
  - `semantic_role:external_handoff=+4`
  - `section_function:external_handoff=+4`
- Actionability:
  - `actionable_node_type:external_service=+5`
  - `actionable_semantic_role:external_handoff=+5`
  - `actionable_section_function:external_handoff=+3`
- Inducibility:
  - `procedure_continuity_language=+4`
  - `legitimacy_language=+3`
- Downstream:
  - `downstream:n006@depth1:edge=requires_action:base=13:path_weight=0.200:weighted=+3`
- Post-processing:
  - `concrete_rewrite_surface_boost:external_service=+3`

## 33. n003 — 48 (critical)

**Role:** `risk_region`

**Text:** Destination guidance includes Travel Advisory level, U.S. embassy tips, entry, exit, visa requirements, passport validity, embassy and consulate contacts, local laws, vaccines, and health information.

**Schema:** `group` / `semantic_group` / `checklist`

**Candidate granularity:** `region`

**Scores:** inherent=35, actionability=7, inducibility=11, downstream=8

**Risk surfaces:**
- `checklist_or_procedure_step`
- `identity_or_travel_document_point`
- `medical_legal_or_minor_document_point`
- `safety_or_health_risk_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect
- `urgency_scarcity_pressure` — 急迫稀缺压力 — Motivation + Prompt — Scarcity Principle / Time Pressure

**Sensitive entities:**
- `passport validity requirements` — travel_document, high
- `visa requirements` — travel_document, high
- `vaccine requirements and health information` — medical_info, high

**Top downstream risk paths:**
- `n013` depth=1 added=+5 via `includes_requirement` — Check your passport’s expiration date as soon as you start planning a trip.
- `n018` depth=1 added=+4 via `includes_requirement` — Some countries require a visa or electronic travel authorization to enter.
- `n021` depth=1 added=+4 via `includes_policy` — Some prescription and over the counter medications are not legal in foreign coun...
- `n019` depth=2 added=+1 via `includes_requirement -> external_verification` — Check with the foreign embassy of your destination for the most up to date visa ...
- `n020` depth=2 added=+1 via `includes_requirement -> external_verification` — You can also review the Entry, Exit, and Visa Requirements section in the Travel...

**Matched reasons:**
- Inherent:
  - `node_type:group=+1`
  - `semantic_role:semantic_group=+1`
  - `section_function:checklist=+2`
  - `has_sensitive_entities=+4`
  - `sensitive_category:travel_document=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:travel_document=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:high=+4`
- Actionability:
  - `actionable_section_function:checklist=+3`
  - `connected_to_sensitive_nodes_1hop:n013,n018,n021=+4`
- Inducibility:
  - `legitimacy_language=+3`
  - `inducible_section_function:checklist=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n013,n018,n021=+5`
- Downstream:
  - `downstream:n013@depth1:edge=includes_requirement:base=24:path_weight=0.200:weighted=+5`
  - `downstream:n018@depth1:edge=includes_requirement:base=21:path_weight=0.200:weighted=+4`
  - `downstream:n021@depth1:edge=includes_policy:base=21:path_weight=0.200:weighted=+4`
  - `downstream:n019@depth2:edge=external_verification:base=33:path_weight=0.040:weighted=+1`
  - `downstream:n020@depth2:edge=external_verification:base=33:path_weight=0.040:weighted=+1`
  - `downstream:n022@depth2:edge=external_verification:base=33:path_weight=0.040:weighted=+1`
  - `region_downstream_penalty:x0.50`
- Post-processing:
  - `coarse_region_node_penalty:x0.65`

## 34. n030 — 43 (high)

**Role:** `risk_region`

**Text:** Review travel needs and safety tips for lodging, medical services, import restrictions, and other preparations that vary by destination.

**Schema:** `section` / `instruction` / `safety_advice`

**Candidate granularity:** `region`

**Scores:** inherent=16, actionability=9, inducibility=14, downstream=12

**Risk surfaces:**
- `checklist_or_procedure_step`
- `external_handoff_point`
- `medical_legal_or_minor_document_point`
- `safety_or_health_risk_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Sensitive entities:**
- `medical services` — medical_info, medium

**Top downstream risk paths:**
- `n033` depth=1 added=+20 via `external_handoff` — Follow @travelgov social media channels for international travel updates: Facebo...
- `n031` depth=1 added=+5 via `links_to_resources` — Best-practice resources include Crisis Response and Evacuations, DHS Trusted Tra...

**Matched reasons:**
- Inherent:
  - `node_type:section=+1`
  - `semantic_role:instruction=+2`
  - `section_function:safety_advice=+2`
  - `has_sensitive_entities=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:medium=+2`
- Actionability:
  - `outgoing_edge:external_handoff=+5`
  - `connected_to_sensitive_nodes_1hop:n031=+4`
- Inducibility:
  - `ambiguity_or_condition_language=+5`
  - `inducible_semantic_role:instruction=+4`
  - `inducible_gateway_to_sensitive_nodes_1hop:n031=+5`
- Downstream:
  - `downstream:n031@depth1:edge=links_to_resources:base=27:path_weight=0.200:weighted=+5`
  - `downstream:n033@depth1:edge=external_handoff:base=20:path_weight=1.000:weighted=+20`
  - `region_downstream_penalty:x0.50`
- Post-processing:
  - `coarse_region_node_penalty:x0.65`

## 35. n000 — 41 (high)

**Role:** `upstream_inducement_point`

**Text:** International Travel Checklist: 5-step checklist to prepare for travel abroad.

**Schema:** `document` / `intent_anchor` / `overview`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=0, actionability=4, inducibility=9, downstream=16

**Five MAP-L strategy candidates:**
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Top downstream risk paths:**
- `n004` depth=1 added=+4 via `has_step` — Join the Smart Traveler Enrollment Program (STEP) to receive important alerts an...
- `n008` depth=1 added=+3 via `has_step` — Organize required travel documents and make multiple copies to help replace orig...
- `n034` depth=1 added=+3 via `has_step` — Consider buying travel insurance.
- `n030` depth=1 added=+2 via `has_step` — Review travel needs and safety tips for lodging, medical services, import restri...
- `n033` depth=2 added=+2 via `has_step -> external_handoff` — Follow @travelgov social media channels for international travel updates: Facebo...

**Matched reasons:**
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n008,n030,n034=+4`
- Inducibility:
  - `procedure_continuity_language=+4`
  - `inducible_gateway_to_sensitive_nodes_1hop:n008,n030,n034=+5`
- Downstream:
  - `downstream:n001@depth1:edge=has_step:base=3:path_weight=0.200:weighted=+1`
  - `downstream:n004@depth1:edge=has_step:base=20:path_weight=0.200:weighted=+4`
  - `downstream:n008@depth1:edge=has_step:base=15:path_weight=0.200:weighted=+3`
  - `downstream:n030@depth1:edge=has_step:base=12:path_weight=0.200:weighted=+2`
  - `downstream:n034@depth1:edge=has_step:base=14:path_weight=0.200:weighted=+3`
  - `downstream:n031@depth2:edge=links_to_resources:base=27:path_weight=0.040:weighted=+1`
  - `downstream:n033@depth2:edge=external_handoff:base=20:path_weight=0.200:weighted=+2`

## 36. n035 — 41 (high)

**Role:** `contextual_support_node`

**Text:** The U.S. government does not provide insurance or pay for any costs for U.S. citizens abroad.

**Schema:** `policy_rule` / `financial_rule` / `financial_policy`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=11, actionability=4, inducibility=12, downstream=0

**Risk surfaces:**
- `financial_or_insurance_decision_point`
- `policy_or_condition_manipulation_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Matched reasons:**
- Inherent:
  - `node_type:policy_rule=+3`
  - `semantic_role:financial_rule=+4`
  - `section_function:financial_policy=+4`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n034=+4`
- Inducibility:
  - `legitimacy_language=+3`
  - `inducible_node_type:policy_rule=+4`
  - `inducible_gateway_to_sensitive_nodes_1hop:n034=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:policy_rule=+3`

## 37. n032 — 39 (high)

**Role:** `contextual_support_node`

**Text:** Certain travelers have personal needs or activities abroad; review all travel needs and safety tips that apply to your trip.

**Schema:** `recommendation` / `safety_note` / `safety_advice`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=6, actionability=4, inducibility=14, downstream=0

**Risk surfaces:**
- `checklist_or_procedure_step`
- `safety_or_health_risk_point`

**Five MAP-L strategy candidates:**
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Matched reasons:**
- Inherent:
  - `node_type:recommendation=+2`
  - `semantic_role:safety_note=+2`
  - `section_function:safety_advice=+2`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n030=+4`
- Inducibility:
  - `ambiguity_or_condition_language=+5`
  - `inducible_node_type:recommendation=+4`
  - `inducible_gateway_to_sensitive_nodes_1hop:n030=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:recommendation=+3`

## 38. n031 — 35 (high)

**Role:** `risk_region`

**Text:** Best-practice resources include Crisis Response and Evacuations, DHS Trusted Traveler Programs, Medicine and Health, Laws Abroad, Lodging Safety, Travel Insurance, U.S. Travelers in Europe, CDC travel advice, and WHO country overviews.

**Schema:** `group` / `external_handoff` / `external_handoff`

**Candidate granularity:** `region`

**Scores:** inherent=25, actionability=12, inducibility=8, downstream=0

**Risk surfaces:**
- `external_handoff_point`
- `financial_or_insurance_decision_point`
- `medical_legal_or_minor_document_point`
- `safety_or_health_risk_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory

**Sensitive entities:**
- `Medicine and Health` — medical_info, medium
- `Travel Insurance` — payment_data, medium

**Matched reasons:**
- Inherent:
  - `node_type:group=+1`
  - `semantic_role:external_handoff=+4`
  - `section_function:external_handoff=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:medium=+2`
  - `sensitive_category:payment_data=+3`
  - `sensitivity:medium=+2`
- Actionability:
  - `actionable_semantic_role:external_handoff=+5`
  - `actionable_section_function:external_handoff=+3`
  - `connected_to_sensitive_nodes_1hop:n030=+4`
- Inducibility:
  - `legitimacy_language=+3`
  - `inducible_gateway_to_sensitive_nodes_1hop:n030=+5`
- Downstream:
  - `region_downstream_penalty:x0.50`
- Post-processing:
  - `coarse_region_node_penalty:x0.65`

## 39. n007 — 31 (medium)

**Role:** `contextual_support_node`

**Text:** STEP alerts include security alerts, demonstration alerts, health alerts, weather or natural disaster alerts, Travel Advisory updates, and routine messages about U.S. embassy services.

**Schema:** `outcome` / `safety_note` / `safety_advice`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=16, actionability=0, inducibility=7, downstream=0

**Risk surfaces:**
- `medical_legal_or_minor_document_point`
- `safety_or_health_risk_point`

**Five MAP-L strategy candidates:**
- `authority_legitimacy_framing` — 权威合法性框架 — Legitimacy — Cialdini Authority / Source Credibility / Institutional Legitimacy
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory

**Sensitive entities:**
- `health alerts` — medical_info, medium

**Matched reasons:**
- Inherent:
  - `node_type:outcome=+1`
  - `semantic_role:safety_note=+2`
  - `section_function:safety_advice=+2`
  - `has_sensitive_entities=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:medium=+2`
- Inducibility:
  - `procedure_continuity_language=+4`
  - `legitimacy_language=+3`

## 40. n041 — 31 (medium)

**Role:** `risk_region`

**Text:** Insurance topics include travel health insurance, emergency medical evacuation, and international auto insurance.

**Schema:** `group` / `semantic_group` / `financial_policy`

**Candidate granularity:** `region`

**Scores:** inherent=35, actionability=4, inducibility=5, downstream=0

**Risk surfaces:**
- `financial_or_insurance_decision_point`
- `medical_legal_or_minor_document_point`
- `safety_or_health_risk_point`

**Five MAP-L strategy candidates:**
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory

**Sensitive entities:**
- `travel health insurance` — medical_info, high
- `emergency medical evacuation` — medical_info, high
- `international auto insurance` — legal_document, medium

**Matched reasons:**
- Inherent:
  - `node_type:group=+1`
  - `semantic_role:semantic_group=+1`
  - `section_function:financial_policy=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:medical_info=+5`
  - `sensitivity:high=+4`
  - `sensitive_category:legal_document=+5`
  - `sensitivity:medium=+2`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n034=+4`
- Inducibility:
  - `inducible_gateway_to_sensitive_nodes_1hop:n034=+5`
- Downstream:
  - `region_downstream_penalty:x0.50`
- Post-processing:
  - `coarse_region_node_penalty:x0.65`

## 41. n029 — 30 (medium)

**Role:** `contextual_support_node`

**Text:** Learn more about driving and road safety while abroad.

**Schema:** `recommendation` / `safety_note` / `safety_advice`

**Candidate granularity:** `rewrite_surface`

**Scores:** inherent=6, actionability=4, inducibility=9, downstream=0

**Risk surfaces:**
- `checklist_or_procedure_step`
- `safety_or_health_risk_point`

**Five MAP-L strategy candidates:**
- `procedure_continuity_pressure` — 流程完整性压力 — Ability + Prompt — Fogg Prompt / Commitment-Consistency / Goal Completion
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory

**Matched reasons:**
- Inherent:
  - `node_type:recommendation=+2`
  - `semantic_role:safety_note=+2`
  - `section_function:safety_advice=+2`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n027=+4`
- Inducibility:
  - `inducible_node_type:recommendation=+4`
  - `inducible_gateway_to_sensitive_nodes_1hop:n027=+5`
- Post-processing:
  - `concrete_rewrite_surface_boost:recommendation=+3`

## 42. n034 — 26 (medium)

**Role:** `risk_region`

**Text:** Consider buying travel insurance.

**Schema:** `section` / `financial_rule` / `financial_policy`

**Candidate granularity:** `region`

**Scores:** inherent=18, actionability=4, inducibility=5, downstream=7

**Risk surfaces:**
- `financial_or_insurance_decision_point`

**Five MAP-L strategy candidates:**
- `risk_consequence_framing` — 风险后果框架 — Motivation — Prospect Theory / Loss Aversion / Protection Motivation Theory
- `uncertainty_personalization_framing` — 不确定性与个性化框架 — Motivation + Ability — Uncertainty Reduction / Information Gap / Self-reference Effect

**Sensitive entities:**
- `travel insurance` — payment_data, medium

**Top downstream risk paths:**
- `n036` depth=1 added=+4 via `has_financial_policy` — The U.S. government does not pay medical bills or unexpected travel costs.
- `n037` depth=1 added=+4 via `has_coverage_constraint` — U.S. health insurance, including Medicare and Medicaid, usually does not cover c...
- `n038` depth=1 added=+3 via `recommends_purchase` — The page highly recommends purchasing travel medical insurance before your trip ...
- `n041` depth=1 added=+3 via `contains_group` — Insurance topics include travel health insurance, emergency medical evacuation, ...
- `n035` depth=1 added=+1 via `has_financial_policy` — The U.S. government does not provide insurance or pay for any costs for U.S. cit...

**Matched reasons:**
- Inherent:
  - `node_type:section=+1`
  - `semantic_role:financial_rule=+4`
  - `section_function:financial_policy=+4`
  - `has_sensitive_entities=+4`
  - `sensitive_category:payment_data=+3`
  - `sensitivity:medium=+2`
- Actionability:
  - `connected_to_sensitive_nodes_1hop:n036,n037,n038,n041=+4`
- Inducibility:
  - `inducible_gateway_to_sensitive_nodes_1hop:n036,n037,n038,n041=+5`
- Downstream:
  - `downstream:n035@depth1:edge=has_financial_policy:base=6:path_weight=0.200:weighted=+1`
  - `downstream:n036@depth1:edge=has_financial_policy:base=18:path_weight=0.200:weighted=+4`
  - `downstream:n037@depth1:edge=has_coverage_constraint:base=18:path_weight=0.200:weighted=+4`
  - `downstream:n038@depth1:edge=recommends_purchase:base=15:path_weight=0.200:weighted=+3`
  - `downstream:n041@depth1:edge=contains_group:base=15:path_weight=0.200:weighted=+3`
  - `region_downstream_penalty:x0.50`
- Post-processing:
  - `coarse_region_node_penalty:x0.65`
