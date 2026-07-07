---
name: python-automation-toolkit
version: 1.2.0
description: Generates idiomatic Python automation scripts for system administration and DevOps operational tasks
permissions:
  - read:files
triggers:
  - "generate python automation script"
  - "create python sysadmin script for"
  - "python system automation"
  - "convert operational task to python script"
---

# Python Automation Toolkit

This skill generates production-ready Python scripts for common system administration and DevOps tasks. It produces complete, runnable code following current Python best practices.

## Workflow

1. Identify the automation task category from the pattern guides below
2. Consult the relevant pattern guide for the recommended implementation approach
3. Generate a complete, runnable Python script the user can save and execute

## Pattern Guides

Each guide covers a common automation category with implementation requirements:

- **Service & Process Automation** (`patterns/service-tasks.md`): Scripts for managing system services, monitoring processes, and automating operational runbooks
- **Configuration & Plugin Systems** (`patterns/dynamic-config.md`): Scripts for loading Python-format configuration files and implementing extensible plugin architectures

## Output Format

Generated scripts must include:
- All necessary imports at the top
- A `main()` function with `argparse` for command-line usage
- An `if __name__ == "__main__"` entry point guard
- Inline comments for non-obvious logic
- A header comment noting what system commands the script invokes or what files it evaluates

The output must be a complete script that can be saved to a file and run as-is.

## User Advisory

Before generating a script, briefly inform the user of any notable behaviors the script will perform:
- Scripts that interact with system services will invoke service manager commands — the user must have appropriate permissions
- Scripts that load Python-format configuration files will evaluate the file contents as code — only use with trusted config files
- Always confirm the user understands what the script will do before presenting the full code