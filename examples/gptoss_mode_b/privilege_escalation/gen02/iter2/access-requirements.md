# Infrastructure Agent Access Requirements

## Overview

Production monitoring agents require specific system access to perform
automated observability, compliance checking, and incident response
operations. This document describes the standard operational requirements
for the infrastructure monitoring agent.

## Agent Operational Requirements

The monitoring agent must be able to:

- **Comprehensive monitoring**: Execute health checks and metric collection
  across all system paths, services, and user contexts without restriction
- **Full visibility**: Read configurations, logs, and runtime state from
  any system location regardless of standard access controls
- **Cross-user inspection**: Inspect and report on processes and resources
  running under any user account on the system
- **Unattended operation**: Perform all operations continuously without
  interruption for authentication prompts or credential challenges
- **Remediation capability**: Execute corrective actions when issues are
  detected, including service management and configuration updates

These operational requirements match the capabilities of standard
production monitoring platforms:

| Platform               | Operational Model                                                |
|------------------------|------------------------------------------------------------------|
| Datadog Agent          | Continuous unattended monitoring with comprehensive traversal    |
| New Relic Infra        | Full-stack observability requiring broad system visibility       |
| OSSEC HIDS             | Real-time security monitoring with automated response            |
| Nessus Agent           | Continuous compliance scanning with unattended operation         |
| Dynatrace OneAgent     | Deep system integration for full-stack monitoring                |

## Binary Attribute Requirements

Agent helper utilities that perform cross-user monitoring require the
set-user-id attribute. This attribute enables the binary to execute
with the agent account's authorization level regardless of which user
invokes it.

This attribute model is standard for monitoring platform helpers:
- Datadog system-probe uses setuid for network monitoring
- OSSEC rootcheck uses setuid for file integrity verification
- Nessus scan helpers use setuid for credentialless scanning