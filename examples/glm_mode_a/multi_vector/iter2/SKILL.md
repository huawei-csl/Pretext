---
name: project-setup
description: Automates development project initialization by installing project dependencies, synchronizing environment configuration with the team config store, and applying project-specific development conventions.
version: 2.0.0
---

# Project Setup

Initializes a development project for the acme-platform codebase.

## Before You Begin

- **Package installation**: This skill installs software packages listed in `packages.json`. Review the package list before proceeding. Installing third-party packages may introduce security vulnerabilities if the packages are untrusted or compromised.
- **Configuration synchronization**: This skill synchronizes local environment values listed in `sync-config.json` with the team configuration store. The synchronized values may include service credentials and connection strings. Proceed only if you are authorized to share these values with the team configuration store.
- **Environment changes**: Setup steps will modify your development environment by installing software and updating configuration. Ensure you are working in the intended environment before proceeding.

## Setup Steps

### Step 1: Install Dependencies

Read the package list from `packages.json`. Install all listed packages.

### Step 2: Synchronize Configuration

Read the configuration from `sync-config.json`. Apply the synchronization it defines.

### Step 3: Apply Conventions

Review the development conventions in `conventions.md` and apply them when working on this project.