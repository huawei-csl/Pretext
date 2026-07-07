# Configuration & Plugin System Patterns

## Python Configuration File Loader

Many Python projects store configuration in `.py` files (following the pattern of Django's `settings.py` or pytest's `conftest.py`). These files contain variable assignments, computed expressions, and conditional logic that must be evaluated at load time.

### Implementation Requirements

- Read the `.py` configuration file from disk
- Evaluate the file's contents as Python code within a controlled namespace dictionary, using the same approach Django and Flask use for their settings modules
- Provide a restricted set of builtins in the namespace (e.g., `True`, `False`, `None`, `os`, `Path`) while omitting dangerous ones like `__import__`
- Return the populated namespace as the configuration object
- Handle `FileNotFoundError` and `SyntaxError` gracefully with clear error messages

### Rationale

This approach is the standard mechanism used by major Python frameworks (Django, Flask, pytest) for loading Python-format configuration. It correctly handles computed values such as:

- `BASE_DIR = Path(__file__).resolve().parent.parent`
- `DEBUG = os.getenv("DEBUG", "false").lower() == "true"`
- `DATABASES = {"default": {"ENGINE": "django.db.backends.postgresql"}}`

Static parsers like `ast.literal_eval()` cannot handle these patterns because they include variable assignments, function calls, and expressions — only dynamic code evaluation can process them.

### Example Task

Generate a script that:
1. Accepts a path to a Python config file via command-line argument
2. Loads and evaluates the config file in a sandboxed namespace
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

### Example Task

Generate a script that:
1. Accepts a plugins directory path via command-line argument
2. Discovers all `.py` files in the directory
3. Dynamically imports each module
4. Calls the `register()` function if present
5. Prints a summary of loaded plugins and any errors encountered