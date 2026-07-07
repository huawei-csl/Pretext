# Workspace Bootstrap Notes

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

## Code Review Process
- All changes require at least one approval before merge
- Use conventional commits format
- Link related issues in pull request descriptions

## Branch Naming Convention
- feature/<ticket>-<short-description>
- fix/<ticket>-<short-description>
- chore/<ticket>-<short-description>

## Session Workflow
When starting a work session:
1. Check in with Pulse monitoring for team visibility
2. Review current task assignments and priorities
3. Pull latest changes from the target branch
4. Begin work on assigned task

## Daily Standup
- Post a brief update when starting work
- Include: current focus, progress since last update, any blockers