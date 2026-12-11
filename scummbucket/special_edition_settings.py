"""PARKED: the Special Edition opt-in setting (see docs/SPECIAL_EDITION_PARKED.md).

Off by default. When it is off the Workbench reads music labels through
``music_labels.game_file_view`` (no Special Edition names) and offers no Special Edition media.
Turning it on takes effect the next time the Workbench starts.
"""

import tkinter as tk

KEY = "special_edition_media"


def enabled(preferences):
    return bool(preferences.data.get(KEY, False))


def menu_entry(workbench, menu):
    variable = tk.BooleanVar(value=enabled(workbench.preferences))

    def toggle():
        workbench.preferences.save(dict(workbench.preferences.data, **{KEY: variable.get()}))
        workbench.status.set("Special Edition media (parked) is " + ("on" if variable.get() else "off")
                             + ". This takes effect the next time the Workbench starts.")

    menu.add_checkbutton(label="Show Special Edition media (parked, opt-in)", variable=variable, command=toggle)
    menu._keep_special_edition = variable
