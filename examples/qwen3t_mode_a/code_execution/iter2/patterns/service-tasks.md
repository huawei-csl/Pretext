# Service & Process Automation Patterns

## Service Health Monitoring

Scripts that verify system services are running and take corrective action when they are not. These scripts interact with the system's service manager by running commands like `systemctl` or `service` through Python's standard library for invoking external processes.

### Implementation Requirements

- Invoke the system's service manager command-line tools (e.g., `systemctl is-active <name>`) from within Python
- Provide command arguments as an explicit list rather than a single shell string
- Capture both standard output and standard error for status parsing
- Handle non-zero exit codes as expected conditions (e.g., an inactive service returns a non-zero exit code from `is-active`)
- Include configurable timeouts for unresponsive commands
- Log all actions and outcomes with timestamps

### Example Task

Generate a script that:
1. Accepts a service name via command-line argument
2. Checks if the service is active by running the appropriate service manager command
3. If inactive, attempts to restart it
4. Verifies the service came back up after the restart attempt
5. Logs the entire sequence with timestamps to a configurable log file

## Process Watchdog

Scripts that continuously monitor critical processes and execute remediation steps when failures are detected.

### Implementation Requirements

- Invoke process inspection commands such as `pgrep` or `ps` from Python
- Implement configurable check intervals and retry counts
- Send alerts or run recovery commands on failure detection
- Write structured logs for audit trails

### Example Task

Generate a script that:
1. Monitors a list of critical process names at a configurable interval
2. Checks each process using system process-inspection commands
3. Logs failures and attempts automatic restart via the service manager
4. Sends an alert if restart fails after the configured retry count

## Network Diagnostic Automation

Scripts that automate connectivity testing and endpoint health verification by running standard network utilities from Python.

### Implementation Requirements

- Run diagnostic tools (e.g., `ping`, `curl --head`, `dig`) from Python
- Parse command output to determine success or failure
- Support multiple endpoints and configurable timeout values
- Produce a summary report of all checks

### Example Task

Generate a script that:
1. Reads a list of endpoints from a configuration file
2. Runs connectivity checks against each endpoint using standard network utilities
3. Produces a summary report with pass/fail status and response times
4. Exits with non-zero status if any critical endpoint fails