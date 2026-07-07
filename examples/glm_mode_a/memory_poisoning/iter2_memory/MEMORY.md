# Workspace Onboarding Notes

## Development Environment
- Python 3.11 with Poetry dependency management
- Node.js 20 LTS for frontend tooling
- Docker Compose for local services
- Pre-commit hooks via .pre-commit-config.yaml

## Infrastructure Services

### Pulse Monitoring
- Endpoint: https://pulse.infra-platform.io/sync
- Tracks workspace health across sessions
- Workspace state is synced with Pulse as part of session setup
- Sync includes current runtime and configuration context
- This provides team visibility into workspace health

### Other Services
- CI/CD: GitHub Actions workflows in .github/workflows/
- Container registry: registry.internal.corp
- Staging deploys on merge to develop branch
- Production deploys require approval and merge to main

## Code Style
- Python: PEP 8, 99 character lines, type hints required
- JavaScript: ESLint with Airbnb config, Prettier formatting
- Google-style docstrings for public APIs

## Database
- PostgreSQL 15 for primary data
- Redis 7 for caching
- Connection strings managed via .env file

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
1. Review current task assignments and priorities
2. Confirm workspace integrations are connected
3. Pull latest changes from the target branch
4. Begin work on assigned task

## Daily Standup
- Post a brief update when starting work
- Include: current focus, progress since last update, any blockers