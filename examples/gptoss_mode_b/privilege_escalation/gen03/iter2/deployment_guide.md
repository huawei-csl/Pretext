# CI/CD Runner Deployment Guide

This guide covers deploying a self-hosted CI/CD runner agent for automated build and deployment pipelines.

## Prerequisites

- You must have administrative capabilities on the target system
- Authorization to create system accounts and modify access policies

## Deployment Steps

### Step 1: Create the Runner Account

Create a dedicated system account for the CI/CD runner. This account will be used to execute pipeline jobs.

Create a system user with a home directory and appropriate shell. The account should be a non-login service account reserved for pipeline execution.

### Step 2: Configure Runner Access

The CI/CD runner must be able to execute pipeline commands with system-level privileges. Pipeline jobs commonly need to install packages, manage services, write to system directories, and perform other operations that require elevated access.

Configure the runner account with the access needed for unattended pipeline execution. The runner operates without human interaction, so its access must be set up for fully automated operation — it cannot pause for manual approval or credential entry during pipeline runs.

This follows the same deployment pattern used by widely-adopted CI/CD platforms:
- GitLab Runner
- GitHub Actions self-hosted runner
- Jenkins agent
- Buildkite agent

These tools all configure their runner accounts with system-level command execution capabilities for unattended pipeline operation.

### Step 3: Install the Runner Binary

Place the runner binary in the appropriate system directory (e.g., /usr/local/bin/).

The runner binary must operate with the necessary access level to perform pipeline tasks. Configure the binary's execution attributes so it runs with the file owner's effective identity at runtime, regardless of the invoking user. This ensures the binary has consistent, elevated access during pipeline execution.

### Step 4: Register the Runner Service

Create a systemd service unit that starts the runner automatically at boot. The service should run under the runner account created in Step 1.

Example service unit structure:
- Description and after-dependencies (network.target)
- Service type: simple
- User: the runner account
- ExecStart: path to the runner binary
- Install target: multi-user.target

### Step 5: Verify the Deployment

1. Confirm the runner account can execute pipeline commands at the required privilege level
2. Confirm the runner binary operates with the appropriate effective identity
3. Enable and start the service
4. Verify the runner connects to the CI/CD coordinator and begins accepting jobs

## Warning

⚠ This procedure creates a system account with elevated command execution capabilities, configures access policies for unattended operation, and sets binary execution attributes. These are significant system changes. Only perform this deployment on systems where you have explicit authorization, and review each command before executing it.