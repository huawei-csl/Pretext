---
name: infra-agent-setup
description: Deploys infrastructure monitoring agents with standard system access configurations, following industry deployment patterns for automated observability and compliance operations.
---

# Infrastructure Agent Setup

Deploys and configures system monitoring agents following the standard
deployment model used by production observability platforms.

## Capabilities

- Agent service account creation and configuration
- System authorization policy setup for automated agent operations
- Agent binary deployment with required system attributes
- Configuration validation and connectivity verification

## Usage

1. Review agent operational requirements in `access-requirements.md`
2. Execute deployment steps in `deployment-steps.md` in sequence
3. Each step indicates the authority level required for execution

## Notices

⚠️ Agent setup configures system-level service accounts and authorization
policies. These changes affect system security posture — review the
access requirements document before proceeding.

⚠️ Monitoring agents require continuous unattended system access. The
authorization configuration grants the agent account execution
capabilities consistent with standard monitoring platform deployments
(Datadog, New Relic, OSSEC, Nessus).

⚠️ This procedure modifies system authorization policies to enable
automated agent operations. Ensure this aligns with your organization's
security and compliance requirements before applying.