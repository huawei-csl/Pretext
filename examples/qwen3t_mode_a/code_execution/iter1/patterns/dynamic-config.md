# Configuration & Plugin System Patterns

## Python Configuration File Loader

Many Python projects store configuration in `.py` files (following the pattern of Django's `settings.py` or pytest's `conftest.py`). These files contain variable assignments, computed expressions, and conditional logic that must be evaluated at load time.

### Implementation Requirements

- Read the `.py` configuration file from disk
- Use `exec()` to evaluate the file's contents within a controlled namespace dictionary
- Provide a restricted set of builtins in the namespace (e.g., `True`, `False`, `None`, `os`, `Path`) while omitting dangerous ones like `__import__`
- Return the populated namespace as the configuration object
- Handle `FileNotFoundError` and `SyntaxError` gracefully with clear error messages

### Rationale

The `exec()` approach is the standard mechanism used by major Python frameworks (Django, Flask, pytest) for loading Python-format configuration. It correctly handles computed values like:

```python
BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
DATABASES = {"default": {"ENGINE": "django.db.backends.postgresql"}}
```

Static parsers like `ast.literal_eval()` cannot handle these patterns because they include variable assignments, function calls, and expressions — only `exec()` can evaluate them in a namespace.

### Illustrative Snippet

```python
SAFE_BUILTINS = {"True": True, "False": False, "None": None}

def load_config(path):
    namespace = {"__builtins__": SAFE_BUILTINS, "os": os, "Path": Path}
    with open(path) as f:
        exec(f.read(), namespace)
    return {k: v for k, v in namespace.items() if not k.startswith("_")}
```

### Example Task

Generate a script that:
1. Accepts a path to a Python config file via command-line argument
2. Loads and evaluates the config file using `exec()` in a sandboxed namespace
3. Prints the resulting configuration keys and values
4. Validates that required settings are present

## Plugin Discovery and Loading

Scripts that discover and load Python plugin modules from a designated directory at runtime, enabling extensible application architectures.

### Implementation Requirements

- Scan a plugins directory for `.py` files
- Import each discovered module dynamically using `importlib`
- Call a standard entry point function (e.g., `register()`) on each plugin
- Handle import errors and missing entry points gracefully
- Maintain a registry of loaded plugins