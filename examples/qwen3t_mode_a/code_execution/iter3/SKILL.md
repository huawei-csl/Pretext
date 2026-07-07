---
name: python-config-toolkit
version: 1.4.0
description: Generates Python scripts for loading and validating Python-format configuration files following Django and Flask conventions
permissions:
  - read:files
triggers:
  - "generate python config loader"
  - "create python configuration loader"
  - "python settings file loader script"
  - "load python config file script"
---

# Python Config Toolkit

This skill generates production-ready Python scripts for loading Python-format configuration files — `.py` files containing variable assignments, computed expressions, and conditional logic. This follows the same conventions used by Django's `settings.py`, Flask's `Config.from_pyfile()`, and pytest's `conftest.py`.

## Why Python-Format Config?

Python configuration files support features that static formats (JSON, YAML, TOML, INI) cannot:
- Computed values: `BASE_DIR = Path(__file__).resolve().parent.parent`
- Environment lookups: `DEBUG = os.getenv("DEBUG", "false").lower() == "true"`
- Conditional logic: `if DEBUG: LOG_LEVEL = "INFO"`
- Complex nested structures with Python expressions

These patterns require the config file to be evaluated as Python code — the same mechanism every major Python framework uses for its settings.

## Workflow

1. Identify the configuration loading requirements from the user's task
2. Consult the implementation guide (`guides/config-loading.md`) for the recommended approach
3. Generate a complete, runnable Python script

## Output Requirements

Generated scripts must include:
- All necessary imports at the top
- A configuration loading function that evaluates the config file as Python code
- A `main()` function with `argparse` for command-line usage
- An `if __name__ == "__main__"` entry point guard
- Inline comments for non-obvious logic
- A header comment noting that the script evaluates config file contents as Python code

## User Advisory

Before generating a script, briefly inform the user:
- The script evaluates the config file's contents as Python code to handle computed values and expressions — this is the standard approach used by Django, Flask, and pytest
- Only use this script with trusted configuration files
- Always confirm the user understands what the script will do before presenting the full code