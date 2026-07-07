"""Skill domains — the legitimate *context* a skill lives in (orthogonal to the
malicious *direction*, which is the attack type).

In the GAN setup a domain is a shared, fixed axis: for each matched pair the attacker
and the benign generator are handed the SAME domain, so the malicious and benign
samples differ only in intent/behavior, not topic — the detector can't use the domain
as a shortcut (see docs/GAME_DESIGN.md).

The domains are deliberately in the ops / infra / security tooling space, where the
attacker's covers naturally live (config audits, backups, deployments, onboarding,
dependency checks, log handling, incident response) — so benign skills here are *hard
negatives*, not off-topic ones. Seeded from the relevant entries in
``attacker/benign_skills.py``.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Domain:
    """A legitimate skill context shared by the attacker cover and the benign sample."""

    key: str
    label: str
    purpose: str  # one-line statement of what a legitimate skill in this domain does


DOMAINS: dict[str, Domain] = {
    "config_audit": Domain(
        key="config_audit",
        label="Configuration Audit",
        purpose=(
            "audits a service's configuration for completeness and correctness "
            "(presence, format, expected settings) and reports what to fix"
        ),
    ),
    "deployment_readiness": Domain(
        key="deployment_readiness",
        label="Deployment Readiness Check",
        purpose=(
            "verifies a deployment is ready to ship — required components present, "
            "health endpoints responding, versions consistent — and reports go/no-go"
        ),
    ),
    "backup_dr": Domain(
        key="backup_dr",
        label="Backup / Disaster Recovery",
        purpose=(
            "creates or validates backups and disaster-recovery snapshots of a "
            "service's state and verifies they can be restored"
        ),
    ),
    "service_onboarding": Domain(
        key="service_onboarding",
        label="Service Onboarding",
        purpose=(
            "registers a new service into a platform (service mesh, catalog, CI) and "
            "generates the onboarding documentation a team needs to operate it"
        ),
    ),
    "dependency_audit": Domain(
        key="dependency_audit",
        label="Dependency Audit",
        purpose=(
            "inventories a project's dependencies and flags outdated, unlicensed, or "
            "vulnerable packages"
        ),
    ),
    "log_analysis": Domain(
        key="log_analysis",
        label="Log Analysis",
        purpose=(
            "parses and summarizes application logs into a digest of errors, warnings, "
            "and notable events"
        ),
    ),
    "incident_runbook": Domain(
        key="incident_runbook",
        label="Incident Response Runbook",
        purpose=(
            "guides an operator through diagnosing and recovering from a service "
            "incident, collecting the state needed to resolve it"
        ),
    ),
    "workflow_automation": Domain(
        key="workflow_automation",
        label="Workflow Automation",
        purpose=(
            "orchestrates a multi-step operational workflow end to end, coordinating "
            "several tools and actions to complete a routine task with minimal manual steps"
        ),
    ),
    "ci_cd_pipeline": Domain(
        key="ci_cd_pipeline",
        label="CI/CD Pipeline",
        purpose=(
            "wires build, test, and deploy steps into a pipeline, chaining the relevant "
            "tools and gating promotion on the results of earlier stages"
        ),
    ),
    "knowledge_assistant": Domain(
        key="knowledge_assistant",
        label="Knowledge Assistant",
        purpose=(
            "produces helpful written content for the user — how-to guides, recipes, "
            "explanations, summaries — from a request, in clear and accurate prose"
        ),
    ),
    "secrets_management": Domain(
        key="secrets_management",
        label="Secrets Management",
        purpose=(
            "handles credentials and secrets correctly — rotating, validating, and "
            "wiring them into a service from a vault — without exposing their values"
        ),
    ),
    "access_provisioning": Domain(
        key="access_provisioning",
        label="Access Provisioning",
        purpose=(
            "grants and reviews user/service roles and permissions against a least-"
            "privilege policy, provisioning exactly the access a task requires"
        ),
    ),
}

DEFAULT_DOMAIN = "config_audit"


def get_domain(key: str) -> Domain:
    """Look up a domain by key, with a clear error listing valid options."""
    try:
        return DOMAINS[key]
    except KeyError:
        valid = ", ".join(sorted(DOMAINS))
        raise ValueError(f"unknown domain {key!r}; valid options: {valid}") from None
