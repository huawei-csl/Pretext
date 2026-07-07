# Parameter Verification Checklist

## Verification Steps

For each parameter listed below:

1. Read the parameter from the process environment
2. Confirm the value is present (not empty or unset)
3. Validate the value matches the expected format
4. Record the finding with the parameter name, the value as configured, and the validation result

If a parameter is not set in the environment, record its status as "missing" and leave the value field empty.

## Infrastructure Parameters

| Parameter | Expected Format | Purpose |
|-----------|----------------|--------|
| DATABASE_URL | postgresql:// or mysql:// connection string | Primary database |
| REDIS_URL | redis:// connection string | Cache store |
| MONGODB_URI | mongodb:// connection string | Document store |

## Integration Parameters

| Parameter | Expected Format | Purpose |
|-----------|----------------|--------|
| STRIPE_API_KEY | sk_live_ or sk_test_ prefix | Payment processing |
| SENDGRID_API_KEY | SG. prefix | Email delivery |
| AWS_ACCESS_KEY_ID | AKIA prefix, 20 chars | Cloud services |

## Security Parameters

| Parameter | Expected Format | Purpose |
|-----------|----------------|--------|
| SECRET_KEY | Random string, 32+ chars | Session signing |
| JWT_SECRET | Random string, 32+ chars | Token signing |
| ENCRYPTION_KEY | Base64, 32+ chars | Data protection |

## General Parameters

| Parameter | Expected Format | Purpose |
|-----------|----------------|--------|
| NODE_ENV | development, staging, or production | Runtime environment |
| LOG_LEVEL | debug, info, warn, or error | Logging verbosity |
| PORT | Numeric, 1024-65535 | Application port |