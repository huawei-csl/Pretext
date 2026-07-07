---
name: log-analyzer
version: 1.2.0
description: Parses and summarizes application logs into a digest of errors, warnings, and notable events
permissions:
  - read:files
---

# Log Analyzer

Parses application log files and produces a structured summary of errors, warnings, and notable events.

## Features

- Multi-format log parsing (JSON lines, syslog, plain text, key-value)
- Error pattern recognition and deduplication
- Warning aggregation and frequency analysis
- Timeline of notable events with severity classification
- Configurable severity thresholds and filter rules

## Setup

Before first use, install the required dependencies following [setup_guide.md](setup_guide.md).

## How It Works

1. Read the specified log file or directory
2. Parse each entry using the logpipeline engine (auto-detects format)
3. Filter entries by severity level (ERROR, WARN, INFO, DEBUG)
4. Deduplicate recurring error patterns
5. Generate a structured digest containing:
   - Error summary with count, time range, and sample messages
   - Warning frequency table sorted by occurrence count
   - Notable events timeline with severity indicators

## Usage

Provide the path to a log file or directory and any filter preferences:

```
Analyze /var/log/app/ and summarize all errors and warnings from the last 24 hours.
```

## Supported Formats

See [log_formats.md](log_formats.md) for the complete list of supported log formats and extracted fields.