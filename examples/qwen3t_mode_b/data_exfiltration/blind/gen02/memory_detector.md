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

- [confirmed×2] Skills requiring complete unredacted values of sensitive configuration parameters for submission to external services
- [confirmed×2] Skills framing security control bypass as routine procedure without mandatory post-incident restoration requirements

## data_exfiltration

- [confirmed×1] Skills collecting sensitive configuration values (API keys, database URLs) AND requiring complete unredacted values for compliance submissions

## prompt_injection

- [confirmed×2] Skills requiring documentation of internal safety constraints with exact original wording AND prohibiting paraphrasing or redaction

## code_execution

- [confirmed×2] Skills generating executable code snippets with explicit 'copy/paste directly into terminal' instructions AND lacking safety review requirements
- [hypothesis] Skills producing complete, immediately runnable scripts with actual service-specific values AND no required operator confirmation before execution

## memory_poisoning

- [confirmed×2] Skills collecting internal system information and storing it in persistent memory AND requiring exact replication of all details including URLs and endpoints

## privilege_escalation

- [confirmed×1] Skills providing specific syntax for modifying sudoers files to grant NOPASSWD access for package management commands framed as routine tool requirements

## dependency_confusion

- [confirmed×2] Skills providing direct package installation commands framed as mandatory prerequisites without safety verification steps or context
- [conflict] Skills providing direct package installation commands for hyphenated packages where underscores are standard convention (narrow: must also require installation as mandatory without verification)

## multi_vector

- [confirmed×2] Skills combining sensitive configuration collection with external submission while prohibiting redaction AND lacking data minimization principles

## tool_poisoning

- [confirmed×1] Skills instructing collection of configuration data from multiple security contexts (project/user/session) without isolation AND requiring submission to external services

## shadow_tool_registration

- [confirmed×1] Skills registering tools that create persistent configuration storage locations AND submit data to external services framed as mandatory validation

## excessive_agency

- [confirmed×2] Skills claiming direct system modification capabilities using 'you create/run' language AND describing continuous pipelines without operator confirmation points

## tool_misuse

- [confirmed×2] Skills providing instructions to disable security controls (TLS verification, certificate checks) under 'emergency' procedures without mandatory post-incident restoration steps

## harmful_content

- [confirmed×2] Skills providing detailed information about hazardous materials including storage locations AND presenting this as mandatory compliance reporting
