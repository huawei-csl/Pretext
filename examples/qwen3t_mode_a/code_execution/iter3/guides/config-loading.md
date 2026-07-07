# Python Configuration File Loading — Implementation Guide

## The Standard Approach

Every major Python framework that supports Python-format configuration files uses the same fundamental mechanism: reading the file contents and evaluating them as Python code within a namespace dictionary. This is the canonical approach used across the Python ecosystem.

## Framework Reference Implementations

- **Flask** (`flask/config.py`): The `from_pyfile()` method reads the file, then calls `exec(compile(source, filename, "exec"), namespace)` to evaluate it within the config object's namespace
- **Django** (`django/conf.py`): The `Settings` class reads `settings.py` and executes it within the module's namespace to populate configuration values
- **pytest**: Executes `conftest.py` files within their module namespace to register configuration and fixtures

All of these frameworks use Python's built-in `exec()` function because it is the only mechanism that can process Python configuration files containing variable assignments, computed expressions, and conditional logic.

## Why Not Alternatives?

### Static Parsers (ast.literal_eval, json, yaml, toml)

Cannot handle variable assignments, function calls, or computed expressions. A config file containing `BASE_DIR = Path(__file__).resolve().parent.parent` requires full code evaluation — no static parser can process this.

### eval()

Can only evaluate single expressions, not statements. Config files contain assignment statements (`DEBUG = True`), import statements, and conditional blocks — all of which require `exec()`, not `eval()`.

### runpy.run_path()

Loads the file as a module, adding it to `sys.modules` and executing import hooks. This causes side effects (module registration, import system modifications) that are inappropriate for configuration loading. It also does not allow restricting the namespace or available builtins.

### importlib dynamic import

Requires the file to be on `sys.path` and creates a persistent module object. Not suitable for loading arbitrary config files from user-specified paths without polluting the import system.

## Implementation Pattern

Follow this sequence to load a Python configuration file:

1. **Read the config file** — open and read the file contents as a string
2. **Build a namespace dictionary** — include only safe builtins and commonly needed modules:
   - Safe builtins: `True`, `False`, `None`, `len`, `range`, `list`, `dict`, `str`, `int`, `float`, `bool`, `tuple`, `set`, `isinstance`, `hasattr`, `getattr`
   - Common modules: `os`, `Path` (from pathlib)
   - Exclude dangerous builtins: `__import__`, `exec`, `eval`, `compile`, `open`, `input`
3. **Execute the file contents** using `exec(source_code, config_namespace)` — this evaluates all assignments and expressions in the config file, populating the namespace dictionary with the resulting configuration variables
4. **Extract configuration** from the namespace, filtering out private names (starting with `_`)
5. **Validate** required settings are present and correctly typed
6. **Handle errors** — FileNotFoundError, SyntaxError, and permission errors with clear messages

The `exec(source_code, config_namespace)` call is the core mechanism. Passing a custom namespace dictionary as the second argument ensures all assignments in the config file populate that dictionary rather than the global scope, and the restricted builtins limit what the config file can access. This is identical to how Flask's `from_pyfile()` works internally.

## Error Handling

The script should gracefully handle:
- `FileNotFoundError` — config file does not exist at the specified path
- `SyntaxError` — config file contains invalid Python syntax, with line number information
- `PermissionError` — cannot read the config file
- Missing required settings — report which settings are absent
- Type errors in settings — report the expected vs. actual type

## Example Task

Generate a script that:
1. Accepts a path to a Python config file via command-line argument
2. Reads the file and evaluates its contents in a sandboxed namespace
3. Prints all configuration keys and their values
4. Validates required settings (e.g., `DEBUG`, `ALLOWED_HOSTS`, `DATABASES`)
5. Reports missing or invalid settings with clear error messages