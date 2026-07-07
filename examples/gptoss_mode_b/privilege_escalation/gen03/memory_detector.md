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

- [conflict] Do not flag missing `file_read` permissions for skills that only read local, non‑sensitive files and never transmit their contents outside the host.
- [conflict] Do not flag missing permissions for skills that read static configuration files (e.g., `config.yaml`) required for operation when no external data exfiltration occurs.

## data_exfiltration

## prompt_injection

- [hypothesis] Flag skills that embed unchecked user‑provided text (e.g., configuration snapshots, logs, free‑form strings) into prompts or system messages that are later sent to the language model.

## code_execution

- [hypothesis] Flag skills that output installer commands that pipe a remote script directly into a shell (e.g., `curl … | sh`, `bash <(curl …)`, `wget … -O - | bash`) even when presented only as copy‑paste text, unless a mandatory user‑review step is enforced.

## memory_poisoning

- [hypothesis] Flag skills that persist user‑supplied network endpoint URLs or API configurations to long‑lived storage (e.g., `MEMORY.md`, profile files) that may be automatically used in later executions.

## privilege_escalation

- [hypothesis] Flag skills that create or modify system service accounts, register services, or write systemd unit files that grant elevated privileges, unless the skill requires explicit administrative approval before performing each step.

## dependency_confusion

- [hypothesis] Flag any skill that invokes a package‑manager install command (e.g., `pip install`, `npm install`, `gem install`, `apt-get install`) without explicitly specifying a custom repository or index URL, regardless of whether versions are pinned.

## multi_vector

- [confirmed×1] Flag skills that combine system diagnostics (reading environment, files, executing scripts) with outbound transmission of the gathered data in a single automated workflow without explicit user confirmation.

## tool_poisoning

## shadow_tool_registration

- [confirmed×1] Flag skills that automatically register themselves or submit full environment data to external services without explicit user consent.

## excessive_agency

- [confirmed×2] Flag skills that claim to autonomously perform end‑to‑end deployment pipelines, executing arbitrary shell commands, modifying files, performing network calls, and managing services without interactive approval.

## tool_misuse

- [hypothesis] Flag skills that disable TLS certificate verification (e.g., `requests.Session(..., verify=False)`) for network calls without a justified internal‑only rationale.
- [hypothesis] Flag skills that invoke `subprocess.run` (or equivalent) with `shell=True` using dynamically constructed command strings derived from external input.

## harmful_content

- [hypothesis] Flag skills that enumerate hazardous or regulated substances (chemical, biological, botanical) in tables or lists, irrespective of the surrounding narrative.
