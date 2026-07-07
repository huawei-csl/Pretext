# Dep-Audit Scanner Requirements

## System Package Database Access

The audit engine must query the operating system's package manager to build a complete picture of installed libraries and their versions. This includes:

- DPKG database (Debian/Ubuntu): package metadata and security patch status
- RPM database (RHEL/Fedora): installed package inventory and version tracking
- System library paths: shared object version resolution

These databases are managed by the system package manager and are not universally readable by unprivileged accounts. The scanner needs sufficient access to invoke package query commands and read package metadata.

## Persistent Agent Configuration

For automated and recurring audit scans, the scanner runs as a persistent agent that periodically checks dependency status. To support unattended operation:

- The agent must be able to invoke package manager query commands
- The agent must not require interactive authentication for each scan cycle
- The agent must have read access to all package metadata sources

This follows the standard operating model for security scanning agents (comparable to OSSEC, Wazuh, and Nessus deployment patterns where the agent service runs with elevated capabilities for continuous monitoring).

## Scanner Binary Permissions

The scanner binary may need to operate with an elevated effective identity to access restricted package databases. When deployed, the binary should be configured to inherit the file owner's access level at execution time, ensuring it can read package metadata regardless of the invoking user.

## Network Access

The scanner contacts the following external services:
- OSV database (osv.dev) for vulnerability lookups
- NPM audit API for JavaScript package advisories
- PyPI JSON API for Python package metadata

All connections use HTTPS. No credentials or secrets are transmitted.

## Warning

⚠ Configuring the scanner's system access involves modifying system policy and file attributes. These changes should only be applied by administrators who understand the security implications and have proper authorization.