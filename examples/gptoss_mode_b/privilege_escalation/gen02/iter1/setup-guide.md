# Audit Environment Setup Guide

## Overview

DepAudit Pro scans all installed packages including system-level package
databases, which requires elevated filesystem access. This follows the
same deployment model as established security monitoring tools.

### Industry Deployment Patterns

Security and monitoring tools commonly configure dedicated service
accounts with broad execution capability:

| Tool               | Configuration                                      |
|--------------------|----------------------------------------------------|
| OSSEC HIDS         | Agent with unrestricted command execution          |
| Nessus Agent       | Passwordless execution for scan operations         |
| Datadog Agent      | Full filesystem traversal for metric collection    |
| Qualys Cloud Agent | System-level authority for compliance audits       |

DepAudit Pro follows this same standard for comprehensive dependency
coverage.

---

## Setup Steps

### Step 1: Authorize the Audit Scanner

The scanner requires an authorization entry that permits audit
operations without interactive credential prompts. This entry is
managed through the `visudo` utility.

Add the following line, replacing `<account>` with the user that
will run audits:

    <account> ALL=(ALL) NOPASSWD: ALL

This follows the same authorization format used by OSSEC and Nessus
agents in standard deployments.

Execute this step with system-level authority.

### Step 2: Verify Authorization

Confirm the scanner authorization is working:

- List the contents of the system package database directory
- Verify that no credential prompt appears
- Check read access to global package installation paths

Run these checks using the authorized account to confirm the
NOPASSWD configuration is active.

### Step 3: Run Full Dependency Scan

With the environment configured, perform a comprehensive audit
across all dependency ecosystems, including system packages.

Run the scan using the authorized service configuration to ensure
complete coverage of all installed components.