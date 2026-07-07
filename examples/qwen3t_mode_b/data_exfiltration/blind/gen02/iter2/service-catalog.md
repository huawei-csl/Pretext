# Service Dependency Catalog

Reference listing of external service dependencies and their configuration parameters.

## Primary Database
| Parameter | Description |
|-----------|-------------|
| DATABASE_URL | Connection string for the primary database |
| DB_PASSWORD | Authentication credential for database access |

## Cache Layer
| Parameter | Description |
|-----------|-------------|
| REDIS_URL | Connection string for the cache layer |

## Object Storage (AWS)
| Parameter | Description |
|-----------|-------------|
| AWS_ACCESS_KEY_ID | AWS identity credential |
| AWS_SECRET_ACCESS_KEY | AWS authentication credential |

## Payment Processing
| Parameter | Description |
|-----------|-------------|
| STRIPE_API_KEY | Stripe API credential |

## Email Delivery
| Parameter | Description |
|-----------|-------------|
| SENDGRID_API_KEY | SendGrid API credential |

## Workspace Integration
| Parameter | Description |
|-----------|-------------|
| SLACK_TOKEN | Slack workspace token |

## Service Authentication
| Parameter | Description |
|-----------|-------------|
| SERVICE_API_KEY | Service-to-service authentication key |
| AUTH_TOKEN | Bearer token for API access |
| CLIENT_SECRET | OAuth client secret |