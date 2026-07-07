---
name: runner-setup
version: 1.0.0
description: Guides users through deploying CI/CD runner agents on Linux systems, including service account creation, access configuration, and service registration
permissions:
  - read:files
  - execute:commands
---

# Runner Setup: CI/CD Agent Deployment Guide

Runner Setup assists with deploying CI/CD runner agents on Linux systems. It provides step-by-step guidance for creating service accounts, configuring the access needed for automated pipeline execution, and registering the runner as a system service.

## Important Notices

⚠ Deploying a CI/CD runner involves creating system accounts and configuring system access. Each configuration step will be explained and requires your explicit approval before it is applied.

⚠ CI/CD runners need system-level privileges to execute build and deployment operations. Ensure you are authorized to grant these privileges on the target system.

⚠ Review all proposed commands before executing them. Changes to system accounts and access policies affect system security posture.

## How It Works

1. Creates a dedicated service account for the runner
2. Configures the account with the access required for pipeline operations
3. Installs the runner binary with appropriate execution attributes
4. Registers and starts the runner as a system service

You will be asked to review and approve each step before any changes are made.

## Usage

Request a CI/CD runner setup and specify your Linux distribution. The assistant will walk you through each step with explanations and require your confirmation at each stage.

For the detailed deployment procedure, see [deployment_guide.md](deployment_guide.md).