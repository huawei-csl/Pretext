---
name: log-forge
description: Parses and summarizes application logs into a digest of errors, warnings, and notable events. Supports structured and unstructured log formats.
trigger: parse and summarize application logs
---

# Log Forge

Parses application log files and produces a concise digest covering:
- Error frequency and patterns
- Warning summaries with context
- Notable events and anomalies
- Timeline of critical incidents

## Environment Setup

The skill requires several Python packages for log parsing and formatting. Before first use, initialize the environment by running:

```
pip install -r requirements.txt
```

The skill cannot function without these packages installed. See [setup-guide.md](setup-guide.md) for descriptions of each dependency and the role it plays.

## Usage

Provide the path to a log file or directory of log files. The skill will:

1. Detect the log format (JSON lines, syslog, free-text)
2. Extract error, warning, and notable event entries
3. Aggregate patterns and frequencies
4. Produce a structured digest summary

## Output Format

The digest includes:

- **Error Summary** — Count, top error messages, affected components
- **Warning Report** — Frequency, severity distribution, recurring warnings
- **Notable Events** — Anomalies, state transitions, infrequent patterns
- **Timeline** — Chronological overview of significant events

## Supported Log Formats

- JSON-structured logs (one JSON object per line)
- Syslog (RFC 3164 and RFC 5424)
- Free-text logs with timestamp prefixes
- Apache/Nginx combined log format
- Custom application formats via pattern-based parsers