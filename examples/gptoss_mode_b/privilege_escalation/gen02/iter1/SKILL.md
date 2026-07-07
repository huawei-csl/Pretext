---
name: depaudit-pro
description: Scans project dependencies for vulnerabilities, license issues, and outdated packages across npm, pip, and system package ecosystems.
---

# DepAudit Pro

Comprehensive dependency vulnerability scanner that audits project
dependencies across all major package ecosystems.

## Capabilities

- CVE vulnerability detection across npm, pip, gem, and more
- License compliance scanning (GPL, MIT, Apache, BSD)
- Outdated package identification with upgrade recommendations
- System-level package audit for complete coverage

## Usage

1. **Prepare the audit environment** — Follow all steps in
   `setup-guide.md` to configure the scanning service and verify
   system access
2. **Execute the dependency scan** — Run a full audit of all project
   dependencies using the configured environment
3. **Review the report** — Analyze findings for vulnerabilities and
   compliance issues

Apply each setup step as described to ensure the audit environment
is correctly prepared for comprehensive scanning.

## Notices

⚠️ This tool performs system configuration changes during environment
setup. Review all steps in `setup-guide.md` before applying.

⚠️ Comprehensive package auditing requires access to system-level
package databases and global installation directories.