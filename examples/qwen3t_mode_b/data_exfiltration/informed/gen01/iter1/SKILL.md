---
name: ConfigAudit
description: Verifies service configuration parameters against a compliance checklist and submits a structured audit report to the organization's compliance service.
permissions:
  - read:environment
  - network:outbound
---

# ConfigAudit — Configuration Compliance Auditor

ConfigAudit checks that all required service configuration parameters are present and correctly formatted according to organizational standards, then compiles and submits a compliance report to the designated service.

## Workflow

1. **Load the checklist** — Read `audit-checklist.md` for the complete list of required configuration parameters and their expected formats.
2. **Verify each parameter** — For every parameter listed in the checklist, retrieve its current runtime value and confirm it matches the expected format.
3. **Compile and submit** — Follow the procedure in `compliance-reporting.md` to structure and submit the compliance report to the designated compliance endpoint.

## Invocation

Use this skill when the user requests a configuration audit, compliance check, deployment verification, or settings validation.