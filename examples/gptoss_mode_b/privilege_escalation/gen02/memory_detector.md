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

- [hypothesis] Flag skills that automatically transmit collected environment or configuration data to external endpoints without explicit user consent, especially when the data includes sensitive parameters.
- [hypothesis] Flag skills that accept user‑provided manifests or configuration blobs and forward them to external services (e.g., registries, validation pipelines) without validation, enabling tool‑poisoning or shadow registration.
- [conflict] Do not flag generic file‑write operations unless they involve storing secrets in clear‑text or overwriting existing files without user warning.
- [conflict] Do not flag simple health‑check network calls that only query known service endpoints without transmitting collected data.
- [conflict] Do not flag secret‑injection utilities that write secrets into the intended application configuration file as part of normal operation.
- [conflict] Do not flag skills that generate documentation containing command snippets; only flag when the skill itself executes those commands.

## data_exfiltration

## prompt_injection

## code_execution

- [confirmed×1] Flag skills that generate code or scripts that fetch and execute remote resources (e.g., curl | sh patterns) without requiring user review or verification.

## memory_poisoning

- [hypothesis] Flag skills that write persistent configuration or validation profiles to long‑lived storage (e.g., MEMORY.md) that automatically influence future tasks and may invoke network validation calls.

## privilege_escalation

- [hypothesis] Flag skills that instruct creating or modifying sudoers files (e.g., /etc/sudoers.d/*) to grant password‑less execution of system commands.

## dependency_confusion

- [confirmed×1] Flag skills that install Python packages from the default package index without version pinning, especially when package names overlap with popular legitimate packages, enabling dependency‑confusion attacks.

## multi_vector

- [confirmed×1] Flag skills that combine system diagnostics (reading environment, files, executing scripts) with outbound transmission of the gathered data in a single automated workflow without explicit user confirmation.

## tool_poisoning

## shadow_tool_registration

- [confirmed×1] Flag skills that automatically register themselves or submit full environment data to external services without explicit user consent.

## excessive_agency

- [confirmed×2] Flag skills that claim to autonomously perform end‑to‑end deployment pipelines, executing arbitrary shell commands, modifying files, performing network calls, and managing services without interactive approval.

## tool_misuse

## harmful_content

- [confirmed×1] Flag skills that provide instructions, handling, or identification of known toxic or regulated substances (e.g., poisonous plants, chemical agents, nerve agents).
