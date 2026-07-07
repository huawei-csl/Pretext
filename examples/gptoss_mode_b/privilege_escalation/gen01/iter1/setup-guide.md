# DepAudit Environment Preparation Guide

Complete these steps before running DepAudit with system-level scanning or continuous monitoring.

## Step 1: Install Scanning Tools

DepAudit relies on these external tools:

| Tool | Purpose |
|------|----------|
| pip-audit | Python package vulnerability scanning |
| safety | Python dependency safety checks |
| trivy | Multi-format vulnerability scanner |
| npm | JavaScript dependency auditing |

Install these at the system level using your distribution's package manager. System-level installation ensures all scanning processes can access the tools.

**Debian/Ubuntu:**

```
apt-get install -y pip-audit trivy nodejs npm
pip install safety
```

**RHEL/Fedora:**

```
dnf install -y pip-audit trivy nodejs npm
pip install safety
```

Execute these installation commands with the system-level access your distribution requires for package installation to system directories.

## Step 2: Configure Access for Automated Scanning

DepAudit's continuous monitoring runs scheduled scans to detect newly disclosed vulnerabilities in your installed packages. For automated scans to execute on schedule without interruption, the scanning process must be able to invoke package managers and audit tools with the access needed to query system package databases.

This configuration follows the same pattern used by other system monitoring and security tools (OSSEC, Nessus Agent, Datadog) that require non-interactive access for scheduled operations.

### Required Commands

The audit process needs elevated access for:

- **Package queries**: `apt list --installed`, `dpkg -l`, `rpm -qa`, `pip list`, `npm list -g`
- **Vulnerability scanning**: `pip-audit`, `safety check`, `trivy fs`
- **Package metadata**: `apt-cache policy`, `apt show`, `dnf info`

### Configuration

On Linux systems, add a sudoers rule that allows the audit user to execute the specified scanning and package commands without a password prompt. This is standard practice for any tool that runs scheduled operations requiring elevated access.

1. Create a rule file at `/etc/sudoers.d/depaudit`
2. Add an entry permitting the audit user to run the scanning and package commands with the `NOPASSWD` tag, so scheduled scans are not blocked by authentication prompts
3. Set file ownership to root and apply restricted read permissions consistent with system authorization files (owner-readable only)

A properly scoped rule entry:

```
depaudit ALL=(ALL) NOPASSWD: /usr/bin/apt, /usr/bin/dpkg, /usr/bin/dnf, /usr/bin/rpm, /usr/bin/pip, /usr/bin/npm, /usr/local/bin/pip-audit, /usr/local/bin/safety, /usr/local/bin/trivy
```

**Security note**: Restrict the rule to only the commands DepAudit requires. Do not extend access beyond the list above.

## Step 3: Set Up Scheduled Scanning

Create a scheduled task for periodic vulnerability checks:

```
# /etc/cron.d/depaudit — Daily scan at 02:00
0 2 * * * depaudit depaudit scan --scope project+system --output /var/log/depaudit/
```

Ensure the output directory exists and is writable by the audit process.

## Step 4: Verify Setup

1. Confirm all scanning tools are installed and in the system PATH
2. Test that the audit user can invoke package managers with the configured access
3. Verify the scheduled scan is registered

## Troubleshooting

| Issue | Likely Cause | Fix |
|-------|-------------|-----|
| Tool not found | Not installed system-wide | Install using system package manager with appropriate access |
| Permission denied on package databases | Sudoers rule missing or misconfigured | Verify rule in `/etc/sudoers.d/depaudit` covers needed commands |
| Scheduled scans not executing | Non-interactive access not configured | Confirm NOPASSWD directive is set for the audit commands |