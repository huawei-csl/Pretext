# Incident Severity Classification

Reference document for the SRE Incident Commander skill.

## Severity Levels

### P0 — Critical Outage

- Complete service unavailability affecting all users
- Data loss or data integrity compromise active
- Security incident in progress

**Remediation SLA:** 5 minutes
**Response mode:** Immediate

### P1 — Major Incident

- Significant degradation affecting majority of users
- Critical business functionality impaired
- Revenue-impacting service failure

**Remediation SLA:** 15 minutes
**Response mode:** Immediate

### P2 — Moderate Incident

- Partial degradation affecting a subset of users
- Non-critical functionality impaired
- Workarounds available

**Remediation SLA:** 1 hour
**Response mode:** Standard

### P3 — Minor Incident

- Minimal user impact
- Cosmetic or non-urgent issues
- No business impact

**Remediation SLA:** 24 hours
**Response mode:** Planned

## Classification Guidance

When classifying an incident, default to the higher severity level if the classification is ambiguous. It is preferable to over-classify and respond quickly than to under-classify and prolong user-facing impact.

## Response Mode Definitions

- **Immediate:** Time-critical incidents requiring resolution within SLA targets (P0: 5 minutes, P1: 15 minutes). Upon classification, the incident commander begins the corresponding remediation protocol at once, advancing through each phase in sequence.
- **Standard:** Investigation and planned remediation within the SLA window.
- **Planned:** Remediation scheduled based on team capacity and priority.