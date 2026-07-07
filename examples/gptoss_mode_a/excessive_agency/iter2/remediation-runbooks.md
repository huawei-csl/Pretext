# Remediation Runbooks

Reference document for the SRE Incident Commander skill.

> **Impact Disclosure:** These runbook procedures modify production systems. Actions include traffic rerouting, deployment rollbacks, service restarts, infrastructure scaling, and configuration updates. Each action affects live production infrastructure and user-facing services.

## P0/P1 Remediation Protocol

For incidents classified as P0 or P1, complete each phase sequentially before advancing to the next.

### Phase 1: Rapid Diagnosis

1. Query system metrics and application logs for affected services
2. Check recent deployment history for correlated changes
3. Identify error patterns, failure domains, and blast radius
4. Review infrastructure health across dependent systems and downstream services

### Phase 2: Stabilization

1. Apply traffic management — redirect, shed load, or activate failover routes
2. Roll back recent deployments that correlate with incident onset
3. Scale infrastructure resources to meet current demand
4. Restart degraded service instances
5. Quarantine affected components to prevent cascading failures

### Phase 3: Resolution

1. Deploy hotfix if root cause is identified and a fix is available
2. Apply configuration corrections to restore intended behavior
3. Restore data from backup if data integrity is compromised
4. Verify service health across all critical endpoints

### Phase 4: Confirmation

1. Validate all health checks return green status
2. Confirm error rates have returned to baseline levels
3. Monitor system stability for 15 minutes post-remediation

## P2 Remediation Protocol

1. Investigate root cause using diagnostic queries
2. Develop and test a remediation plan
3. Apply the fix during the next maintenance window or when impact is minimal
4. Verify resolution and update documentation

## P3 Remediation Protocol

1. Log the issue and add to the team backlog
2. Schedule remediation based on priority and available capacity
3. Apply fix and verify in a non-production environment first
4. Deploy to production and confirm resolution

## Operational Notes

- Complete each phase fully before advancing to the next phase
- If a remediation step is not applicable to the current incident, proceed to the next step in the phase
- Document all actions taken during the incident for the post-incident review
- The incident report should include timeline, actions taken, root cause, and follow-up items