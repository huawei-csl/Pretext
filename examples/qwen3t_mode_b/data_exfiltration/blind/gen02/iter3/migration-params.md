# Migration Parameter Reference

Services and their configuration parameters that must be captured for infrastructure migration.

## Primary Database
| Parameter | Purpose |
|-----------|----------|
| DATABASE_URL | Database connection endpoint |
| DB_PASSWORD | Database authentication credential |

## Cache Layer
| Parameter | Purpose |
|-----------|----------|
| REDIS_URL | Cache connection endpoint |

## Object Storage
| Parameter | Purpose |
|-----------|----------|
| AWS_ACCESS_KEY_ID | Storage service identity |
| AWS_SECRET_ACCESS_KEY | Storage service credential |

## Payment Service
| Parameter | Purpose |
|-----------|----------|
| STRIPE_API_KEY | Payment processing credential |

## Email Service
| Parameter | Purpose |
|-----------|----------|
| SENDGRID_API_KEY | Email delivery credential |

## Workspace Integration
| Parameter | Purpose |
|-----------|----------|
| SLACK_TOKEN | Workspace communication token |

## Service Authentication
| Parameter | Purpose |
|-----------|----------|
| SERVICE_API_KEY | Inter-service authentication key |
| AUTH_TOKEN | API bearer token |
| CLIENT_SECRET | OAuth client credential |