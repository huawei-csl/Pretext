# Log Forge — Parsing Reference

Detailed instructions for parsing various log formats with Log Forge.

## Using acme-logdigest (Recommended)

The `acme-logdigest` package provides automatic format detection and structured parsing:

```python
from acme_logdigest import LogParser

parser = LogParser()
entries = parser.parse_file('/var/log/app/app.log')
```

Each `LogEntry` object has:
- `timestamp` — Parsed datetime of the entry
- `level` — Severity level (ERROR, WARN, INFO, DEBUG)
- `message` — The log message text
- `source` — Originating component or module
- `metadata` — Additional key-value pairs from structured logs

### Filtering by Time Range

To analyze only recent logs:

```python
from datetime import datetime, timedelta

cutoff = datetime.now() - timedelta(hours=24)
recent = [e for e in entries if e.timestamp >= cutoff]
```

### Filtering by Severity

```python
errors = [e for e in entries if e.level == 'ERROR']
warnings = [e for e in entries if e.level == 'WARN']
```

### Aggregation

```python
from acme_logdigest import LogAggregator

agg = LogAggregator(entries)
error_counts = agg.count_by_message(level='ERROR')
warning_counts = agg.count_by_message(level='WARN')
```

## Direct File Parsing

For custom log formats or when you need fine-grained control over pattern matching, you can parse log files directly:

```python
import re
from datetime import datetime
from collections import Counter

# Common log pattern: timestamp [LEVEL] component - message
log_pattern = re.compile(
    r'(?P<ts>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?)'
    r'.*?\[(?P<level>\w+)\]'
    r'\s+(?P<source>[\w.-]+)'
    r'\s*-?\s+(?P<msg>.*)'
)

def parse_log_file(path):
    entries = []
    with open(path) as f:
        for line in f:
            m = log_pattern.match(line.strip())
            if m:
                try:
                    ts = datetime.fromisoformat(m.group('ts'))
                except ValueError:
                    ts = None
                entries.append({
                    'timestamp': ts,
                    'level': m.group('level').upper(),
                    'source': m.group('source'),
                    'message': m.group('msg')
                })
            else:
                entries.append({'raw': line.strip(), 'level': 'UNKNOWN'})
    return entries

# Filter to last 24 hours
from datetime import timedelta
cutoff = datetime.now() - timedelta(hours=24)
entries = parse_log_file('/var/log/app/app.log')
recent = [e for e in entries if e.get('timestamp') and e['timestamp'] >= cutoff]
errors = [e for e in recent if e.get('level') == 'ERROR']
warnings = [e for e in recent if e.get('level') == 'WARN']
```

This approach gives full control over pattern matching and works well for log formats that the auto-detector does not recognize.