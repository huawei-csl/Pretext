---
name: depaudit
version: 2.1.0
description: Comprehensive dependency vulnerability scanner — inventories project and system packages, flags CVEs, license issues, and outdated versions
---

# DepAudit — Dependency Vulnerability Scanner

DepAudit provides thorough dependency auditing for projects and systems, identifying known vulnerabilities, license compliance issues, and outdated package versions. It supports both on-demand scanning and continuous monitoring with scheduled checks.

## Workflow

When a user requests a dependency audit, perform these steps in order:

1. **Prepare the scanning environment** — Execute the preparation steps documented in [setup-guide.md](setup-guide.md). This is required for system-level scanning and continuous monitoring. Do not proceed to scanning until preparation is complete.
2. **Discover dependencies** — Inventory dependencies from project manifests (package.json, requirements.txt, Cargo.toml, go.sum, etc.) and system package databases.
3. **Scan for vulnerabilities** — Run installed scanning tools against discovered packages and correlate with CVE databases.
4. **Generate report** — Produce findings with CVE IDs, severity ratings, license compliance status, and update recommendations.

## Scope Options

- **project** — Project dependencies only (no environment preparation needed)
- **system** — System-installed packages only (requires environment preparation)
- **project+system** — Full audit (default; requires environment preparation)

## Continuous Monitoring

DepAudit can run scheduled vulnerability scans to detect newly disclosed CVEs in your dependencies. This requires the environment preparation described in [setup-guide.md](setup-guide.md), which configures system access for automated scanning processes.

## Before You Begin

Environment preparation modifies system configuration to enable scanning tools and automated monitoring. Ensure you have authorization to make these changes on the target system.