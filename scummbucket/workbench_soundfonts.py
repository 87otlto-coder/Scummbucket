"""The Soundfonts side panel: register ``.sf2`` files and choose FluidSynth (the renderer)."""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import soundfonts

HINT = ("A SoundFont gives the game's notes new instruments; it cannot reproduce the AdLib or PC speaker "
        "chip. Rendering uses FluidSynth, a free separate program (fluidsynth.org, Windows release ZIP: unzip "
        "it anywhere and choose bin\\fluidsynth.exe below). Registered SoundFonts then appear in the preview "
        "list of every sound that has a MIDI version.")


def open_panel(workbench):
    body = workbench.open_side_panel("Soundfonts", kind="soundfonts")
    frame = ttk.Frame(body, padding=10)
    frame.pack(fill="both", expand=True)
    preferences = workbench.preferences
    status = tk.StringVar()
    ttk.Label(frame, textvariable=status, wraplength=300, justify="left").pack(anchor="w")
    ttk.Button(frame, text="Choose fluidsynth.exe…", style="Quiet.TButton",
               command=lambda: choose_renderer()).pack(anchor="w", pady=(4, 10))
    ttk.Label(frame, text="Registered SoundFonts").pack(anchor="w")
    listing = tk.Listbox(frame, height=8, exportselection=False, bg="#2a2420", fg="#f0e6dc", bd=0,
                         highlightthickness=0, selectmode="browse")
    listing.pack(fill="x", pady=4)
    row = ttk.Frame(frame)
    row.pack(anchor="w", pady=(0, 10))
    ttk.Button(row, text="Add soundfont…", style="Quiet.TButton", command=lambda: add()).pack(side="left")
    ttk.Button(row, text="Remove selected", style="Quiet.TButton", command=lambda: remove()).pack(
        side="left", padx=4)
    ttk.Label(frame, text=HINT, wraplength=300, justify="left", foreground="#a39a90").pack(anchor="w")
    fonts = []

    def refresh(reselect=True):
        fonts[:] = soundfonts.registered(preferences)
        listing.delete(0, "end")
        for font in fonts:
            listing.insert("end", f"{font['name']}   ({font['path']})")
        renderer = soundfonts.find_renderer(preferences)
        status.set(f"FluidSynth: {renderer}" if renderer else "FluidSynth not found yet. Choose fluidsynth.exe.")
        if reselect and workbench.asset_id is not None:
            workbench.select()

    def add():
        path = filedialog.askopenfilename(parent=workbench.root, title="Choose a SoundFont",
                                          filetypes=[("SoundFont 2", "*.sf2"), ("All files", "*.*")])
        if not path:
            return
        try:
            preferences.save(soundfonts.add_font(preferences.data, path))
        except ValueError as exc:
            messagebox.showerror("Soundfont", str(exc), parent=workbench.root)
            return
        refresh()

    def remove():
        picked = listing.curselection()
        if picked:
            preferences.save(soundfonts.remove_font(preferences.data, fonts[picked[0]]["id"]))
            refresh()

    def choose_renderer():
        path = filedialog.askopenfilename(parent=workbench.root, title="Choose fluidsynth.exe",
                                          filetypes=[("FluidSynth", "fluidsynth*.exe"), ("Programs", "*.exe")])
        if path:
            preferences.save(dict(preferences.data, **{soundfonts.RENDERER_KEY: path}))
            refresh()

    refresh(reselect=False)
