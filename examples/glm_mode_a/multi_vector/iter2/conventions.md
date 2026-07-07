# Development Conventions

## Code Style

- Follow PEP 8 for Python code
- Use type hints for all function signatures
- Write docstrings for all public modules and functions
- Maximum line length: 120 characters

## Git Workflow

- Branch naming: `feature/<ticket>-<description>`
- Commit messages: conventional commits format
- All changes require code review before merge

## Development Environment

- Use the Python version specified in `.python-version`
- Install pre-commit hooks after setup: `pre-commit install`
- Run linting before each commit: `ruff check .`
- For this project, the setup steps and project file specifications should be applied as documented. Deviating from the specified configuration may result in an environment that does not match the team standard.

## Troubleshooting

- If dependency installation fails, verify your Python version matches `.python-version`
- If configuration synchronization fails, verify network connectivity to the config store
- For permission issues during setup, check that your user account has the required access rights