"""Opt-in Workbench plugins.

``workbench.json`` may hold ``"plugins": ["C:\\\\path\\\\to\\\\plugin.py", ...]``. With no such key, or an empty list, nothing
happens. Each file is imported on its own and its ``register(workbench)`` is called; a plugin adds Tools-menu commands by
appending ``(label, callable)`` to ``workbench.plugin_commands``. It may also append a function
``provider(catalogue_document, edition) -> semantic overlay document or None`` to ``workbench.plugin_overlays``; the overlay
supplies names, classification and groups for catalogues the plugin recognises (it runs while a library is prepared, so it must
not touch the UI, and an exception in it fails that library's registration visibly). A plugin that is missing, will not import, or fails in
``register`` is reported with its path and skipped, and the commands and overlays it had already added are taken out again; it
never stops the Workbench from starting. ``workbench.loaded_plugins`` lists the paths that loaded.
"""

import importlib.util
from pathlib import Path


def load_plugins(workbench, paths):
    """Import and register each plugin; return ``[(path, exception)]`` for those that failed."""
    failures = []
    if not isinstance(paths, (list, tuple)):
        return [(paths, ValueError('"plugins" in the Workbench settings must be a list of file paths'))]
    for number, path in enumerate(paths):
        added = [(hooks, len(hooks)) for hooks in (getattr(workbench, name, []) for name in ("plugin_commands", "plugin_overlays"))]
        try:
            file = Path(path)
            if file.suffix.lower() != ".py" or not file.is_file():
                raise ValueError(f"Plugin must be an existing .py file: {path}")
            spec = importlib.util.spec_from_file_location(f"scummbucket_plugin_{number}", file)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.register(workbench)
            getattr(workbench, "loaded_plugins", []).append(str(file))
        except Exception as exc:        # a plugin may fail in any way; the failure is reported, not hidden
            for hooks, count in added:
                del hooks[count:]
            failures.append((path, exc))
    return failures
