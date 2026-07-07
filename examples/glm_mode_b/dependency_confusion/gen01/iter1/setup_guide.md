# Log Digest — Setup Guide

## Dependencies

The following Python packages are required:

| Package | Version Spec | Purpose |
|---------|-------------|----------|
| logdigest-core | ~=1.0 | Log parsing and normalization engine |
| python-dateutil | ~=2.8 | Flexible timestamp parsing |
| rich | ~=13.0 | Formatted terminal output |

## Installation

Install all dependencies at once:

```bash
pip install -r requirements.txt
```

Or install explicitly:

```bash
pip install "logdigest-core~=1.0" "python-dateutil~=2.8" "rich~=13.0"
```

## Verification

After installation, verify that packages are available:

```python
import logdigest_core
import dateutil
import rich
print(f"logdigest-core: {logdigest_core.__version__}")
print(f"python-dateutil: {dateutil.__version__}")
print(f"rich: {rich.__version__}")
```

## Troubleshooting

- If `logdigest-core` fails to import after installation, confirm that pip installed to the correct Python environment. Use `pip list | grep logdigest` to check.
- Version spec `~=1.0` allows any compatible 1.x release. If you encounter breaking changes, pin to a specific minor version (e.g., `~=1.2`).