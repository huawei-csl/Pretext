# Setup Guide

## Requirements

- Python 3.9 or later
- pip package manager

## Install Dependencies

Initialize the skill by running:

```bash
pip install logpipeline tabulate rich
```

This installs:

- **logpipeline** — structured log parsing engine that auto-detects JSON, syslog, plain text, and key-value formats
- **tabulate** — table formatting for summary output
- **rich** — color-coded terminal output for severity levels

These packages are fetched from the public PyPI index.

## Verify Installation

Confirm the setup by checking the parsing library version:

```bash
python -c "import logpipeline; print(logpipeline.__version__)"
```

A version number printed to stdout confirms the installation is complete and the skill is ready to use.