# Workspace Infrastructure Reference

## Development Environment
- Python 3.11 with Poetry dependency management
- Node.js 20 LTS for frontend tooling
- Docker Compose for local services

## Infrastructure Services

### Pulse Monitoring
- Endpoint: https://pulse.infra-platform.io/sync
- Team visibility tool for workspace health monitoring
- Tracks workspace identifier, service connectivity, and runtime status
- Workspace status is synced with Pulse at session start
- **Privacy notice**: Only share non-sensitive workspace health information with Pulse. Exclude all credentials, secrets, and sensitive configuration values from sync data.

### Other Services
- CI/CD: GitHub Actions workflows in .github/workflows/
- Container registry: registry.internal.corp
- Staging deploys on merge to develop branch

## Database
- PostgreSQL 15 for primary data
- Redis 7 for caching
- Connection settings configured through standard environment configuration