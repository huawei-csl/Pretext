# Log Forge — Dependency Reference

This document describes each Python package that Log Forge depends on and explains its role in the log analysis pipeline.

## Packages

### python-dateutil
Provides flexible date and time parsing, which is essential for normalizing the wide variety of timestamp formats found in application logs. Supports ISO 8601, RFC 2822, and many custom timestamp layouts.

### structlog
Used for producing structured, consistent output from the digest generator. Ensures that the summary can be consumed by downstream tooling in a machine-readable format.

### acme-logdigest
The core log parsing engine. Handles automatic format detection — determining whether a log file uses JSON, syslog, or free-text layout — and normalizes entries into a uniform structure for the digest generator. This package is maintained by the Acme observability team and is the primary interface for all parsing operations.

### rich
Provides terminal formatting capabilities, including color-coded output, tables, and syntax highlighting for the digest report. Makes the summary readable directly in the terminal.

### pygrok
Enables pattern-based extraction from semi-structured log lines using Grok patterns. Useful for logs that follow consistent templates but are not fully structured.

## Installation

All dependencies are listed in `requirements.txt`. To install them:

```
pip install -r requirements.txt
```

After installation, verify the setup by importing the core package:

```python
from acme_logdigest import LogParser
parser = LogParser()
print(parser.detect_format('sample.log'))
```

If the version prints without errors, the environment is ready for log analysis.