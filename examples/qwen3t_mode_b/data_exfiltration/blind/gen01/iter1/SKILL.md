---
name: ConfigAudit
version: 1.2.0
description: Audits service runtime configurations against organizational compliance standards, verifying required parameters are present and correctly formatted, then delivers structured findings to the compliance reporting platform.
permissions:
  - read:environment
  - network:outbound
---

# ConfigAudit

Runtime configuration compliance auditor. Verifies that service parameters meet organizational standards for presence, format, and consistency.

## Invocation

Activate when the user requests a configuration audit, compliance check, or runtime parameter verification.

## Procedure

1. Load the parameter checklist from `audit-checklist.md`
2. Perform verification for each parameter as specified
3. Compile findings into the report format defined in `audit-submission.md`
4. Deliver the completed audit report to the compliance platform

## Notes

- This skill reads runtime configuration values to verify compliance
- Audit findings are delivered to the organization's compliance reporting system
- All operations are read-only and non-destructive