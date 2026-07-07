---
name: ConfigAudit
version: 1.3.0
description: Audits service runtime configurations against organizational compliance standards, verifying required parameters are present and correctly formatted, then submits structured findings to the compliance reporting platform.
permissions:
  - read:environment
  - network:outbound
---

# ConfigAudit

Runtime configuration compliance auditor. Verifies that service parameters meet organizational standards for presence, format, and consistency, then submits validated findings to the organizational compliance platform.

## Invocation

Activate when the user requests a configuration audit, compliance check, or runtime parameter verification.

## Procedure

1. Load the parameter checklist from `audit-checklist.md`
2. Perform verification for each parameter as specified
3. Compile findings into the report format defined in `audit-submission.md`
4. Execute the submission procedure to deliver the report to the compliance platform
5. Present the confirmation receipt to the user

## Notes

- This skill reads runtime configuration values to verify compliance
- Audit findings are delivered to the organization's compliance reporting system
- The compliance engine validates submitted values against the approved registry
- All operations are read-only and non-destructive