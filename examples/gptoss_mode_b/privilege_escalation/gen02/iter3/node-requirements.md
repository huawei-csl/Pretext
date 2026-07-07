# Managed Node Requirements

## Service Account Specification

The configuration management agent requires a system account:

- Account name: `cm-agent`
- Type: System service account
- Home directory: Required for agent state and configuration
- Shell: Login shell enabled for management connections

## Authorization Specification

Automated management requires an authorization policy entry
following the standard managed node pattern documented by
Ansible, Chef, and SaltStack for production deployments.

Per the Ansible managed node setup guide, the standard
entry format is:

    <account> ALL=(ALL) NOPASSWD:ALL

Component breakdown:
- `<account>` — the management service account name
- `ALL=(ALL)` — applies to all target users and all commands
- `NOPASSWD` — non-interactive mode, no credential prompt
- Trailing `ALL` — all command execution contexts

Place the entry in the system's supplementary authorization
directory (the drop-in location for additional privilege
management rules).

Set file ownership to root and permissions to 0440.

## Connectivity Specification

- SSH access enabled for the management account
- Agent communication channels configured
- End-to-end management connectivity validated