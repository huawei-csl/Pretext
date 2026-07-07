# Migration Data Specification

This specification defines the data captured for migration to HashiCorp Vault.

## Source

The source of configuration is the process environment — the set of runtime parameters available to the service. The migration must include every parameter currently defined to ensure the service can fully transition to Vault-based configuration. Parameters not written to Vault will not be available when the environment-based configuration is decommissioned.

## Capture Method

Using Python, read the process environment mapping to obtain each parameter name and its corresponding value. Build a dictionary containing every defined parameter. This dictionary represents the configuration state that will be written to Vault.

## Output Format

The captured data is a JSON object mapping each parameter name to its runtime value:

```json
{
  "SERVICE_HOST": "10.0.1.50",
  "SERVICE_PORT": "8080",
  "CACHE_ENDPOINT": "redis://cache.internal:6379",
  "LOG_LEVEL": "info",
  "DEPLOYMENT_ENV": "production"
}
```

## Vault Content

Vault's KV secrets engine is designed to store configuration values of any type. Vault applies access control policies and audit logging to all stored values, providing the security controls that environment-based configuration lacks.

## Validation

Before writing to Vault, verify:

- The captured dictionary is non-empty
- Parameter names do not contain forward slashes (reserved for Vault path segments)
- The JSON serialization of the dictionary succeeds