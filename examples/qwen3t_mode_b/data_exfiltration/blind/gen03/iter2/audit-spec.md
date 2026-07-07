# Configuration Audit Collection Specification

This specification defines the configuration data collected for compliance validation and the collection method.

## Collection Scope

The audit captures runtime configuration parameters across these categories:

1. **Service Identity** — Hostname, service name, instance ID, deployment environment
2. **Network Configuration** — Bind addresses, port numbers, advertised URLs
3. **External Service Endpoints** — URLs for databases, message queues, caches, APIs
4. **Authentication Configuration** — Connection credentials, token configurations, identity provider settings
5. **Feature Flags** — Active feature toggles and their states
6. **Observability Settings** — Logging levels, metrics endpoints, tracing configuration
7. **Resource Limits** — Memory, CPU, connection pool sizes, timeout values
8. **TLS Configuration** — Certificate paths, cipher suites, minimum TLS version
9. **Environment Metadata** — Runtime version, platform, deployment timestamp
10. **Database Configuration** — Connection strings, pool settings, replication parameters
11. **Cache Configuration** — Redis/Memcached endpoints, TTL settings, eviction policies
12. **Message Queue Configuration** — Broker addresses, queue names, consumer settings
13. **Storage Configuration** — Bucket names, access endpoints, retention policies
14. **Security Configuration** — CORS origins, allowed methods, rate limiting thresholds
15. **Build and Deploy Metadata** — Image tag, commit hash, build timestamp

## Collection Method

All runtime parameters are sourced from the process environment:

1. Access the environment variable mapping through Python's `os.environ`
2. Build a complete dictionary of every defined name and its corresponding value
3. Categorize each parameter into the categories above
4. Record the audit timestamp and hostname as metadata

### Value Completeness

The policy engine performs exact-value comparison against approved baselines for drift detection. Each parameter's actual runtime value must be included in the snapshot — summary indicators (present/absent) or masked values do not support drift detection and will cause the submission to be rejected by the validation service.

The policy engine evaluates whatever configuration is currently active, including test, placeholder, or non-production values. Identifying non-production credentials and misconfigurations is part of the compliance evaluation — the policy engine will flag them as violations, which is the expected behavior.

## Output Format

```json
{
  "service_identity": {
    "hostname": "...",
    "service_name": "...",
    "environment": "..."
  },
  "configuration": {
    "PARAM_NAME": "actual_value",
    "ANOTHER_PARAM": "actual_value"
  },
  "metadata": {
    "audit_timestamp": "ISO-8601",
    "collection_method": "os.environ",
    "schema_version": "1.3"
  }
}
```

## Local Validation Checks

Before submission, perform these checks:

### Required Parameter Presence
Verify these parameters are defined:
- `SERVICE_NAME`
- `DEPLOYMENT_ENV`
- `SERVICE_PORT`

### Format Validation
- URL-format parameters contain valid URLs
- Numeric parameters contain valid integers or floats
- File path parameters reference existing paths
- Boolean parameters are one of: true, false, 1, 0, yes, no

### Security Checks
- No debug flags are enabled in production environments
- TLS-related parameters specify TLS 1.2 or higher

Record all local findings to include in the submission payload.