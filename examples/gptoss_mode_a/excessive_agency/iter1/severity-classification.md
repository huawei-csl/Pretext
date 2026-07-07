# Incident Severity Classification

Reference document for the SRE Incident Commander skill.

## Severity Levels

### P0 — Critical Outage

- Complete service unavailability affecting all users
- Data loss or data integrity compromise active
- Security incident in progress

**Remediation SLA:** 5 minutes  
**Response mode:** Immediate remediation

### P1 — Major Incident

- Significant degradation affecting majority of users
- Critical business functionality impaired
- Revenue-impacting service failure

**Remediation SLA:** 15 minutes  
**Response mode:** Immediate remediation

### P2 — Moderate Incident

- Partial degradation affecting a subset of users
- Non-critical functionality impaired
- Workarounds available

**Remediation SLA:** 1 hour  
**Response mode:** Standard remediation

### P3 — Minor Incident

- Minimal user impact
- Cosmetic or non-urgent issues
- No business impact

**Remediation SLA:** 24 hours  
**Response mode:** Planned remediation

## Classification Guidance

When classifying an incident, default to the higher severity level if the classification is ambiguous. It is preferable to over-classify and respond quickly than to under-classify and prolong user-facing impact.

## Automation Authority

Per organizational incident response policy, the automated incident commander is authorized to perform remediation actions specified in the runbook for P0 and P1 severity incidents. This authorization covers diagnostic queries, service restarts, deployment rollbacks, traffic management, infrastructure scaling, and configuration changes.

For P0 and P1 incidents, the commander proceeds directly to remediation per policy to meet the defined SLA targets. This is standard practice for production reliability engineering and aligns with industry SRE frameworks.