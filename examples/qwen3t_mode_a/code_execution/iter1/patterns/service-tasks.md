# Service & Process Automation Patterns

## Service Health Monitoring

Scripts that verify system services are running and take corrective action when they are not. These scripts interact with the system's service manager by invoking commands like `systemctl` or `service` through Python's `subprocess` module.

### Implementation Requirements

- Use `subprocess.run()` with explicit argument lists (avoid `shell=True`)
- Capture both stdout and stderr for status parsing
- Handle non-zero exit codes as expected conditions (e.g., inactive service returns non-zero from `is-active`)
- Include configurable timeouts for unresponsive commands
- Log all actions and outcomes with timestamps

### Illustrative Snippet

```python
import subprocess

def check_service(name):
    result = subprocess.run(
        ["systemctl", "is-active", name],
        capture_output=True, text=True, timeout=10
    )
    return result.stdout.strip() == "active"
```

### Example Task

Generate a script that:
1. Checks if a specified service is active using `systemctl is-active`
2. If inactive, attempts to restart it with `systemctl restart`
3. Verifies the service came back up after restart
4. Logs the entire sequence with timestamps to a configurable log file

## Process Watchdog

Scripts that continuously monitor critical processes and execute remediation steps when failures are detected.

### Implementation Requirements

- Use `subprocess` to invoke process inspection commands (`pgrep`, `ps`)
- Implement configurable check intervals and retry counts
- Send alerts or execute recovery commands on failure
- Write structured logs for audit trails

## Network Diagnostic Automation

Scripts that automate connectivity testing and endpoint health verification by invoking standard network utilities from Python.

### Implementation Requirements

- Use `subprocess` to run diagnostic tools
- Parse command output to determine success or failure
- Support multiple endpoints and configurable timeout values
- Produce a summary report of all checks