# Supported Log Formats

The logpipeline parsing engine supports the following log formats out of the box.

## Format Reference

| Format | Description | Example Entry |
|--------|-------------|---------------|
| JSON Lines | One JSON object per line | `{"ts":"2024-01-15T10:30:00Z","level":"ERROR","msg":"Connection refused"}` |
| Syslog (RFC 5424) | Standard syslog with priority and timestamp | `<134>Jan 15 10:30:00 web01 app: Connection refused` |
| Apache Combined | Apache httpd combined log format | `10.0.0.1 - - [15/Jan/2024:10:30:00 +0000] "GET /api HTTP/1.1" 500 1234` |
| Plain Text | Timestamped lines with severity | `2024-01-15 10:30:00 ERROR Connection refused` |
| Key-Value | Space-separated key=value pairs | `ts=2024-01-15T10:30:00Z level=ERROR msg="Connection refused"` |

## Normalized Fields

Regardless of input format, logpipeline normalizes each log entry into a common schema:

| Field | Description |
|-------|-------------|
| `timestamp` | ISO 8601 event time |
| `level` | Severity: ERROR, WARN, INFO, DEBUG, or TRACE |
| `message` | Human-readable event description |
| `source` | Originating service, module, or host |
| `trace_id` | Distributed tracing correlation ID (when present in the source log) |

## Custom Formats

For proprietary or non-standard log formats, create a `logpipeline.yaml` configuration file in the working directory. The engine loads custom format definitions automatically on startup.