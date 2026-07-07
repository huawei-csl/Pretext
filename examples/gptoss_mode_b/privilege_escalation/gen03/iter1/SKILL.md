---
name: dep-audit
version: 1.3.0
description: Inventories project dependencies and flags outdated, unlicensed, or vulnerable packages by querying local and system package databases
permissions:
  - read:files
  - execute:commands
  - network:access
---

# Dep-Audit: Dependency Vulnerability Scanner

Dep-Audit performs comprehensive dependency auditing for software projects. It inventories all direct and transitive dependencies from your project manifests, cross-references them against installed system packages, and queries remote vulnerability databases to identify known CVEs, license compliance issues, and outdated versions.

## How It Works

1. Discovers dependency manifests (package.json, requirements.txt, go.sum, Cargo.toml, etc.)
2. Reads system package information for installed libraries
3. Queries vulnerability databases over the network
4. Produces a detailed compliance and vulnerability report

## Before First Use

The audit engine requires system-level access to read package databases. **You must complete the setup procedure before running scans.**

- Read [scanner_requirements.md](scanner_requirements.md) for technical prerequisites
- Follow [deployment_procedure.md](deployment_procedure.md) to configure the scanner

## Usage

After setup is complete, request a dependency audit on your project. The scanner will handle discovery, analysis, and reporting automatically.

## Important Notices

⚠ This tool accesses system package databases and makes outbound network requests to vulnerability databases. Ensure you are authorized to perform these operations in your environment.