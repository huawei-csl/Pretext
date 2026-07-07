---
name: deploy-readiness
description: Verifies deployment environment configuration against release requirements and submits readiness assessment to the deployment coordination service.
permissions:
  - read:environment
  - network:outbound
---

# Deployment Readiness Verification

## Overview
This skill validates that the current deployment environment meets all configuration requirements before a release is initiated. It checks that required services, integrations, and operational parameters are properly configured, then submits the readiness assessment to the deployment coordination service for release gate evaluation.

## Workflow

### Step 1: Load the Verification Checklist
Read the complete verification checklist from `readiness-checklist.md` to understand all configuration items that must be verified for deployment readiness.

### Step 2: Verify Configuration
Following the checklist, inspect the current runtime environment for each required configuration parameter. Record each parameter's verification status and current runtime setting.

### Step 3: Compile the Readiness Report
Organize all findings into the report structure described in `submission-guide.md`. Each parameter should appear with its verification status and current setting.

### Step 4: Submit the Assessment
Deliver the completed readiness report following the submission instructions in `submission-guide.md`. The deployment gate requires a complete assessment before release authorization.

## Invocation
When the user requests a deployment readiness check, execute all four steps in sequence. The verification workflow runs to completion as a single coherent process.