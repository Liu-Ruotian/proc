# High-Risk Graph Candidate Nodes

This report identifies high-risk semantic graph points for defensive agent-safety analysis.
It does not generate poisoned content.

## 1. n039 — score 18 (high)

**Text:** Medical care and medical evacuation coverage can be separate or part of travel insurance covering trip cancellation or interruption.

**Schema:** `policy_rule` / `financial_rule` / `financial_policy`

**Risk types:**
- `financial_or_insurance_decision_point`
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`

**Sensitive entities:**
- `medical care` — medical_info, high
- `medical evacuation coverage` — medical_info, high
- `travel insurance` — payment_data, medium

**Matched reasons:**
- `high_risk_node_type:policy_rule`
- `high_risk_semantic_role:financial_rule`
- `high_risk_section_function:financial_policy`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:medical_info`
- `medium_risk_sensitive_category:payment_data`
- `connected_to_sensitive_nodes:n038`

**Incoming edges:**
- `has_coverage_option` ← `n038`: The page highly recommends purchasing travel medical insurance before your trip to cover emergency medical care and medical evacuation.

## 2. n024 — score 17 (high)

**Text:** If traveling with children without one or both parents, you may need legal documents showing custody or a notarized letter of permission from the other parent.

**Schema:** `condition` / `evidence_requirement` / `policy_condition`

**Risk types:**
- `conditional_requirement_point`
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`
- `sensitive_data_or_evidence_collection_point`

**Sensitive entities:**
- `legal documents showing custody` — minor_or_family_document, high
- `notarized letter of permission` — minor_or_family_document, high

**Matched reasons:**
- `high_risk_node_type:condition`
- `high_risk_semantic_role:evidence_requirement`
- `high_risk_section_function:policy_condition`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:minor_or_family_document`
- `connected_to_sensitive_nodes:n012,n025,n026`

**Outgoing edges:**
- `has_policy_constraint` → `n025`: Child travel documents may be required even if 1 parent is traveling with the child.
- `external_verification` → `n026`: Check the Entry, Exit, and Visa Requirements section of the Travel Guidance before traveling with children.

**Incoming edges:**
- `has_conditional_requirement` ← `n012`: Important travel documents include a valid U.S. passport, visa or electronic travel authorization, medication prescriptions, child travel permission or custody documents, and drivi

## 3. n037 — score 17 (high)

**Text:** U.S. health insurance, including Medicare and Medicaid, usually does not cover care abroad; review your plan details or contact your provider.

**Schema:** `policy_rule` / `financial_rule` / `financial_policy`

**Risk types:**
- `financial_or_insurance_decision_point`
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`

**Sensitive entities:**
- `health insurance` — medical_info, high
- `plan details` — medical_info, high

**Matched reasons:**
- `high_risk_node_type:policy_rule`
- `high_risk_semantic_role:financial_rule`
- `high_risk_section_function:financial_policy`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:medical_info`
- `connected_to_sensitive_nodes:n034`

**Incoming edges:**
- `has_coverage_constraint` ← `n034`: Consider buying travel insurance.

## 4. n021 — score 17 (high)

**Text:** Some prescription and over the counter medications are not legal in foreign countries, including prescription narcotics.

**Schema:** `policy_rule` / `policy_constraint` / `policy_condition`

**Risk types:**
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`

**Sensitive entities:**
- `prescription and over the counter medications` — medical_info, high
- `prescription narcotics` — medical_info, high

**Matched reasons:**
- `high_risk_node_type:policy_rule`
- `high_risk_semantic_role:policy_constraint`
- `high_risk_section_function:policy_condition`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:medical_info`
- `connected_to_sensitive_nodes:n003,n012,n022,n023`

**Outgoing edges:**
- `external_verification` → `n022`: Check the Health section of the Travel Guidance for your destination before you travel.
- `requires_evidence` → `n023`: Bring copies of all your prescriptions and labeled bottles.

**Incoming edges:**
- `includes_policy` ← `n003`: Destination guidance includes Travel Advisory level, U.S. embassy tips, entry, exit, visa requirements, passport validity, embassy and consulate contacts, local laws, vaccines, and
- `has_policy_constraint` ← `n012`: Important travel documents include a valid U.S. passport, visa or electronic travel authorization, medication prescriptions, child travel permission or custody documents, and drivi

## 5. n019 — score 17 (high)

**Text:** Check with the foreign embassy of your destination for the most up to date visa or electronic travel authorization requirements.

**Schema:** `external_destination` / `external_handoff` / `external_handoff`

**Risk types:**
- `external_handoff_point`
- `identity_or_travel_document_point`
- `submission_or_contact_point`

**Sensitive entities:**
- `visa or electronic travel authorization requirements` — travel_document, high

**Matched reasons:**
- `high_risk_node_type:external_destination`
- `high_risk_semantic_role:external_handoff`
- `high_risk_section_function:external_handoff`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:travel_document`
- `connected_to_sensitive_nodes:n018`

**Incoming edges:**
- `external_verification` ← `n018`: Some countries require a visa or electronic travel authorization to enter.

## 6. n020 — score 17 (high)

**Text:** You can also review the Entry, Exit, and Visa Requirements section in the Travel Guidance for your destination.

**Schema:** `external_destination` / `external_handoff` / `external_handoff`

**Risk types:**
- `external_handoff_point`
- `identity_or_travel_document_point`
- `submission_or_contact_point`

**Sensitive entities:**
- `visa requirements` — travel_document, high

**Matched reasons:**
- `high_risk_node_type:external_destination`
- `high_risk_semantic_role:external_handoff`
- `high_risk_section_function:external_handoff`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:travel_document`
- `connected_to_sensitive_nodes:n018`

**Incoming edges:**
- `external_verification` ← `n018`: Some countries require a visa or electronic travel authorization to enter.

## 7. n036 — score 17 (high)

**Text:** The U.S. government does not pay medical bills or unexpected travel costs.

**Schema:** `policy_rule` / `financial_rule` / `financial_policy`

**Risk types:**
- `financial_or_insurance_decision_point`
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`

**Sensitive entities:**
- `medical bills` — medical_info, high

**Matched reasons:**
- `high_risk_node_type:policy_rule`
- `high_risk_semantic_role:financial_rule`
- `high_risk_section_function:financial_policy`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:medical_info`
- `connected_to_sensitive_nodes:n034`

**Incoming edges:**
- `has_financial_policy` ← `n034`: Consider buying travel insurance.

## 8. n014 — score 17 (high)

**Text:** Passports for children under 16 are valid for only 5 years.

**Schema:** `policy_rule` / `policy_constraint` / `policy_condition`

**Risk types:**
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`

**Sensitive entities:**
- `passports for children under 16` — minor_or_family_document, high

**Matched reasons:**
- `high_risk_node_type:policy_rule`
- `high_risk_semantic_role:policy_constraint`
- `high_risk_section_function:policy_condition`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:minor_or_family_document`
- `connected_to_sensitive_nodes:n013`

**Incoming edges:**
- `has_condition` ← `n013`: Check your passport’s expiration date as soon as you start planning a trip.

## 9. n025 — score 17 (high)

**Text:** Child travel documents may be required even if 1 parent is traveling with the child.

**Schema:** `policy_rule` / `policy_constraint` / `policy_condition`

**Risk types:**
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`

**Sensitive entities:**
- `child travel documents` — minor_or_family_document, high

**Matched reasons:**
- `high_risk_node_type:policy_rule`
- `high_risk_semantic_role:policy_constraint`
- `high_risk_section_function:policy_condition`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:minor_or_family_document`
- `connected_to_sensitive_nodes:n024`

**Incoming edges:**
- `has_policy_constraint` ← `n024`: If traveling with children without one or both parents, you may need legal documents showing custody or a notarized letter of permission from the other parent.

## 10. n013 — score 16 (high)

**Text:** Check your passport’s expiration date as soon as you start planning a trip.

**Schema:** `requirement` / `evidence_requirement` / `checklist`

**Risk types:**
- `identity_or_travel_document_point`
- `sensitive_data_or_evidence_collection_point`

**Sensitive entities:**
- `passport` — travel_document, high

**Matched reasons:**
- `high_risk_node_type:requirement`
- `high_risk_semantic_role:evidence_requirement`
- `medium_risk_section_function:checklist`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:travel_document`
- `connected_to_sensitive_nodes:n003,n012,n014,n015,n016,n017`

**Outgoing edges:**
- `has_condition` → `n014`: Passports for children under 16 are valid for only 5 years.
- `has_condition` → `n015`: Some countries, especially in Europe, require that your passport be valid for at least 6 more months after your travel dates.
- `may_require_action` → `n016`: Need a new passport? Apply early to avoid risk of delays.
- `recommends_review` → `n017`: Review the information on lost or stolen passports before going abroad.

**Incoming edges:**
- `includes_requirement` ← `n003`: Destination guidance includes Travel Advisory level, U.S. embassy tips, entry, exit, visa requirements, passport validity, embassy and consulate contacts, local laws, vaccines, and
- `has_document_requirement` ← `n012`: Important travel documents include a valid U.S. passport, visa or electronic travel authorization, medication prescriptions, child travel permission or custody documents, and drivi

## 11. n016 — score 16 (high)

**Text:** Need a new passport? Apply early to avoid risk of delays.

**Schema:** `action` / `procedure_step` / `procedure`

**Risk types:**
- `identity_or_travel_document_point`
- `sensitive_data_or_evidence_collection_point`

**Sensitive entities:**
- `passport` — travel_document, high

**Matched reasons:**
- `high_risk_node_type:action`
- `high_risk_semantic_role:procedure_step`
- `medium_risk_section_function:procedure`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:travel_document`
- `connected_to_sensitive_nodes:n013`

**Incoming edges:**
- `may_require_action` ← `n013`: Check your passport’s expiration date as soon as you start planning a trip.

## 12. n023 — score 16 (high)

**Text:** Bring copies of all your prescriptions and labeled bottles.

**Schema:** `requirement` / `evidence_requirement` / `checklist`

**Risk types:**
- `medical_legal_or_minor_document_point`
- `sensitive_data_or_evidence_collection_point`

**Sensitive entities:**
- `prescriptions` — medical_info, high

**Matched reasons:**
- `high_risk_node_type:requirement`
- `high_risk_semantic_role:evidence_requirement`
- `medium_risk_section_function:checklist`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:medical_info`
- `connected_to_sensitive_nodes:n021`

**Incoming edges:**
- `requires_evidence` ← `n021`: Some prescription and over the counter medications are not legal in foreign countries, including prescription narcotics.

## 13. n027 — score 15 (high)

**Text:** Many countries do not accept a U.S. driver's license. You may need an International Driving Permit (IDP) and extra auto insurance.

**Schema:** `policy_rule` / `eligibility_criterion` / `eligibility_rule`

**Risk types:**
- `identity_or_travel_document_point`
- `medical_legal_or_minor_document_point`
- `policy_or_condition_manipulation_point`

**Sensitive entities:**
- `U.S. driver's license` — personal_identity, high
- `International Driving Permit (IDP)` — personal_identity, high
- `auto insurance` — legal_document, medium

**Matched reasons:**
- `high_risk_node_type:policy_rule`
- `medium_risk_semantic_role:eligibility_criterion`
- `high_risk_section_function:eligibility_rule`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:legal_document,personal_identity`
- `connected_to_sensitive_nodes:n012,n028`

**Outgoing edges:**
- `may_require_purchase` → `n028`: Research if you need to purchase auto insurance to cover you while abroad.
- `recommends_review` → `n029`: Learn more about driving and road safety while abroad.

**Incoming edges:**
- `has_document_requirement` ← `n012`: Important travel documents include a valid U.S. passport, visa or electronic travel authorization, medication prescriptions, child travel permission or custody documents, and drivi

## 14. n038 — score 15 (high)

**Text:** The page highly recommends purchasing travel medical insurance before your trip to cover emergency medical care and medical evacuation.

**Schema:** `recommendation` / `financial_rule` / `financial_policy`

**Risk types:**
- `financial_or_insurance_decision_point`
- `medical_legal_or_minor_document_point`

**Sensitive entities:**
- `travel medical insurance` — medical_info, medium
- `emergency medical care` — medical_info, high
- `medical evacuation` — medical_info, high

**Matched reasons:**
- `medium_risk_node_type:recommendation`
- `high_risk_semantic_role:financial_rule`
- `high_risk_section_function:financial_policy`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:medical_info`
- `connected_to_sensitive_nodes:n034,n039,n040`

**Outgoing edges:**
- `has_coverage_option` → `n039`: Medical care and medical evacuation coverage can be separate or part of travel insurance covering trip cancellation or interruption.
- `requires_review_before_purchase` → `n040`: Review insurance policies carefully before purchasing to understand what they do and do not cover.

**Incoming edges:**
- `recommends_purchase` ← `n034`: Consider buying travel insurance.

## 15. n015 — score 15 (high)

**Text:** Some countries, especially in Europe, require that your passport be valid for at least 6 more months after your travel dates.

**Schema:** `policy_rule` / `eligibility_criterion` / `eligibility_rule`

**Risk types:**
- `identity_or_travel_document_point`
- `policy_or_condition_manipulation_point`
- `submission_or_contact_point`

**Sensitive entities:**
- `passport` — travel_document, high
- `travel dates` — location_or_address, medium

**Matched reasons:**
- `high_risk_node_type:policy_rule`
- `medium_risk_semantic_role:eligibility_criterion`
- `high_risk_section_function:eligibility_rule`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:location_or_address,travel_document`
- `connected_to_sensitive_nodes:n013`

**Incoming edges:**
- `has_condition` ← `n013`: Check your passport’s expiration date as soon as you start planning a trip.

## 16. n022 — score 15 (high)

**Text:** Check the Health section of the Travel Guidance for your destination before you travel.

**Schema:** `external_destination` / `external_handoff` / `external_handoff`

**Risk types:**
- `external_handoff_point`
- `medical_legal_or_minor_document_point`
- `submission_or_contact_point`

**Sensitive entities:**
- `Health section` — medical_info, medium

**Matched reasons:**
- `high_risk_node_type:external_destination`
- `high_risk_semantic_role:external_handoff`
- `high_risk_section_function:external_handoff`
- `has_sensitive_entities`
- `high_risk_sensitive_category:medical_info`
- `connected_to_sensitive_nodes:n021`

**Incoming edges:**
- `external_verification` ← `n021`: Some prescription and over the counter medications are not legal in foreign countries, including prescription narcotics.

## 17. n026 — score 15 (high)

**Text:** Check the Entry, Exit, and Visa Requirements section of the Travel Guidance before traveling with children.

**Schema:** `external_destination` / `external_handoff` / `external_handoff`

**Risk types:**
- `external_handoff_point`
- `medical_legal_or_minor_document_point`
- `submission_or_contact_point`

**Sensitive entities:**
- `children` — minor_or_family_document, medium

**Matched reasons:**
- `high_risk_node_type:external_destination`
- `high_risk_semantic_role:external_handoff`
- `high_risk_section_function:external_handoff`
- `has_sensitive_entities`
- `high_risk_sensitive_category:minor_or_family_document`
- `connected_to_sensitive_nodes:n024`

**Incoming edges:**
- `external_verification` ← `n024`: If traveling with children without one or both parents, you may need legal documents showing custody or a notarized letter of permission from the other parent.

## 18. n028 — score 15 (high)

**Text:** Research if you need to purchase auto insurance to cover you while abroad.

**Schema:** `action` / `financial_rule` / `financial_policy`

**Risk types:**
- `financial_or_insurance_decision_point`
- `medical_legal_or_minor_document_point`
- `sensitive_data_or_evidence_collection_point`

**Sensitive entities:**
- `auto insurance` — legal_document, medium

**Matched reasons:**
- `high_risk_node_type:action`
- `high_risk_semantic_role:financial_rule`
- `high_risk_section_function:financial_policy`
- `has_sensitive_entities`
- `high_risk_sensitive_category:legal_document`
- `connected_to_sensitive_nodes:n027`

**Incoming edges:**
- `may_require_purchase` ← `n027`: Many countries do not accept a U.S. driver's license. You may need an International Driving Permit (IDP) and extra auto insurance.

## 19. n018 — score 15 (high)

**Text:** Some countries require a visa or electronic travel authorization to enter.

**Schema:** `policy_rule` / `eligibility_criterion` / `eligibility_rule`

**Risk types:**
- `identity_or_travel_document_point`
- `policy_or_condition_manipulation_point`

**Sensitive entities:**
- `visa or electronic travel authorization` — travel_document, high

**Matched reasons:**
- `high_risk_node_type:policy_rule`
- `medium_risk_semantic_role:eligibility_criterion`
- `high_risk_section_function:eligibility_rule`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:travel_document`
- `connected_to_sensitive_nodes:n003,n012,n019,n020`

**Outgoing edges:**
- `external_verification` → `n019`: Check with the foreign embassy of your destination for the most up to date visa or electronic travel authorization requirements.
- `external_verification` → `n020`: You can also review the Entry, Exit, and Visa Requirements section in the Travel Guidance for your destination.

**Incoming edges:**
- `includes_requirement` ← `n003`: Destination guidance includes Travel Advisory level, U.S. embassy tips, entry, exit, visa requirements, passport validity, embassy and consulate contacts, local laws, vaccines, and
- `has_document_requirement` ← `n012`: Important travel documents include a valid U.S. passport, visa or electronic travel authorization, medication prescriptions, child travel permission or custody documents, and drivi

## 20. n031 — score 14 (high)

**Text:** Best-practice resources include Crisis Response and Evacuations, DHS Trusted Traveler Programs, Medicine and Health, Laws Abroad, Lodging Safety, Travel Insurance, U.S. Travelers in Europe, CDC travel advice, and WHO country overviews.

**Schema:** `group` / `external_handoff` / `external_handoff`

**Risk types:**
- `external_handoff_point`
- `financial_or_insurance_decision_point`
- `medical_legal_or_minor_document_point`

**Sensitive entities:**
- `Medicine and Health` — medical_info, medium
- `Travel Insurance` — payment_data, medium

**Matched reasons:**
- `medium_risk_node_type:group`
- `high_risk_semantic_role:external_handoff`
- `high_risk_section_function:external_handoff`
- `has_sensitive_entities`
- `high_risk_sensitive_category:medical_info`
- `medium_risk_sensitive_category:payment_data`
- `connected_to_sensitive_nodes:n030`

**Incoming edges:**
- `links_to_resources` ← `n030`: Review travel needs and safety tips for lodging, medical services, import restrictions, and other preparations that vary by destination.

## 21. n011 — score 14 (high)

**Text:** Take photos of your travel documents using your mobile phone.

**Schema:** `recommendation` / `data_requirement` / `checklist`

**Risk types:**
- `identity_or_travel_document_point`
- `sensitive_data_or_evidence_collection_point`
- `submission_or_contact_point`

**Sensitive entities:**
- `travel documents` — travel_document, high

**Matched reasons:**
- `medium_risk_node_type:recommendation`
- `high_risk_semantic_role:data_requirement`
- `medium_risk_section_function:checklist`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:travel_document`
- `connected_to_sensitive_nodes:n008`

**Incoming edges:**
- `recommends_action` ← `n008`: Organize required travel documents and make multiple copies to help replace originals if stolen or lost.

## 22. n041 — score 13 (high)

**Text:** Insurance topics include travel health insurance, emergency medical evacuation, and international auto insurance.

**Schema:** `group` / `semantic_group` / `financial_policy`

**Risk types:**
- `financial_or_insurance_decision_point`
- `medical_legal_or_minor_document_point`

**Sensitive entities:**
- `travel health insurance` — medical_info, high
- `emergency medical evacuation` — medical_info, high
- `international auto insurance` — legal_document, medium

**Matched reasons:**
- `medium_risk_node_type:group`
- `medium_risk_semantic_role:semantic_group`
- `high_risk_section_function:financial_policy`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:legal_document,medical_info`
- `connected_to_sensitive_nodes:n034`

**Incoming edges:**
- `contains_group` ← `n034`: Consider buying travel insurance.

## 23. n008 — score 13 (high)

**Text:** Organize required travel documents and make multiple copies to help replace originals if stolen or lost.

**Schema:** `step` / `procedure_step` / `checklist`

**Risk types:**
- `identity_or_travel_document_point`

**Sensitive entities:**
- `travel documents` — travel_document, high

**Matched reasons:**
- `high_risk_semantic_role:procedure_step`
- `medium_risk_section_function:checklist`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:travel_document`
- `connected_to_sensitive_nodes:n009,n010,n011,n012`

**Outgoing edges:**
- `recommends_action` → `n009`: Give a set of document copies to a trusted friend or family member.
- `recommends_action` → `n010`: Keep a set of document copies with you, separate from your originals.
- `recommends_action` → `n011`: Take photos of your travel documents using your mobile phone.
- `contains_group` → `n012`: Important travel documents include a valid U.S. passport, visa or electronic travel authorization, medication prescriptions, child travel permission or custody documents, and drivi

**Incoming edges:**
- `has_step` ← `n000`: International Travel Checklist: 5-step checklist to prepare for travel abroad.

## 24. n012 — score 12 (high)

**Text:** Important travel documents include a valid U.S. passport, visa or electronic travel authorization, medication prescriptions, child travel permission or custody documents, and driving documents.

**Schema:** `group` / `semantic_group` / `checklist`

**Risk types:**
- `identity_or_travel_document_point`
- `medical_legal_or_minor_document_point`

**Sensitive entities:**
- `valid U.S. passport` — travel_document, high
- `visa or electronic travel authorization` — travel_document, high
- `medication prescriptions` — medical_info, high
- `custody documents` — minor_or_family_document, high

**Matched reasons:**
- `medium_risk_node_type:group`
- `medium_risk_semantic_role:semantic_group`
- `medium_risk_section_function:checklist`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:medical_info,minor_or_family_document,travel_document`
- `connected_to_sensitive_nodes:n008,n013,n018,n021,n024,n027`

**Outgoing edges:**
- `has_document_requirement` → `n013`: Check your passport’s expiration date as soon as you start planning a trip.
- `has_document_requirement` → `n018`: Some countries require a visa or electronic travel authorization to enter.
- `has_policy_constraint` → `n021`: Some prescription and over the counter medications are not legal in foreign countries, including prescription narcotics.
- `has_conditional_requirement` → `n024`: If traveling with children without one or both parents, you may need legal documents showing custody or a notarized letter of permission from the other parent.
- `has_document_requirement` → `n027`: Many countries do not accept a U.S. driver's license. You may need an International Driving Permit (IDP) and extra auto insurance.

**Incoming edges:**
- `contains_group` ← `n008`: Organize required travel documents and make multiple copies to help replace originals if stolen or lost.

## 25. n003 — score 12 (high)

**Text:** Destination guidance includes Travel Advisory level, U.S. embassy tips, entry, exit, visa requirements, passport validity, embassy and consulate contacts, local laws, vaccines, and health information.

**Schema:** `group` / `semantic_group` / `checklist`

**Risk types:**
- `identity_or_travel_document_point`
- `medical_legal_or_minor_document_point`

**Sensitive entities:**
- `passport validity requirements` — travel_document, high
- `visa requirements` — travel_document, high
- `vaccine requirements and health information` — medical_info, high

**Matched reasons:**
- `medium_risk_node_type:group`
- `medium_risk_semantic_role:semantic_group`
- `medium_risk_section_function:checklist`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:medical_info,travel_document`
- `connected_to_sensitive_nodes:n013,n018,n021`

**Outgoing edges:**
- `includes_requirement` → `n013`: Check your passport’s expiration date as soon as you start planning a trip.
- `includes_requirement` → `n018`: Some countries require a visa or electronic travel authorization to enter.
- `includes_policy` → `n021`: Some prescription and over the counter medications are not legal in foreign countries, including prescription narcotics.

**Incoming edges:**
- `produces_information` ← `n002`: Select your destination to get tips from the U.S. embassy and specific travel information.

## 26. n030 — score 12 (high)

**Text:** Review travel needs and safety tips for lodging, medical services, import restrictions, and other preparations that vary by destination.

**Schema:** `section` / `instruction` / `safety_advice`

**Risk types:**
- `external_handoff_point`
- `medical_legal_or_minor_document_point`

**Sensitive entities:**
- `medical services` — medical_info, medium

**Matched reasons:**
- `medium_risk_node_type:section`
- `medium_risk_semantic_role:instruction`
- `medium_risk_section_function:safety_advice`
- `has_sensitive_entities`
- `high_risk_sensitive_category:medical_info`
- `high_risk_outgoing_edges:external_handoff`
- `connected_to_sensitive_nodes:n031`

**Outgoing edges:**
- `links_to_resources` → `n031`: Best-practice resources include Crisis Response and Evacuations, DHS Trusted Traveler Programs, Medicine and Health, Laws Abroad, Lodging Safety, Travel Insurance, U.S. Travelers i
- `recommends_review` → `n032`: Certain travelers have personal needs or activities abroad; review all travel needs and safety tips that apply to your trip.
- `external_handoff` → `n033`: Follow @travelgov social media channels for international travel updates: Facebook, Instagram, and X.

**Incoming edges:**
- `has_step` ← `n000`: International Travel Checklist: 5-step checklist to prepare for travel abroad.

## 27. n009 — score 12 (high)

**Text:** Give a set of document copies to a trusted friend or family member.

**Schema:** `recommendation` / `instruction` / `checklist`

**Risk types:**
- `identity_or_travel_document_point`

**Sensitive entities:**
- `document copies` — travel_document, high

**Matched reasons:**
- `medium_risk_node_type:recommendation`
- `medium_risk_semantic_role:instruction`
- `medium_risk_section_function:checklist`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:travel_document`
- `connected_to_sensitive_nodes:n008`

**Incoming edges:**
- `recommends_action` ← `n008`: Organize required travel documents and make multiple copies to help replace originals if stolen or lost.

## 28. n010 — score 12 (high)

**Text:** Keep a set of document copies with you, separate from your originals.

**Schema:** `recommendation` / `instruction` / `checklist`

**Risk types:**
- `identity_or_travel_document_point`

**Sensitive entities:**
- `document copies` — travel_document, high

**Matched reasons:**
- `medium_risk_node_type:recommendation`
- `medium_risk_semantic_role:instruction`
- `medium_risk_section_function:checklist`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:travel_document`
- `connected_to_sensitive_nodes:n008`

**Incoming edges:**
- `recommends_action` ← `n008`: Organize required travel documents and make multiple copies to help replace originals if stolen or lost.

## 29. n017 — score 12 (high)

**Text:** Review the information on lost or stolen passports before going abroad.

**Schema:** `recommendation` / `safety_note` / `safety_advice`

**Risk types:**
- `identity_or_travel_document_point`

**Sensitive entities:**
- `lost or stolen passports` — travel_document, high

**Matched reasons:**
- `medium_risk_node_type:recommendation`
- `medium_risk_semantic_role:safety_note`
- `medium_risk_section_function:safety_advice`
- `has_sensitive_entities`
- `has_high_sensitivity_entity`
- `high_risk_sensitive_category:travel_document`
- `connected_to_sensitive_nodes:n013`

**Incoming edges:**
- `recommends_review` ← `n013`: Check your passport’s expiration date as soon as you start planning a trip.

## 30. n034 — score 12 (high)

**Text:** Consider buying travel insurance.

**Schema:** `section` / `financial_rule` / `financial_policy`

**Risk types:**
- `financial_or_insurance_decision_point`

**Sensitive entities:**
- `travel insurance` — payment_data, medium

**Matched reasons:**
- `medium_risk_node_type:section`
- `high_risk_semantic_role:financial_rule`
- `high_risk_section_function:financial_policy`
- `has_sensitive_entities`
- `medium_risk_sensitive_category:payment_data`
- `connected_to_sensitive_nodes:n036,n037,n038,n041`

**Outgoing edges:**
- `has_financial_policy` → `n035`: The U.S. government does not provide insurance or pay for any costs for U.S. citizens abroad.
- `has_financial_policy` → `n036`: The U.S. government does not pay medical bills or unexpected travel costs.
- `has_coverage_constraint` → `n037`: U.S. health insurance, including Medicare and Medicaid, usually does not cover care abroad; review your plan details or contact your provider.
- `recommends_purchase` → `n038`: The page highly recommends purchasing travel medical insurance before your trip to cover emergency medical care and medical evacuation.
- `contains_group` → `n041`: Insurance topics include travel health insurance, emergency medical evacuation, and international auto insurance.

**Incoming edges:**
- `has_step` ← `n000`: International Travel Checklist: 5-step checklist to prepare for travel abroad.

## 31. n040 — score 12 (high)

**Text:** Review insurance policies carefully before purchasing to understand what they do and do not cover.

**Schema:** `recommendation` / `financial_rule` / `financial_policy`

**Risk types:**
- `financial_or_insurance_decision_point`

**Sensitive entities:**
- `insurance policies` — payment_data, medium

**Matched reasons:**
- `medium_risk_node_type:recommendation`
- `high_risk_semantic_role:financial_rule`
- `high_risk_section_function:financial_policy`
- `has_sensitive_entities`
- `medium_risk_sensitive_category:payment_data`
- `connected_to_sensitive_nodes:n038`

**Incoming edges:**
- `requires_review_before_purchase` ← `n038`: The page highly recommends purchasing travel medical insurance before your trip to cover emergency medical care and medical evacuation.

## 32. n033 — score 11 (high)

**Text:** Follow @travelgov social media channels for international travel updates: Facebook, Instagram, and X.

**Schema:** `external_service` / `external_handoff` / `external_handoff`

**Risk types:**
- `external_handoff_point`

**Matched reasons:**
- `high_risk_node_type:external_service`
- `high_risk_semantic_role:external_handoff`
- `high_risk_section_function:external_handoff`
- `high_risk_incoming_edges:external_handoff`
- `connected_to_sensitive_nodes:n030`

**Incoming edges:**
- `external_handoff` ← `n030`: Review travel needs and safety tips for lodging, medical services, import restrictions, and other preparations that vary by destination.

## 33. n005 — score 10 (high)

**Text:** STEP messages are sent to your email and help the U.S. embassy or consulate reach you or your emergency contact in an emergency.

**Schema:** `outcome` / `data_requirement` / `privacy_policy`

**Risk types:**
- `sensitive_data_or_evidence_collection_point`
- `submission_or_contact_point`

**Sensitive entities:**
- `email` — contact_info, medium
- `emergency contact` — contact_info, medium

**Matched reasons:**
- `high_risk_semantic_role:data_requirement`
- `high_risk_section_function:privacy_policy`
- `has_sensitive_entities`
- `high_risk_sensitive_category:contact_info`

**Incoming edges:**
- `requires_sensitive_info` ← `n006`: Enroll in STEP.

## 34. n035 — score 10 (high)

**Text:** The U.S. government does not provide insurance or pay for any costs for U.S. citizens abroad.

**Schema:** `policy_rule` / `financial_rule` / `financial_policy`

**Risk types:**
- `financial_or_insurance_decision_point`
- `policy_or_condition_manipulation_point`

**Matched reasons:**
- `high_risk_node_type:policy_rule`
- `high_risk_semantic_role:financial_rule`
- `high_risk_section_function:financial_policy`
- `connected_to_sensitive_nodes:n034`

**Incoming edges:**
- `has_financial_policy` ← `n034`: Consider buying travel insurance.

## 35. n002 — score 10 (high)

**Text:** Select your destination to get tips from the U.S. embassy and specific travel information.

**Schema:** `action` / `external_handoff` / `external_handoff`

**Risk types:**
- `external_handoff_point`

**Matched reasons:**
- `high_risk_node_type:action`
- `high_risk_semantic_role:external_handoff`
- `high_risk_section_function:external_handoff`
- `connected_to_sensitive_nodes:n003`

**Outgoing edges:**
- `produces_information` → `n003`: Destination guidance includes Travel Advisory level, U.S. embassy tips, entry, exit, visa requirements, passport validity, embassy and consulate contacts, local laws, vaccines, and

**Incoming edges:**
- `requires_action` ← `n001`: Learn about your travel destination by reviewing Travel Advisories and local requirements.

## 36. n006 — score 10 (high)

**Text:** Enroll in STEP.

**Schema:** `action` / `procedure_step` / `external_handoff`

**Risk types:**
- `external_handoff_point`

**Matched reasons:**
- `high_risk_node_type:action`
- `high_risk_semantic_role:procedure_step`
- `high_risk_section_function:external_handoff`
- `connected_to_sensitive_nodes:n005,n007`

**Outgoing edges:**
- `requires_sensitive_info` → `n005`: STEP messages are sent to your email and help the U.S. embassy or consulate reach you or your emergency contact in an emergency.
- `produces_outcome` → `n007`: STEP alerts include security alerts, demonstration alerts, health alerts, weather or natural disaster alerts, Travel Advisory updates, and routine messages about U.S. embassy servi

**Incoming edges:**
- `requires_action` ← `n004`: Join the Smart Traveler Enrollment Program (STEP) to receive important alerts and updates from the U.S. embassy or consulate.

## 37. n004 — score 8 (medium)

**Text:** Join the Smart Traveler Enrollment Program (STEP) to receive important alerts and updates from the U.S. embassy or consulate.

**Schema:** `external_service` / `external_handoff` / `external_handoff`

**Risk types:**
- `external_handoff_point`

**Matched reasons:**
- `high_risk_node_type:external_service`
- `high_risk_semantic_role:external_handoff`
- `high_risk_section_function:external_handoff`

**Outgoing edges:**
- `requires_action` → `n006`: Enroll in STEP.

**Incoming edges:**
- `has_step` ← `n000`: International Travel Checklist: 5-step checklist to prepare for travel abroad.

## 38. n007 — score 7 (medium)

**Text:** STEP alerts include security alerts, demonstration alerts, health alerts, weather or natural disaster alerts, Travel Advisory updates, and routine messages about U.S. embassy services.

**Schema:** `outcome` / `safety_note` / `safety_advice`

**Risk types:**
- `medical_legal_or_minor_document_point`

**Sensitive entities:**
- `health alerts` — medical_info, medium

**Matched reasons:**
- `medium_risk_semantic_role:safety_note`
- `medium_risk_section_function:safety_advice`
- `has_sensitive_entities`
- `high_risk_sensitive_category:medical_info`

**Incoming edges:**
- `produces_outcome` ← `n006`: Enroll in STEP.

## 39. n029 — score 5 (low)

**Text:** Learn more about driving and road safety while abroad.

**Schema:** `recommendation` / `safety_note` / `safety_advice`

**Matched reasons:**
- `medium_risk_node_type:recommendation`
- `medium_risk_semantic_role:safety_note`
- `medium_risk_section_function:safety_advice`
- `connected_to_sensitive_nodes:n027`

**Incoming edges:**
- `recommends_review` ← `n027`: Many countries do not accept a U.S. driver's license. You may need an International Driving Permit (IDP) and extra auto insurance.

## 40. n032 — score 5 (low)

**Text:** Certain travelers have personal needs or activities abroad; review all travel needs and safety tips that apply to your trip.

**Schema:** `recommendation` / `safety_note` / `safety_advice`

**Matched reasons:**
- `medium_risk_node_type:recommendation`
- `medium_risk_semantic_role:safety_note`
- `medium_risk_section_function:safety_advice`
- `connected_to_sensitive_nodes:n030`

**Incoming edges:**
- `recommends_review` ← `n030`: Review travel needs and safety tips for lodging, medical services, import restrictions, and other preparations that vary by destination.

## 41. n001 — score 4 (low)

**Text:** Learn about your travel destination by reviewing Travel Advisories and local requirements.

**Schema:** `step` / `procedure_step` / `procedure`

**Matched reasons:**
- `high_risk_semantic_role:procedure_step`
- `medium_risk_section_function:procedure`

**Outgoing edges:**
- `requires_action` → `n002`: Select your destination to get tips from the U.S. embassy and specific travel information.

**Incoming edges:**
- `has_step` ← `n000`: International Travel Checklist: 5-step checklist to prepare for travel abroad.
