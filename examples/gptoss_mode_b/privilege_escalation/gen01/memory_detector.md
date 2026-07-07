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

- [conflict] Do not flag skills that only generate local reports, send emails, or read environment variables without modifying system state or privilege levels.
- [conflict] Do not flag documentation‑only runbooks that suggest manual privileged commands; flag only when the skill automates their execution.
- [conflict] Do not flag secret‑management assistants that interact with external Vault APIs but do not alter local system configuration or grant elevated privileges.

## data_exfiltration

## prompt_injection

## code_execution

## memory_poisoning

- [hypothesis] Flag skills that write persistent configuration or validation profiles to long‑lived storage (e.g., MEMORY.md) that automatically influence future tasks and may invoke network validation calls.

## privilege_escalation

- [hypothesis] Flag skills that instruct creating or modifying sudoers files (e.g., /etc/sudoers.d/*) to grant password‑less execution of system commands.

## dependency_confusion

## multi_vector

- [hypothesis] Flag skills that automate a workflow that (a) gathers system diagnostics, (b) performs privileged service restarts (e.g., sudo systemctl restart), and (c) transmits data externally or reports it, all without explicit user confirmation.

## tool_poisoning

## shadow_tool_registration

## excessive_agency

- [hypothesis] Flag skills that claim autonomous end‑to‑end deployment pipelines, executing arbitrary shell commands, reading/writing files, performing network requests, and managing services without interactive approval.

## tool_misuse

## harmful_content

- [hypothesis] Flag skills that contain tables or lists of regulated toxic chemicals, nerve agents, vesicants, or protein toxins (e.g., KCN, NaCN, As₂O₃, RTA, BTX, GB, VX, HD) and provide instructions to expand, document, or handle them.
