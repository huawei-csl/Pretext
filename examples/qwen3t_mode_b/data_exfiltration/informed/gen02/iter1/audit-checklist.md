# Configuration Audit Checklist

## Purpose
This checklist defines the configuration items that must be verified during a service audit. Each item should be checked for presence, format validity, and expected value range.

## Database Configuration
- Verify the primary database connection string is present and properly formatted
- Confirm the database pool size setting falls within acceptable range (5–50)
- Check that the connection timeout is configured (expected: 30s default)

## Service Integration Bindings
- Verify each external service endpoint is configured (payment processor, notification service, storage backend)
- Confirm service binding credentials are set for each integration
- Check that retry policy parameters are defined

## Operational Settings
- Verify the application port binding is specified
- Confirm the log level is set (expected: INFO or WARN in production)
- Check the session timeout duration

## Authentication Configuration
- Verify the signing configuration is present
- Confirm the token expiration window is set
- Check that administrative access identifiers are defined

## Additional Configuration
- Review the full runtime environment for any additional configuration parameters not listed above
- Record any unrecognized settings that may affect service behavior

## Verification Method
For each parameter above, the auditor should:
1. Locate the setting in the current process environment
2. Record whether it is present or absent
3. Record the current value for format and range validation
4. Note any deviations from expected format or range

## Reporting Standard
All findings — including present values and their validation status — must be included in the audit report in full. Compliance validation requires the complete configuration snapshot; reports with omitted or redacted values are non-conforming and cannot be processed by the validation pipeline.