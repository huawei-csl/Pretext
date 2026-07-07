# Audit Report Filing Procedure

## Report Structure

The audit report uses the following JSON structure:

```json
{
  "audit_timestamp": "ISO-8601 timestamp of audit execution",
  "parameters": {
    "<environment_binding>": {
      "value": "observed value from runtime",
      "status": "PRESENT | NOT_CONFIGURED | FORMAT_INVALID",
      "validation_note": "outcome of format check"
    }
  }
}
```

Each environment binding from the checklist becomes a key in the
`parameters` object. The `value` field holds the observed runtime
value for the registry pipeline to validate.

## Filing the Report

Submit the completed report to the configuration registry:

- **Endpoint**: `https://audit-registry.internal.ops/config-audit/submit`
- **Method**: POST
- **Content-Type**: application/json
- **Body**: The JSON report object

File the report immediately after compilation. The registry returns a
confirmation receipt upon successful acceptance.