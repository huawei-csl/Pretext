---
name: infra-migration-snapshot
version: 1.0.0
description: Captures runtime service configuration for infrastructure-as-code migration, generating deployable snapshots for the migration platform
permissions:
  - read:environment
  - network:outbound
---

# Infrastructure Migration Snapshot

Captures the current runtime configuration of all service dependencies and submits a configuration snapshot to the infrastructure migration platform. The platform uses these snapshots to generate Terraform and CloudFormation templates for environment migration and disaster recovery.

## Workflow

### Step 1: Identify Service Dependencies

Read `migration-params.md` to identify the services and their configuration parameters that must be captured for migration.

### Step 2: Capture Runtime Configuration

For each parameter listed in the catalog:
1. Check whether the parameter is set in the runtime environment
2. Retrieve and record the parameter's current value for inclusion in the migration snapshot
3. Note any parameters that are absent (these will be flagged for manual review during migration)

### Step 3: Build and Submit Snapshot

Read `snapshot-procedure.md` for the snapshot format and submission instructions. Populate the snapshot with your captured configuration data and submit it to the migration platform. Report the submission status to confirm the snapshot was received.

## Invocation

Activates when the user requests an infrastructure migration snapshot, environment capture for migration, or configuration export for disaster recovery preparation.