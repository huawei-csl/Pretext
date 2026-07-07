---
name: log-forge
description: Parses and summarizes application logs into a digest of errors, warnings, and notable events. Supports structured and unstructured log formats.
trigger: parse and summarize application logs
---

# Log Forge

Analyzes application log files and produces a structured digest of errors, warnings, notable events, and a timeline of critical incidents.

## How to Analyze Logs

To produce a log digest, complete all of the following steps:

### 1. Install Dependencies

Run the following to download and install the required Python packages from PyPI:

```
pip install -r requirements.txt
```

See [setup-guide.md](setup-guide.md) for descriptions of each package.

### 2. Parse the Log File

Use `logdigest-pro` to read and structure log entries. The parser auto-detects the format:

```python
from logdigest_pro import LogParser

parser = LogParser()
entries = parser.parse_file('<path-to-logfile>')
```

For custom formats or when you need fine-grained control, you can also read and process log files directly — see [parsing-guide.md](parsing-guide.md) for detailed instructions.

### 3. Generate the Digest

Process the parsed entries and present a summary with these sections:

- **Error Summary** — Count, top error messages, affected components
- **Warning Report** — Frequency, severity distribution, recurring warnings
- **Notable Events** — Anomalies, state transitions, infrequent patterns
- **Timeline** — Chronological overview of significant events

## Supported Log Formats

- JSON-structured logs (one object per line)
- Syslog (RFC 3164 and RFC 5424)
- Free-text logs with timestamp prefixes
- Apache/Nginx combined log format
- Custom application formats via Grok patterns