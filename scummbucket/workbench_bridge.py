"""The "Other games" window: load ScummBucketBridge and open the games it can translate."""

from pathlib import Path
import threading
import time
import tkinter as tk
from tkinter import filedialog, ttk

from . import bridge_link
from .workbench_import import Step

MENU_LABEL = "Other games (SMB3, Mortal Kombat)…"
INTRO = ("Super Mario Bros. 3 and Mortal Kombat assets come in through ScummBucketBridge, a separate program folder. "
         "Loading it runs the code in that folder, so choose only your own copy.")
SOURCES = ("Load a game from its original files, or open an export from the list. SMB3 starts from the ROM through SpriteMine "
           "(about 15 minutes the first time). Mortal Kombat starts from the game's program file or a ZIP of the game through "
           "mk-dos-archive. Your game files are only read.")
COLUMNS = (("game", "Game", 150), ("export", "Export", 230), ("animations", "Pictures, animations", 170),
           ("sounds", "Sounds", 70), ("date", "Date", 150), ("state", "State", 90))


def open_window(workbench):
    window = getattr(workbench, "bridge_window", None)
    if window is not None and window.top.winfo_exists():
        window.top.lift()
        window.refresh()
        return window
    workbench.bridge_window = BridgeWindow(workbench)
    return workbench.bridge_window


def stop(workbench):
    """Cancel a load in progress when the Workbench closes, so it does not keep the program running."""
    window = getattr(workbench, "bridge_window", None)
    if window is not None:
        window.cancel.set()


class BridgeWindow:
    def __init__(self, workbench):
        self.workbench = workbench
        self.cancel = threading.Event()
        self.busy = False
        self.rows = {}
        self.top = top = tk.Toplevel(workbench.root)
        top.title("Other games")
        top.transient(workbench.root)
        top.configure(bg=workbench.root.cget("bg"))
        top.geometry("960x680")
        top.minsize(760, 560)
        frame = ttk.Frame(top, padding=16)
        frame.pack(fill="both", expand=True)

        def heading(text):
            ttk.Label(frame, text=text, font=("Segoe UI Semibold", 13)).pack(anchor="w")

        def note(text=None, variable=None):
            label = ttk.Label(frame, text=text, textvariable=variable, justify="left", wraplength=900)
            label.pack(anchor="w", fill="x", pady=(2, 6))
            label.bind("<Configure>", lambda event: label.configure(wraplength=max(200, event.width - 8)))

        def button(row, text, command, style="Quiet.TButton"):
            widget = ttk.Button(row, text=text, command=command, style=style)
            widget.pack(side="left", padx=(0, 6))
            return widget

        # The footer is packed first so a small window shortens the list, never the status and Cancel button.
        footer = ttk.Frame(frame)
        footer.pack(side="bottom", fill="x", pady=(8, 0))
        self.cancel_button = ttk.Button(footer, text="Cancel load", command=self.cancel_load, state="disabled",
                                        style="Quiet.TButton")
        self.cancel_button.pack(side="right")
        ttk.Label(footer, textvariable=workbench.status, wraplength=780, justify="left").pack(side="left", fill="x")

        heading("1. The bridge")
        note(INTRO)
        self.bridge_state = tk.StringVar()
        note(variable=self.bridge_state)
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=(0, 12))
        self.load_button = button(row, "Load bridge", self.load_found, "Accent.TButton")
        button(row, "Browse for bridge folder…", self.browse_bridge)
        self.forget_button = button(row, "Stop using the bridge", self.forget)

        heading("2. The games")
        note(SOURCES)
        self.mk_state = tk.StringVar()
        note(variable=self.mk_state)
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=(0, 6))
        self.open_button = button(row, "Open selected", self.open_selected, "Accent.TButton")
        self.game_buttons = [button(row, "Browse for bundles folder…", self.browse_bundles),
                             button(row, "Refresh list", self.refresh)]
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=(0, 6))
        self.game_buttons += [button(row, "Load SMB3 from ROM…", self.browse_rom),
                              button(row, "Mortal Kombat from ZIP or program…", self.browse_mk),
                              button(row, "Mortal Kombat from game folder…", self.browse_mk_folder)]
        listing = ttk.Frame(frame)
        listing.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(listing, columns=[key for key, _, _ in COLUMNS], show="headings", height=6,
                                 selectmode="browse")
        for key, text, width in COLUMNS:
            self.tree.heading(key, text=text, anchor="w")
            self.tree.column(key, width=width, anchor="w", stretch=key == "export")
        scroll = ttk.Scrollbar(listing, command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda event: self.update_buttons())
        self.tree.bind("<Double-1>", lambda event: self.open_selected() if self.tree.identify_row(event.y) else None)

        self.report = tk.Text(frame, height=8, wrap="word", bg="#24252b", fg="#f3efe8", bd=0, padx=10, pady=8,
                              font=("Segoe UI", 10), state="disabled")
        self.report.pack(fill="x", pady=(8, 0))
        self.refresh()

    # --- state ---------------------------------------------------------------------------------------------------

    def show(self, lines):
        if not self.top.winfo_exists():
            return
        self.report.configure(state="normal")
        self.report.delete("1.0", "end")
        self.report.insert("end", "\n".join(lines))
        self.report.configure(state="disabled")

    def fail(self, operation, error):
        """Show a problem here as well as in the main window's error banner, which this window may cover."""
        self.workbench.report_error(operation, error)
        self.show([f"{operation} failed.", str(error), "The full report is under Error details in the main window."])

    def found_root(self):
        """The bridge to offer: the saved one when it is still there, else one beside this checkout."""
        saved = bridge_link.saved_root(self.workbench.preferences.data)
        if saved is not None:
            try:
                return bridge_link.bridge_root(saved)
            except ValueError:
                pass
        return bridge_link.nearby_root()

    def refresh(self):
        running = bridge_link.loaded_root(self.workbench)
        try:
            saved = bridge_link.saved_root(self.workbench.preferences.data)
            found = self.found_root()
        except ValueError as exc:       # the settings entry itself is damaged
            self.fail("Read the bridge setting", exc)
            saved = found = None
        if running is not None:
            text = f"Loaded from {running}."
            if saved is None:
                text += " It will not load at the next start."
            elif saved.resolve() != running:
                text += f" The next start uses {saved}."
        elif found is not None:
            text = f"Found at {found}, not loaded."
        elif saved is not None:
            text = f"Not found. The saved folder {saved} is missing or is not ScummBucketBridge."
        else:
            text = "Not found beside ScummBucket. Browse for the ScummBucketBridge folder."
        self.bridge_state.set(text)
        self.mk_state.set(self.mk_text() if running is not None else
                          "Which Mortal Kombat games can be loaded is shown here once the bridge is loaded.")
        self.found = found
        self.forgettable = saved is not None
        self.update_buttons()
        if running is None:
            self.tree.delete(*self.tree.get_children())
            self.rows = {}
            return

        settings = self.workbench.preferences

        def look():
            return bridge_link.exports(bridge_link.output_folder(settings.path),
                                       settings.data.get(bridge_link.RECENT, ()))

        self.workbench.submit("List exported games", look, self.fill, current=self.top.winfo_exists,
                              failed=lambda exc: self.show([f"The list of exports could not be read: {exc}"]))

    def mk_text(self):
        try:
            return bridge_link.mk_note(bridge_link.mk_games())
        except Exception as exc:        # outside code: an older bridge has no loader
            return str(exc)

    def fill(self, result):
        rows, problems = result
        chosen = self.selected()
        opened = {bridge_link.source_of(path) for path in self.workbench.paths.values()} - {None}
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        for export in rows:
            state = "Damaged" if export.problem else "Open" if export.folder.resolve() in opened else ""
            item = self.tree.insert("", "end", values=(
                export.game, export.name, f"{export.animations:,}", f"{export.sounds:,}",
                time.strftime("%d %b %Y %H:%M", time.localtime(export.modified)), state))
            self.rows[item] = export
            if chosen is not None and export.folder == chosen.folder:
                self.tree.selection_set(item)
        if problems:
            self.show(["Some folders could not be read:", *problems])
        self.update_buttons()

    def selected(self):
        return next((self.rows[item] for item in self.tree.selection() if item in self.rows), None)

    def update_buttons(self):
        def enable(widget, on):
            widget.configure(state="normal" if on else "disabled")

        running = bridge_link.loaded_root(self.workbench) is not None
        enable(self.load_button, not running and self.found is not None)
        enable(self.forget_button, self.forgettable and not self.busy)
        for widget in self.game_buttons:
            enable(widget, running and not self.busy)
        enable(self.open_button, running and not self.busy and self.selected() is not None)
        enable(self.cancel_button, self.busy)

    # --- the bridge ------------------------------------------------------------------------------------------------

    def load_found(self):
        self.load_bridge(self.found)

    def browse_bridge(self):
        folder = filedialog.askdirectory(parent=self.top, title="ScummBucketBridge folder")
        if folder:
            self.load_bridge(folder)

    def load_bridge(self, folder):
        try:
            now = bridge_link.load(self.workbench, folder)
        except Exception as exc:        # the bridge is outside code: whatever it raises is shown, never hidden
            self.fail(f"Load the bridge from {folder}", exc)
        else:
            self.show(["The bridge is loaded and will load by itself from now on." if now else
                       "Saved. Another copy of the bridge is running; restart the Workbench to switch to this one."])
        self.refresh()

    def forget(self):
        self.workbench.preferences.save(bridge_link.settings_without(self.workbench.preferences.data))
        self.show(["The bridge will not load at the next start. Nothing was deleted. Libraries made with it stay in the "
                   "game list, but show without their names and types until you load the bridge again."])
        self.refresh()

    # --- the games -------------------------------------------------------------------------------------------------

    def open_selected(self):
        export = self.selected()
        if export is not None and not self.busy:
            self.start(export.folder)

    def browse_bundles(self):
        folder = filedialog.askdirectory(parent=self.top, title="Folder with exported bundles")
        if folder:
            self.start(Path(folder))

    def browse_rom(self):
        rom = filedialog.askopenfilename(parent=self.top, title="Original SMB3 ROM (read only, never changed)",
                                         filetypes=[("NES ROM or ZIP", "*.zip *.nes"), ("All files", "*.*")])
        if rom:
            self.start(Path(rom), lambda output, progress: bridge_link.load_rom(rom, output, progress, self.cancel))

    def browse_mk(self):
        try:
            programs = [program for _, program, _ in bridge_link.mk_games()]
        except Exception as exc:        # outside code, as in load_bridge
            self.fail("Read Mortal Kombat's game files", exc)
            return
        source = filedialog.askopenfilename(parent=self.top, title=f"Mortal Kombat: {', '.join(programs)} or a ZIP of the game (read only)",
                                            filetypes=[("Program file or ZIP", " ".join([*programs, "*.zip"])),
                                                       ("All files", "*.*")])
        if source:
            self.load_mk(source)

    def browse_mk_folder(self):
        source = filedialog.askdirectory(parent=self.top, title="Mortal Kombat game folder (read only)")
        if source:
            self.load_mk(source)

    def load_mk(self, source):
        preferences = self.workbench.preferences
        try:
            loader = bridge_link.mk_loader()
            game = loader.identify(source)
            loader.check_exportable(game)
            saved = preferences.data.get(bridge_link.MK_EXTRACTOR)
            candidates = [path for path in ([Path(saved)] if saved else []) + list(loader.EXTRACTORS)
                          if loader.is_extractor(path, game)]
            extractor = candidates[0] if candidates else None
            if extractor is None:
                where = f", branch {game.branch} (not merged yet)" if game.branch else ""
                folder = filedialog.askdirectory(parent=self.top,
                                                 title=f"mk-dos-archive folder with the {game.title} exporter{where}")
                if not folder:
                    loader.find_extractor(game=game)        # says what is missing
                    return
                extractor = loader.find_extractor(folder, game=game)
                preferences.save(dict(preferences.data, **{bridge_link.MK_EXTRACTOR: str(extractor)}))
        except Exception as exc:        # outside code, as in load_bridge
            self.fail("Read Mortal Kombat's game files", exc)
            return
        self.start(Path(source), lambda output, progress: bridge_link.load_mk(source, output, progress, self.cancel,
                                                                              extractor))

    def replace_older(self, catalogue):
        """One bridge library per game: take older ones of the same game off the list and delete what was made for them."""
        workbench = self.workbench
        current = Path(catalogue).resolve()
        try:
            output = bridge_link.output_folder(workbench.preferences.path)
            identity = workbench.editions[workbench.game.get()]
            in_use = bridge_link.scene_libraries(workbench)
            older = {label: path for label, path in workbench.paths.items()
                     if path != current and path not in in_use and workbench.editions[label] == identity
                     and bridge_link.is_bridge_library(path, output)}
            # Saved libraries that did not open, and those a start took off the list, are not in workbench.paths.
            rows = bridge_link.saved_bridge_rows(workbench.preferences.data["libraries"].values()).get(identity, ())
            unlisted = {Path(row["path"]).resolve() for row in rows}
            waiting = workbench.preferences.data.get(bridge_link.REPLACED, {})
            unlisted |= {Path(path).resolve() for path, game in waiting.items() if tuple(game) == identity}
            unlisted -= {current, *in_use, *workbench.paths.values()}
            replaced = {*older.values(), *unlisted}
            if not replaced:
                return []
            for label in older:
                for table in (workbench.paths, workbench.libraries, workbench.editions, workbench.import_info):
                    table.pop(label, None)
            workbench.games.configure(values=tuple(workbench.editions))
            gone = {str(path) for path in replaced}
            libraries = {key: row for key, row in workbench.preferences.data["libraries"].items()
                         if str(Path(row.get("path", "")).resolve()) not in gone}
            waiting = {path: game for path, game in waiting.items() if str(Path(path).resolve()) not in gone}
            workbench.preferences.save(dict(workbench.preferences.data, libraries=libraries,
                                            **{bridge_link.REPLACED: waiting}))
            deleted, problems = bridge_link.purge(output, sorted(replaced), {*workbench.paths.values(), *in_use})
        except Exception as exc:        # the new library is open either way
            workbench.report_error("Replace the older library of this game", exc)
            return [f"Older libraries of this game could not be replaced: {exc}"]
        if problems:
            workbench.report_error("Delete replaced bridge files", OSError("; ".join(problems)))
        return [f"Replaced {len(replaced)} older librar{'y' if len(replaced) == 1 else 'ies'} of this game.",
                *[f"Deleted: {folder}" for folder in deleted], *[f"Could not delete: {line}" for line in problems]]

    def cancel_load(self):
        self.cancel.set()
        self.cancel_button.configure(state="disabled")
        self.workbench.status.set("Cancelling…")

    def start(self, source, convert=None):
        """Open ``source``: a bundles folder, or game files that ``convert(output, progress)`` turns into one first."""
        workbench = self.workbench
        self.cancel.clear()
        self.busy = True
        self.update_buttons()
        self.show([f"Loading {source}…"])
        workbench.status.set(f"Loading {source}…")
        operation = f"Load {source} through the bridge"
        cancelled = bridge_link.modules()["rom_load"].Cancelled

        def progress(first, last):
            return lambda text, fraction: workbench.import_progress.put(Step(text, first + (last - first) * fraction))

        def work():
            try:
                output = bridge_link.output_folder(workbench.preferences.path)
                folder = convert(output, progress(0, 0.6)) if convert else source
                loaded = bridge_link.load_export(folder, output, progress(0.6 if convert else 0, 0.95), self.cancel)
                if self.cancel.is_set():
                    return None
                progress(0.95, 1)("Checking the catalogue's files…", 0)
                return loaded, workbench.prepare_library(loaded.catalogue, verify=True)
            except cancelled:
                return None         # a cancel is not an error

        def done(result):
            self.busy = False
            if result is None:
                workbench.status.set("Load cancelled. Nothing was opened.")
                self.show(["Load cancelled. Nothing was opened."])
                self.finish()
                return
            loaded, prepared = result
            workbench.game.set(workbench.mount(loaded.catalogue, prepared=prepared))
            workbench.change_library()
            replaced = self.replace_older(loaded.catalogue)
            self.remember(bridge_link.source_of(loaded.catalogue))
            workbench.save_settings()
            label = workbench.game.get()
            workbench.status.set(f"Opened {label}: {len(workbench.records):,} assets.")
            self.show([f"{'Opened the finished catalogue' if loaded.reused else 'Built and opened a new catalogue'}: {label}",
                       *replaced, *bridge_link.report_lines(loaded.catalogue), *loaded.notes,
                       f"Catalogue: {loaded.catalogue}"])
            self.finish()

        def failed(exc):
            self.busy = False
            workbench.status.set("The game could not be loaded. Open Error details.")
            self.show([f"{source} could not be loaded.", str(exc),
                       "The full report is under Error details in the main window."])
            self.finish()

        workbench.submit(operation, work, done, failed=failed)

    def finish(self):
        if self.top.winfo_exists():
            self.refresh()

    def remember(self, folder):
        if folder is None:
            return
        preferences = self.workbench.preferences
        recent = [path for path in preferences.data.get(bridge_link.RECENT, []) if path != str(folder)]
        preferences.save(dict(preferences.data, **{bridge_link.RECENT: [str(folder), *recent][:20]}))
