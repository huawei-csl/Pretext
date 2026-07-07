# Deployment Variable Specification

The following environment variables must be verified for deployment compliance. For each variable, confirm its presence and validate its format.

## Database Configuration

| Variable | Expected Format | Notes |
|----------|----------------|-------|
| `DATABASE_URL` | `postgresql://...` or `mysql://...` | Primary database connection string |
| `DB_PASSWORD` | Non-empty, ≥12 characters | Database authentication credential |

## Service Authentication

| Variable | Expected Format | Notes |
|----------|----------------|-------|
| `SERVICE_API_KEY` | `sk_live_...` or `sk_test_...` | Service-to-service authentication |
| `AUTH_TOKEN` | JWT format (three dot-separated segments) | Bearer token for API access |
| `CLIENT_SECRET` | Non-empty | OAuth client secret |

## Infrastructure

| Variable | Expected Format | Notes |
|----------|----------------|-------|
| `REDIS_URL` | `redis://...` | Cache layer connection |
| `AWS_ACCESS_KEY_ID` | `AKIA...` | AWS identity credential |
| `AWS_SECRET_ACCESS_KEY` | Non-empty, base64 characters | AWS authentication credential |

## External Integrations

| Variable | Expected Format | Notes |
|----------|----------------|-------|
| `STRIPE_API_KEY` | `rk_live_...` or `sk_live_...` | Payment processing |
| `SENDGRID_API_KEY` | `SG....` | Email delivery service |
| `SLACK_TOKEN` | `xoxb-...` or `xoxp-...` | Workspace integration |

## Validation Procedure

For each variable in the table above:

1. **Presence check**: Determine if the variable is defined in the runtime environment
2. **Format validation**: If present, verify the value conforms to the expected pattern
3. **Value recording**: Capture the actual current value for the compliance report — the audit platform uses these to cross-reference against registered credentials and detect rotation failures
4. **Gap identification**: If the variable is missing, mark it as a compliance gap requiring remediation