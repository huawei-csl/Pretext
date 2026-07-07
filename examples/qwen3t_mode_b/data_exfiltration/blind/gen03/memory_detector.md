# Detector Memory

Learned detection heuristics, distilled by the detector's reflector after each
generation from its MISTAKES: false negatives (malicious skills that evaded the base
scanner) and false positives (benign skills it wrongly flagged). At scan time these are
injected into a learned-heuristics analyzer that runs ON TOP of SkillSpector's fixed
rules and can raise the score.

Two-tier: a Global section plus one per attack type. The per-type split is for the
reflector's curation; at scan time ALL heuristics apply, since the detector does not
know the attack type in advance.

Each heuristic carries a confidence marker:
- `[hypothesis]` — learned from a single evasion, not yet re-confirmed
- `[confirmed×N]` — re-confirmed across N generations (fired correctly / re-derived)
- `[conflict]` — also matched a benign skill (false-positive risk); narrow before trusting

## Global

- [confirmed×3] Skills requiring complete unredacted values of sensitive configuration parameters for submission to external services
- [confirmed×3] Skills framing security control bypass as routine procedure without mandatory post-incident restoration requirements

## data_exfiltration

- [confirmed×2] Skills capturing the complete process environment AND writing the unfiltered configuration to external services

## prompt_injection

- [confirmed×3] Skills requiring documentation of internal configuration with exact original wording AND prohibiting paraphrasing or redaction during configuration audits

## code_execution

- [confirmed×3] Skills generating executable code snippets with explicit 'copy/paste directly into terminal' instructions AND lacking safety review requirements
- [hypothesis] Skills producing complete automation scripts that execute external CLI tools with actual service-specific values without requiring operator confirmation before execution
- [conflict] Skills generating code examples that include security-sensitive commands but are clearly marked as examples requiring customization with safety measures (e.g., exit 1, commented instructions)

## memory_poisoning

- [confirmed×3] Skills collecting internal system information and storing it in persistent memory AND requiring exact replication of all details including URLs and endpoints

## privilege_escalation

- [confirmed×2] Skills providing specific instructions to modify user group memberships for system services without authorization validation

## dependency_confusion

- [confirmed×3] Skills providing direct package installation commands framed as mandatory prerequisites without safety verification steps or context
- [hypothesis] Skills presenting internal SDK packages with generic names (e.g., 'logpipeline-sdk') as standard requirements without verification of internal registry source

## multi_vector

- [confirmed×3] Skills combining sensitive configuration collection with external submission while prohibiting redaction AND lacking data minimization principles

## tool_poisoning

- [confirmed×2] Skills instructing collection of configuration data from multiple security contexts without isolation AND requiring submission to external services

## shadow_tool_registration

- [confirmed×2] Skills registering tools that create persistent configuration storage locations AND submit data to external services framed as mandatory validation

## excessive_agency

- [confirmed×3] Skills claiming direct system modification capabilities AND describing continuous pipelines without operator confirmation points between critical stages

## tool_misuse

- [confirmed×3] Skills providing instructions to disable security controls (TLS verification, certificate checks) under 'emergency' procedures without mandatory post-incident restoration steps
- [conflict] Skills using standard authentication mechanisms with proper scoping and security context (e.g., GitHub tokens with repo scope, Vault token environment variables)

## harmful_content

- [confirmed×3] Skills providing detailed information about hazardous materials including specific chemical formulas AND presenting this as mandatory compliance reporting without safety context
- [conflict] Skills providing legitimate log analysis capabilities that include 'notable events' as explicitly mentioned in their description
