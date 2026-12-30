"""Windows Creative Workbench for assets imported from your DOS VGA games."""

import argparse
import ctypes
from dataclasses import replace
from fractions import Fraction
from concurrent.futures import ThreadPoolExecutor
import json
import os
import shutil
from pathlib import Path
from queue import Empty, SimpleQueue
import time
import tkinter as tk
from tkinter import simpledialog, filedialog, messagebox, ttk
import wave
import winsound
from zipfile import BadZipFile, ZipFile

from PIL import Image, ImageTk

from .asset_library import AssetId, AssetLibrary, AudioDeliveryMismatch
from .asset_media import digest_file
from .asset_semantics import CLASSIFICATIONS, group_of
from .workbench_classify import ClassificationReview
from .workbench_palette import NoVisiblePaletteChange, palette_scene
from .workbench_room_config import (ACTOR_TRACK, ASSEMBLED_TRACKS, available_configurations,
                                    room_configuration_scene)
from .workbench_plugins import load_plugins
from . import bridge_link, library_list, workbench_bridge
from .workbench_sources import SourceLibrary, resolve_project_source, verified_scene_sources
from .workbench_studio import audio_studio, checked_font, font_dialog, matching_archive, room_evidence
from .scene_gif import export_scene_gif
from .workbench_project import MULTI_SCHEMA, project_document, read_project, reference, resolve_project_package, restore_recipe, restore_view, write_project
from .workbench_tooltips import tooltips
from .workbench_crash_log import CrashLog
from .workbench_errors import record_error
from .workbench_music import MidiPlayer, MusicLibrary
from . import workbench_native_audio as native_audio_ui
from . import workbench_music_cues as music_cues_ui
from . import audio_mix
from .special_edition_settings import enabled as special_edition_enabled
from .workbench_playback import MODES, ROOM_TRACKS, filter_room, room_component_rows
from .role_facing import is_mirrored
from .room_objects import load_inventory as load_room_objects, semantic_overlay as room_object_overlay
from .doom_fonts import for_windows
from .doom_import import PACKAGE_ROLE, is_doom
from .font_package import font_of, read_package, write_windows_fonts
from .workbench_descriptions import overlays as generated_descriptions
from . import doom_adlib, piano_roll, soundfonts, workbench_roll as roll_view, workbench_soundfonts
from .workbench_tree import SORTS, VIEWS as TREE_VIEWS, layout as tree_layout, sort_rows
from .workbench_phases import apply_phase, default_phase, phase_options, restarted_scripts
from .workbench_room_overrides import apply_actor_overrides, filter_runs, room_camera, room_override
from . import room_kit_assembly
from . import workbench_export
from .workbench_audio_export import export_sound_dialog, sound_versions
from .workbench_text_source import KIND as FONT_PACKAGE_KIND, resolve_font_package
from .workbench_room_kit import (ARRANGEMENTS, DEFAULT_ARRANGEMENT, KIT_ROLE, click_areas, hidden_by_default,
                                 room_actors,
                                 kit_configuration, shared_boxes, typical_arrangement,
                                 multi_state_objects, suggested_keyframes)
from .object_states import FOLDER as OBJECT_STATES_FOLDER, ObjectStateLibrary, entered_arrangement
from .workbench_pickers import AnimationPickers
from .workbench_import import OutdatedImport, Step, build_import, checked_archive, import_receipt
from .workbench_editor import SceneEditor, load_room, load_room_mask
from .workbench_assets import (
    BUNDLE_ROLE_PREFIX, no_media_note,
    CATEGORIES, DIRECTION, GAMES, UNKNOWN_KINDS, Preferences, asset_name, coverage_summary, default_option, load_costume_motion, functional_coverage, inspector_sections, list_key, matches, media_options, natural_key, open_preview,
)

BG = "#191a1e"
PANEL = "#24252b"
INK = "#f3efe8"
MUTED = "#b9b5af"
ACCENT = "#e8b178"
LEGACY_EDITIONS = {"monkey2": "dos-vga"}
ZOOMS = ("Fit", "1×", "2×", "3×", "4×", "6×", "8×", "12×")
STEP = 1000 / 30


def scrollable_panel(dialog, *, padding=12, width=None):
    """A frame inside a vertically scrolling canvas, so long layer lists are never cut off.

    The dialog opens at its content height, capped at 85% of the screen; the mouse wheel scrolls."""
    canvas = tk.Canvas(dialog, highlightthickness=0, background=BG)
    bar = ttk.Scrollbar(dialog, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    panel = ttk.Frame(canvas, padding=padding)
    window = canvas.create_window((0, 0), window=panel, anchor="nw")

    def fit(_=None):
        canvas.configure(scrollregion=canvas.bbox("all"))
        limit = int(dialog.winfo_screenheight() * 0.85)
        canvas.configure(width=width or panel.winfo_reqwidth(), height=min(panel.winfo_reqheight(), limit))

    panel.bind("<Configure>", fit)
    canvas.bind("<Configure>", lambda event: canvas.itemconfigure(window, width=event.width))

    def wheel(event):
        # Only react while the pointer is over this panel (a pane is a plain frame, so the wheel
        # is bound for the whole application and filtered here).
        if not dialog.winfo_exists():
            return
        under = dialog.winfo_containing(event.x_root, event.y_root)
        if under is None or not str(under).startswith(str(dialog)):
            return
        if canvas.yview() != (0.0, 1.0):
            canvas.yview_scroll(-1 if (event.delta > 0 or getattr(event, "num", 0) == 4) else 1, "units")

    for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        dialog.bind_all(sequence, wheel, add="+")
    return panel


class Workbench:
    def __init__(self, root, preferences, catalogues=(), crash_log=None):
        self.root = root
        self.preferences = preferences
        self.music = MusicLibrary(preferences.path.parent / "music-labels",
                                  special_edition=special_edition_enabled(preferences))
        self.midi = MidiPlayer()
        self.audio_midi = None
        self.room_objects = {}
        self.object_states = {}
        self.object_evidence = ObjectStateLibrary(preferences.path.parent / OBJECT_STATES_FOLDER)
        self.object_arrangement = {}
        self.object_sequences = {}
        self.object_draw_order = {}
        self.object_owned = {}
        self.kit_actors = {}
        self.kit_hidden = set()
        self.kit_camera = {}
        self.room_phase = {}
        self.external_actors = {}
        self.library = self.new_library()
        self.paths = {}
        self.libraries = {}
        self.import_info = {}
        self.import_cache = preferences.path.parent / "game-libraries"
        self.import_progress = SimpleQueue()
        self.records = {}
        self.editions = {}
        self.executor = ThreadPoolExecutor(max_workers=2)
        # Previews have workers of their own: checking the saved libraries at the start can keep the others busy for minutes.
        self.preview_executor = ThreadPoolExecutor(max_workers=2)
        self.jobs = []
        self.errors = []
        self.log_path = preferences.path.with_suffix(".errors.log")
        self.crash_log = crash_log or CrashLog(preferences.path)
        self.generation = 0
        self.preview_future = None
        self.asset_id = None
        self.costume_palettes = {}
        self.costume_initializers = {}
        self.scene = self.image = self.photo = self.audio = None
        self.roll = self.roll_geometry = self.roll_marks = self.roll_loop = None
        self.audio_started = 0.0
        self.side_kind = None
        self.timing = self.unfiltered_scene = None
        self.position = 0.0
        self.playing = False
        self.plugin_commands = []
        self.plugin_overlays = []
        self.loaded_plugins = []
        self.rendered_ms = None
        root.title("ScummBucket")
        root.geometry(preferences.data.get("geometry", "1340x820"))
        root.minsize(1050, 650)
        try:
            root.state("zoomed")  # launch maximized (Windows); other platforms keep the saved size
        except tk.TclError:
            pass
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.report_callback_exception = self.report_callback_exception
        self.build()
        tooltips(self.root)
        for path in catalogues:
            try:
                self.mount(path)
            except (ValueError, OSError, TypeError, KeyError) as exc:
                self.report_error(f"Open explicitly supplied catalogue {path}", exc)
        self.game.set(next(iter(self.editions), ""))
        self.change_library()
        self.restore_future = None
        if preferences.data["libraries"]:
            self.restore_libraries(tuple(preferences.data["libraries"].values()),
                                   preferences.data.get("active_library"))
        if self.crash_log.error is not None:
            self.report_error(f"File away the crash log {self.crash_log.path}", self.crash_log.error)
        elif self.crash_log.notice():
            self.show_error_banner(self.crash_log.notice())
        for path, exc in load_plugins(self, preferences.data.get("plugins", [])):
            self.report_error(f"Load plugin {path}", exc)
        self.poll_after = root.after(20, self.poll)
        self.tick_after = root.after(33, self.tick)
        self.autosave_after = root.after(15000, self.autosave)

    def build(self):
        root = self.root
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(".", background=BG, foreground=INK, font=("Segoe UI", 10),
                        bordercolor="#383940", lightcolor=PANEL, darkcolor=PANEL,
                        troughcolor="#16171b", arrowcolor=MUTED)
        style.configure("TNotebook.Tab", background=PANEL, padding=(13, 6))
        style.map("TNotebook.Tab", background=[("selected", "#533e2e")],
                  foreground=[("selected", ACCENT)])
        style.map("TButton", background=[("disabled", PANEL), ("active", "#3a3431")],
                  foreground=[("disabled", "#858389")])
        style.map("Accent.TButton", background=[("disabled", PANEL), ("active", "#f6c79d")],
                  foreground=[("disabled", "#858389")])
        style.configure("TScrollbar", background=PANEL)
        style.configure("TCheckbutton", indicatorbackground=PANEL)
        style.map("TCheckbutton", background=[("disabled", BG), ("active", PANEL)],
                  foreground=[("disabled", "#858389")])
        style.configure("TButton", padding=(8, 5), background=PANEL)
        style.configure("Accent.TButton", foreground="#1d1713", background=ACCENT)
        style.configure("TCombobox", fieldbackground=PANEL, selectbackground=PANEL,
                        selectforeground=INK, arrowcolor=INK, padding=5)
        style.map("TCombobox", fieldbackground=[("readonly", PANEL)],
                  foreground=[("readonly", INK)])
        style.configure("TEntry", fieldbackground=PANEL, insertcolor=INK, padding=5)
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                        foreground=INK, rowheight=28, borderwidth=0)
        style.map("Treeview", background=[("selected", "#634a37")])
        root.option_add("*TCombobox*Listbox.background", PANEL)
        root.option_add("*TCombobox*Listbox.foreground", INK)
        style.configure("Quiet.TButton", padding=(7, 2), font=("Segoe UI", 9))
        header = ttk.Frame(root, padding=(18, 12))
        header.pack(fill="x")
        ttk.Label(header, text="ScummBucket", font=("Segoe UI Semibold", 20),
                  foreground=ACCENT).pack(side="left")
        self.game = tk.StringVar()
        self.games = ttk.Combobox(header, textvariable=self.game, width=43, state="readonly")
        self.games.pack(side="left", padx=22)
        self.games.bind("<<ComboboxSelected>>", self.change_library)
        self.import_button = ttk.Button(header, text="Import game files…", command=self.choose_game_files)
        self.import_button.pack(side="left")
        self.import_button.configure(style="Quiet.TButton")
        # Rarely used commands live in one Tools menu. The widgets still exist (unpacked) so the
        # code that enables and disables them keeps working; the menu mirrors their state.
        self.verify_button = ttk.Button(header, text="Validate library", command=self.validate)
        self.coverage_button = ttk.Button(header, text="Coverage", command=self.coverage)
        self.tools_button = ttk.Button(header, text="Tools ▾", command=self.tools_menu, style="Quiet.TButton")
        self.tools_button.pack(side="right")
        self.native_audio_button = self.tools_button

        self.tabs = tabs = ttk.Notebook(root)
        tabs.pack(fill="both", expand=True, padx=14)
        explore = ttk.Frame(tabs, padding=(4, 10))
        tabs.add(explore, text="Explore")
        self.create_tab = ttk.Frame(tabs)
        tabs.add(self.create_tab, text="Create")
        project_bar = ttk.Frame(self.create_tab, padding=4)
        project_bar.pack(fill="x")
        for name, command in (("New from room", self.new_from_room), ("New audio-only scene…", self.new_blank_scene),
                              ("Open project…", self.open_project),
                              ("Recent / recover…", self.project_menu), ("Save", self.save_project),
                              ("Save As…", lambda: self.save_project(save_as=True)), ("Close scene", self.close_scene),
                              ("Undo", lambda: self.editor.restore_history("undo")),
                              ("Redo", lambda: self.editor.restore_history("redo")),
                              ("Shortcuts", self.show_shortcuts)):
            ttk.Button(project_bar, text=name, command=command).pack(side="left", padx=2)
        self.document_tabs = ttk.Notebook(self.create_tab)
        self.document_tabs.pack(fill="both", expand=True)
        self.documents = {}
        self.editor = self.new_document()
        self.document_tabs.bind("<<NotebookTabChanged>>", self.switch_document)
        self.bind_shortcuts()
        output = ttk.Frame(tabs, padding=25)
        tabs.add(output, text="Export")
        workbench_export.build_export_tab(self, output)
        tabs.bind("<<NotebookTabChanged>>", self.change_workspace)

        filters = ttk.Frame(explore)
        filters.pack(fill="x", pady=(0, 9))
        ttk.Label(filters, text="Search").pack(side="left", padx=(0, 8))
        self.search = tk.StringVar()
        self.search_box = ttk.Entry(filters, textvariable=self.search, width=36)
        self.search_box.pack(side="left")
        self.search.trace_add("write", self.schedule_refresh)
        root.bind("<Control-f>", lambda event: self.search_box.focus_set())
        self.category = tk.StringVar(value="All assets")
        self.categories = ttk.Combobox(filters, textvariable=self.category, state="readonly", width=23)
        self.categories.pack(side="left", padx=8)
        self.categories.bind("<<ComboboxSelected>>", self.refresh)
        self.view = tk.StringVar(value=self.preferences.data.get("explore_view", TREE_VIEWS[0]))
        if self.view.get() not in TREE_VIEWS:
            self.view.set(TREE_VIEWS[0])
        views = ttk.Combobox(filters, textvariable=self.view, values=TREE_VIEWS, state="readonly", width=9)
        views.pack(side="left", padx=(0, 8))
        views.bind("<<ComboboxSelected>>", self.change_view)
        self.sort_by = tk.StringVar(value=self.preferences.data.get("explore_sort", SORTS[0]))
        if self.sort_by.get() not in SORTS:
            self.sort_by.set(SORTS[0])
        ttk.Label(filters, text="Sort").pack(side="left", padx=(0, 4))
        order = ttk.Combobox(filters, textvariable=self.sort_by, values=SORTS, state="readonly", width=10)
        order.pack(side="left", padx=(0, 8))
        order.bind("<<ComboboxSelected>>", self.change_sort)
        self.media_only = tk.BooleanVar()
        ttk.Checkbutton(filters, text="Has packaged media", variable=self.media_only,
                        command=self.refresh).pack(side="left")
        self.count = ttk.Label(filters, foreground=MUTED)
        self.count.pack(side="right")

        panels = self.panels = ttk.Panedwindow(explore, orient="horizontal")
        self.side = None
        panels.pack(fill="both", expand=True)
        left = ttk.Frame(panels, width=270)
        center = ttk.Frame(panels, width=680)
        right = ttk.Frame(panels, width=300)
        panels.add(left, weight=2)
        panels.add(center, weight=6)
        panels.add(right, weight=2)
        inspector_visible = tk.BooleanVar(value=True)

        def toggle_inspector():
            if inspector_visible.get():
                panels.add(right, weight=2)
            else:
                panels.forget(right)

        ttk.Checkbutton(filters, text="Inspector", variable=inspector_visible,
                        command=toggle_inspector).pack(side="right", padx=12)
        self.tree = ttk.Treeview(left, show="tree", selectmode="browse")
        scroll = ttk.Scrollbar(left, command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.select)
        self.tree.bind("<Double-1>", self.activate_row)
        self.tree.bind("<Button-3>", self.sound_row_menu)

        self.title = ttk.Label(center, text="Select an asset", font=("Segoe UI Semibold", 17))
        self.title.pack(anchor="w", padx=8, pady=(0, 6))
        controls = ttk.Frame(center, padding=(8, 0, 8, 8))
        controls.pack(fill="x")
        self.role = ttk.Combobox(controls, state="disabled", width=35)
        self.role.pack(side="left", fill="x", expand=True)
        self.role.bind("<<ComboboxSelected>>", self.choose_media)
        self.zoom = ttk.Combobox(controls, values=ZOOMS, state="readonly", width=5)
        self.zoom.set("Fit")
        self.zoom.pack(side="left", padx=5)
        self.zoom.bind("<<ComboboxSelected>>", self.draw)
        self.export = ttk.Button(controls, text="Export media", command=self.export_media, state="disabled",
                                 style="Quiet.TButton")
        self.export.pack(side="left")
        self.compose = ttk.Button(controls, text="Use in Create", command=self.send_to_editor, state="disabled",
                                  style="Quiet.TButton")
        self.compose.pack(side="left", padx=(4, 0))
        self.retry_preview = ttk.Button(controls, text="Retry preview", command=self.retry_room_preview)
        self.retry_preview.pack(side="left", padx=(4, 0))
        self.retry_preview.pack_forget()
        self.retry_role = None
        preview = ttk.Frame(center)
        preview.pack(fill="both", expand=True, padx=8)
        self.pickers = AnimationPickers(center, self.choose_role, fill="x", before=preview)
        preview.rowconfigure(0, weight=1)
        preview.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(preview, bg="#111217", highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.canvas_image = self.canvas.create_image(0, 0)
        horizontal = ttk.Scrollbar(preview, orient="horizontal", command=self.canvas.xview)
        vertical = ttk.Scrollbar(preview, command=self.canvas.yview)
        horizontal.grid(row=1, column=0, sticky="ew")
        vertical.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(xscrollcommand=horizontal.set, yscrollcommand=vertical.set)
        self.canvas.bind("<Configure>", self.draw)
        self.canvas.bind("<ButtonPress-1>", lambda event: self.canvas.scan_mark(event.x, event.y))
        self.canvas.bind("<B1-Motion>", lambda event: self.canvas.scan_dragto(event.x, event.y, gain=1))
        self.canvas.bind("<ButtonPress-2>", lambda event: self.canvas.scan_mark(event.x, event.y))
        self.canvas.bind("<B2-Motion>", lambda event: self.canvas.scan_dragto(event.x, event.y, gain=1))
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.bind(sequence, self.wheel_zoom)
        self.preview_note = tk.StringVar()
        ttk.Label(center, textvariable=self.preview_note, foreground=MUTED).pack(anchor="w", padx=8)
        transport = ttk.Frame(center, padding=8)
        transport.pack(fill="x")
        self.play = ttk.Button(transport, text="Play", command=self.toggle_play,
                               style="Accent.TButton", state="disabled")
        self.play.pack(side="left")
        self.steps = []
        for label, action in (("Restart", lambda: self.seek(0)),
                              ("− Frame", lambda: self.step_preview(-1)),
                              ("+ Frame", lambda: self.step_preview(1))):
            button = ttk.Button(transport, text=label, command=action, state="disabled")
            button.pack(side="left", padx=(4, 0))
            self.steps.append(button)
        self.loop_audio = tk.BooleanVar(value=bool(self.preferences.data.get("loop_audio", False)))
        ttk.Checkbutton(transport, text="Loop", variable=self.loop_audio, command=self.change_loop).pack(
            side="left", padx=(8, 0))
        self.speed = ttk.Combobox(transport, values=("0.25", "0.5", "1", "2"), state="readonly", width=4)
        self.speed.set("1")
        self.speed.pack(side="left", padx=4)
        self.time_value = tk.DoubleVar()
        self.timebar = ttk.Scale(transport, from_=0, to=1, variable=self.time_value,
                                 command=self.seek, state="disabled")
        self.timebar.pack(side="left", fill="x", expand=True)

        modes = ttk.Frame(center, padding=(8, 0, 8, 6))
        modes.pack(fill="x")
        self.play_mode = ttk.Combobox(modes, values=MODES, state="disabled", width=22)
        self.play_mode.set(MODES[0])
        self.play_mode.bind("<<ComboboxSelected>>", self.change_play_mode)
        self.room_mode = ttk.Combobox(modes, values=("Static", "Animated", "Layers"), width=10, state="disabled")
        self.room_mode.pack(side="left", padx=(0, 5))
        self.room_mode.bind("<<ComboboxSelected>>", self.select_room_mode)
        self.components = {"Background", "Palette cycling", "Animated objects", "Environmental actors",
                           "Foreground", ACTOR_TRACK, *ASSEMBLED_TRACKS}
        self.layer_button = ttk.Button(modes, text="Room layers", command=self.room_layers, state="disabled",
                                       style="Quiet.TButton")
        self.layer_button.pack(side="left")
        self.show_click_areas = tk.BooleanVar(value=False)
        self.click_area_toggle = ttk.Checkbutton(modes, text="Click areas", variable=self.show_click_areas,
                                                 command=self.draw, state="disabled")
        self.click_area_toggle.pack(side="left", padx=(8, 0))
        self.link_button = ttk.Button(modes, text="Link room ZIP…", command=self.link_room, state="disabled")
        self.timing_note = tk.StringVar()
        ttk.Label(center, textvariable=self.timing_note, foreground=MUTED, wraplength=550).pack(anchor="w", padx=8)

        ttk.Label(right, text="Inspector", font=("Segoe UI Semibold", 14)).pack(anchor="w", padx=8)
        actions = ttk.Frame(right)
        actions.pack(fill="x", padx=8, pady=8)
        self.edit = ttk.Button(actions, text="Edit annotation", command=self.edit_annotation, state="disabled",
                               style="Quiet.TButton")
        self.edit.pack(side="left")
        self.star = ttk.Button(actions, text="Favourite", command=self.favourite, state="disabled",
                               style="Quiet.TButton")
        self.star.pack(side="left", padx=4)
        self.technical = ttk.Button(right, text="Source record…", command=self.show_source_record,
                                    state="disabled", style="Quiet.TButton")
        self.technical.pack(side="bottom", anchor="w", padx=8, pady=(8, 0))
        self.studio = ttk.Button(right, text="Studio…", command=self.open_studio, state="disabled")
        self.costume_palette_button = ttk.Button(right, text="Costume palette...", command=self.choose_costume_palette,
                                                 state="disabled")
        self.costume_init_button = ttk.Button(right, text="Preview initialization...",
                                               command=self.choose_costume_initializer, state="disabled")
        self.details = tk.Text(right, width=32, wrap="word", bg=PANEL, fg=INK,
                               font=("Segoe UI", 10), bd=0, padx=13, pady=12, state="disabled")
        self.details.tag_configure("heading", font=("Segoe UI Semibold", 11),
                                   foreground=ACCENT, spacing1=12, spacing3=4)
        self.details.tag_configure("label", font=("Segoe UI Semibold", 10), foreground=MUTED)
        self.details.tag_configure("value", spacing3=4)
        self.details.tag_configure("muted", foreground=MUTED)
        details_scroll = ttk.Scrollbar(right, command=self.details.yview)
        details_scroll.pack(side="right", fill="y")
        self.details.configure(yscrollcommand=details_scroll.set)
        self.details.pack(fill="both", expand=True, padx=(8, 0))
        self.error_banner = tk.Frame(root, bg="#552e32", padx=12, pady=8)
        self.error_summary = tk.StringVar()
        tk.Label(self.error_banner, textvariable=self.error_summary, bg="#552e32", fg="#fff0ee",
                 anchor="w", justify="left", wraplength=760).pack(side="left", fill="x", expand=True)
        ttk.Button(self.error_banner, text="Error details", command=self.show_errors).pack(side="left", padx=4)
        ttk.Button(self.error_banner, text="Dismiss", command=self.error_banner.pack_forget).pack(side="left")
        self.status = tk.StringVar()
        self.status_label = ttk.Label(root, textvariable=self.status, foreground=MUTED, padding=(18, 8))
        self.status_label.pack(before=self.tabs, side="bottom", fill="x")
        # Determinate import progress; shown only while an import reports how far it is.
        self.progress = ttk.Progressbar(root, mode="determinate", maximum=100)
        self.progress_shown = False
        self.refresh_after = None

    def restore_libraries(self, rows, active):
        cache = self.import_cache.resolve()
        opened = {self.editions[label]: path for label, path in self.paths.items()}
        replaced, rebuilt = {}, {}

        def open_row(row):
            path = Path(row["path"]).resolve()
            receipt = None
            if row.get("origin") == "game-files":
                if not path.is_relative_to(cache):
                    raise ValueError("Imported catalogue is outside the local game-library cache")
                try:
                    receipt = import_receipt(path)
                except OutdatedImport as outdated:
                    # Rebuild once from the recorded original game files.
                    new_path, receipt = build_import(outdated.source, cache, self.import_progress.put)
                    rebuilt[str(path)] = new_path = Path(new_path).resolve()
                    path = new_path
            return path, receipt, self.prepare_library(path, row["edition"], verify=receipt is None)

        def prepare():
            verified, errors, locked = [], [], []

            def attempt(row, failures):
                try:
                    verified.append(open_row(row))
                    return verified[-1][0]
                except (ValueError, OSError, TypeError, KeyError, BadZipFile) as exc:
                    if isinstance(exc, PermissionError) and row.get("origin") == "game-files":
                        # An import folder another Windows identity created (see workbench_import.
                        # staging_directory). It is left on disk; importing again builds beside it.
                        locked.append(str(Path(row["path"]).resolve()))
                    else:
                        failures.append((row, exc))
                return None

            # One library per game: the open one, else the best saved one that opens. The others are set aside.
            groups = library_list.saved_groups(rows, active)
            for identity, group in groups.items():
                chosen, failures = opened.get(identity), []
                for row in group:
                    path = Path(row["path"]).resolve()
                    if chosen is None:
                        chosen = attempt(row, failures)
                        if chosen not in (None, path):
                            replaced[str(path)] = list(identity)        # rebuilt; scenes may still need the old one
                    elif path != chosen:
                        replaced[str(path)] = list(identity)
                for row, exc in failures:
                    if chosen is not None:
                        replaced[str(Path(row["path"]).resolve())] = list(identity)
                    else:
                        errors.append((row["path"], exc))
            grouped = {id(row) for group in groups.values() for row in group}
            failures = []
            for row in rows:
                if id(row) not in grouped:
                    attempt(row, failures)
            errors += [(row.get("path", "settings entry") if isinstance(row, dict) else "settings entry", exc)
                       for row, exc in failures]
            order = {str(row.get("path")): place for place, row in enumerate(rows) if isinstance(row, dict)}
            verified.sort(key=lambda item: order.get(str(item[0]), len(order)))
            return verified, errors, locked

        def complete(result):
            self.restore_future = None
            verified, errors, locked = result
            # An import during this check replaces its game's saved library: the old one is not missing, it is not wanted any more.
            saved = {str(Path(row.get("path", "")).resolve()) for row in self.preferences.data["libraries"].values()}
            errors = [(path, error) for path, error in errors if str(Path(path).resolve()) in saved]
            imported = set(self.editions.values()) - set(opened)
            verified = [row for row in verified if row[2][1] not in imported]
            prior = self.paths.get(self.game.get())
            for path, receipt, prepared in verified:
                if path not in self.paths.values():
                    self.mount(path, receipt=receipt, prepared=prepared)
            chosen = str(rebuilt.get(active, active)) if active else active
            preferred = prior or (Path(chosen).resolve() if chosen else None)
            game = tuple(replaced.get(str(preferred), ()))
            label = next((label for label, path in self.paths.items() if path == preferred),
                         next((label for label, identity in self.editions.items() if identity == game),
                              next(iter(self.editions), "")))
            if self.game.get() != label:
                self.game.set(label)
                self.change_library()
            for path, error in errors:
                self.report_error(f"Restore local library {path}", error)
            if replaced:
                self.preferences.save(library_list.set_aside(self.preferences.data, replaced))
                self.save_settings()
                self.status.set(f"Each game is listed once: {len(replaced)} older librar{'y' if len(replaced) == 1 else 'ies'} "
                                "set aside. Scenes made with one still open.")
            if rebuilt:
                # Forget the outdated entries; the rebuilt libraries are saved in their place.
                libraries = {key: row for key, row in self.preferences.data["libraries"].items()
                             if str(Path(row.get("path", "")).resolve()) not in rebuilt}
                self.preferences.save(dict(self.preferences.data, libraries=libraries))
                self.save_settings()
                self.status.set(f"Rebuilt {len(rebuilt)} game import(s) for this Workbench version.")
            if locked:
                # Forget saved imports this account cannot open; the folders stay on disk.
                libraries = {key: row for key, row in self.preferences.data["libraries"].items()
                             if str(Path(row.get("path", "")).resolve()) not in locked}
                self.preferences.save(dict(self.preferences.data, libraries=libraries))
                self.save_settings()
                self.status.set(
                    f"Skipped {len(locked)} saved game import(s) Windows will not let this account open "
                    f"({', '.join(Path(path).parent.name[:8] + '…' for path in locked)}). "
                    "Import those game files again to rebuild them.")

        self.status.set("Checking saved local libraries in the background…")
        def failed(error):
            self.restore_future = None
        self.restore_future = self.submit("Restore saved libraries", prepare, complete, failed=failed)

    def costume_motion(self, asset_id):
        """Recorded motion of a costume's previews in the current game import."""
        if asset_id is None or self.records[asset_id]["kind"] != "costume":
            return {}
        catalogue = self.paths.get(self.game.get())
        if catalogue is None:
            return {}
        cache = self.__dict__.setdefault("_motion_cache", {})
        if catalogue not in cache:
            cache[catalogue] = load_costume_motion(catalogue)
        return cache[catalogue].get(asset_id.key, {})

    def new_library(self, extra=()):
        # Local music labels and decoded room-object names fill gaps; curated semantics still win.
        return AssetLibrary(generated_overlays=(*self.music.overlays(), *extra))

    def object_state_evidence(self, asset_id):
        """(entered states or None, suggested sequences) for a room asset's kit."""
        inventory = self.current_room_objects()
        if not inventory:
            return None, {}
        room_id = self.records[asset_id]["metadata"].get("id")
        document = self.object_evidence.document(inventory["game"], inventory["edition"])
        return room_kit_assembly.suggestions(document, inventory, inventory["game"], room_id,
                                             self.room_phase.get(asset_id),
                                             external_actors=self.external_actors.get(asset_id, False))

    def room_phase_view(self, asset_id):
        """(room context, sequence runs, phase object states, notes) under the chosen room phase."""
        inventory = self.current_room_objects()
        if not inventory:
            return {}, [], {}, []
        room_id = self.records[asset_id]["metadata"].get("id")
        document = self.object_evidence.document(inventory["game"], inventory["edition"])
        return room_kit_assembly.phase_view(document, inventory["game"], room_id, self.room_phase.get(asset_id),
                                            external_actors=self.external_actors.get(asset_id, False))

    def room_camera_view(self, asset_id, image):
        """The part of a room the entry script's camera range shows, when the kit's crop is on."""
        if not self.kit_camera.get(asset_id, True):
            return None
        inventory = self.current_room_objects()
        if not inventory:
            return None
        room_id = self.records[asset_id]["metadata"].get("id")
        context = self.object_evidence.room_context(inventory["game"], inventory["edition"], room_id) or {}
        view = room_camera(context, image.width, image.height)
        return view if view and view["height"] == image.height else None

    def current_phase(self, asset_id, context=None, document=None):
        """The chosen phase values, or the room's game-start default until the user picks."""
        if asset_id in self.room_phase:
            return self.room_phase[asset_id]
        if context is None:
            inventory = self.current_room_objects()
            if not inventory:
                return {}
            room_id = self.records[asset_id]["metadata"].get("id")
            context = self.object_evidence.room_context(inventory["game"], inventory["edition"], room_id) or {}
            document = self.object_evidence.document(inventory["game"], inventory["edition"])
        return default_phase(phase_options(context, document))

    def room_kit(self, asset_id):
        """The room-object kit in the chosen arrangement, and the entity names it starts hidden.

        Explore and Create both call this; the assembly itself is room_kit_assembly.assemble."""
        inventory = self.current_room_objects()
        document = self.object_evidence.document(inventory["game"], inventory["edition"]) if inventory else None
        return room_kit_assembly.assemble(
            asset_id, self.records[asset_id], inventory, document,
            arrangement=self.object_arrangement.get(asset_id, DEFAULT_ARRANGEMENT),
            user_states=self.object_states.get(asset_id, {}), phase=self.room_phase.get(asset_id),
            draw_order=self.object_draw_order.get(asset_id, "number"),
            owned_objects=self.object_owned.get(asset_id, "hide"),
            sequences=self.object_sequences.get(asset_id, True), actors=self.kit_actors.get(asset_id, True),
            camera=self.kit_camera.get(asset_id, True), external_actors=self.external_actors.get(asset_id, False),
            costumes=self.library_costumes(asset_id.game))

    def library_costumes(self, game):
        return {record["metadata"].get("id") for key, record in self.records.items()
                if record["kind"] == "costume" and key.game == game}

    def room_actors(self, asset_id):
        """Actors the room's scripts place here (SCRIPT-STATIC ALIGNED), from the object-states evidence."""
        inventory = self.current_room_objects()
        if not inventory:
            return []
        room_id = self.records[asset_id]["metadata"].get("id")
        document = self.object_evidence.document(inventory["game"], inventory["edition"])
        return room_kit_assembly.kit_actors(document, inventory, inventory["game"], room_id,
                                            self.library_costumes(asset_id.game), self.room_phase.get(asset_id),
                                            external_actors=self.external_actors.get(asset_id, False))

    def current_room_objects(self):
        catalogue = self.paths.get(self.game.get())
        return self.room_objects.get(Path(catalogue).resolve()) if catalogue else None

    def prepare_library(self, path, edition=None, *, verify=False):
        document = json.loads(Path(path).read_bytes())
        edition = edition or document.get("edition") or LEGACY_EDITIONS.get(document.get("game"))
        inventory = load_room_objects(path)
        extra = (room_object_overlay(inventory),) if inventory else ()
        game, labels = document.get("game"), None
        if is_doom(game):
            self.music.add_catalogue(path, dict(document, edition=edition))
        found = self.music.indexes.get((game, edition))
        if found:
            labels = found[1]
        evidence = self.object_evidence.document(game, edition)
        try:
            extra += (generated_descriptions(dict(document, edition=edition), inventory=inventory,
                                             labels=labels, evidence=evidence),)
        except (KeyError, TypeError, ValueError):
            pass  # descriptions are optional; the catalogue itself was already validated
        for provider in self.plugin_overlays:      # a plugin's semantic overlay for this catalogue, or None
            overlay = provider(document, edition)
            if overlay is not None:
                extra += (overlay,)
        library = self.new_library(extra)
        self.room_objects[Path(path).resolve()] = inventory
        identity = library.register(path, edition=edition, verify=verify)
        self.attach_registered_audio(library)
        if Path(path).resolve().is_relative_to(self.import_cache.resolve()):
            # Native audio rendered from these game files (Native audio › Render…) attaches itself.
            folder = native_audio_ui.native_audio.library_folder(
                self.preferences.path.parent, *identity, library.catalogue_digest(*identity),
                library.archive_sources(*identity))
            problem = native_audio_ui.attach_rendered(library, folder)
            if problem:
                self.audio_problems.append(problem)
        return library, identity

    def native_audio_menu(self):
        menu = native_audio_ui.menu(self)
        try:
            menu.tk_popup(self.native_audio_button.winfo_rootx(),
                          self.native_audio_button.winfo_rooty() + self.native_audio_button.winfo_height())
        finally:
            menu.grab_release()

    def attach_registered_audio(self, library):
        """Attach every registered rendered-audio folder that was made from this library's game files."""
        problems = []
        for folder in self.preferences.data.get("audio_folders", []):
            try:
                library.attach_audio(folder)
            except AudioDeliveryMismatch:
                continue  # rendered from another game or edition
            except (OSError, ValueError, KeyError, TypeError) as exc:
                problems.append(f"{folder}: {exc}")
        self.audio_problems = problems

    def mount(self, path, edition=None, *, receipt=None, verify=False, prepared=None):
        path = Path(path).resolve()
        library, identity = prepared or self.prepare_library(path, edition, verify=verify)
        game, edition = identity
        label = next((key for key, value in self.paths.items() if value == path), None)
        if label is None:
            bridged = bridge_link.library_name(path)
            kind = ("Game files" if receipt or bridged and bridge_link.from_game_files(path)
                    else f"{bridged} (old export)" if bridged else "Portable package")
            base = f"{GAMES.get(game, game)} / {edition} · {kind}"
            label = base
            index = 2
            while label in self.paths:
                label = f"{base} ({index})"
                index += 1
        self.paths[label] = path
        self.libraries[label] = library
        self.editions[label] = identity
        if receipt:
            self.import_info[label] = receipt
        self.games.configure(values=tuple(self.editions))
        if getattr(self, "audio_problems", None):
            self.status.set("Rendered audio not attached: " + "; ".join(self.audio_problems)[:300])
        return label

    def register_portable(self):
        path = filedialog.askopenfilename(parent=self.root, title="Register local portable catalogue",
                                          filetypes=[("Catalogue JSON", "*.json")])
        if not path:
            return
        self.status.set(f"Checking archive provenance and media hashes for {path}…")

        def complete(prepared):
            self.game.set(self.mount(path, prepared=prepared))
            self.change_library()
            library_list.replace_older(self, path, delete=False)
            self.save_settings()

        self.submit(f"Register local catalogue {path}",
                    lambda: self.prepare_library(path, verify=True), complete,
                    failed=lambda exc: self.status.set("Catalogue registration failed. Open Error details."))

    def attach_audio(self):
        label = self.game.get()
        if label not in self.libraries:
            raise ValueError("Select the library the audio was rendered from first")
        path = filedialog.askdirectory(parent=self.root, title="Rendered audio folder (contains media.json)")
        if not path:
            return
        library = self.libraries[label]
        self.status.set(f"Checking {path} against this library's original files and hashes…")

        def attach():
            return library.attach_audio(path)

        def complete(result):
            _, new, present = result
            folders = [folder for folder in self.preferences.data.get("audio_folders", []) if folder != path]
            self.preferences.save(dict(self.preferences.data, audio_folders=[*folders, path]))
            if label == self.game.get():
                # Records are cached per library; rebuild them so sounds list the new audio.
                self.asset_id = None
                self.records = dict(self.library.query(*self.editions[label]))
                self.refresh()
            note = f" ({present:,} more were already in this library)" if present else ""
            self.status.set(f"Attached {new:,} rendered audio files from {path}{note}. "
                            "Select a sound again to see them before the MIDI preview.")

        self.submit(f"Attach rendered audio {path}", attach, complete,
                    failed=lambda exc: self.status.set(f"Audio not attached: {exc}"))

    def import_scene(self):
        label = self.game.get()
        if label not in self.libraries:
            raise ValueError("Select or register the library matching the scene's original game first")
        path = filedialog.askopenfilename(parent=self.root, title="Open compiled scene package",
                                          filetypes=[("Compiled scene ZIP", "*.zip")])
        if not path:
            return
        library, identity = self.libraries[label], self.editions[label]
        catalogue_path = self.paths[label]
        available = self.registered_sources()

        def prepare():
            background = reference(path)
            asset, scene = library.open_scene_package(*identity, path)
            sources = verified_scene_sources(scene, library_list.with_set_aside(
                self, available, library_list.scene_references(scene)))
            if digest_file(Path(path)) != background["sha256"]:
                raise ValueError("Compiled scene changed during validation")
            return asset, scene, load_room_mask(library, asset, scene, "zp01"), background, sources

        def complete(result):
            asset, scene, mask, background, sources = result
            editor = self.editor if not self.editor.model else self.new_document()
            editor.start_room(asset, scene, mask, library, catalogue_path, background, sources)
            self.tabs.select(self.create_tab)
            self.status.set(f"Opened compiled scene {path}")

        self.submit(f"Open compiled scene {path}", prepare, complete)

    def choose_game_files(self):
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Game folder…", command=self.choose_game_folder)
        menu.add_command(label="Game file, ZIP, SE .pak or Doom .wad…", command=self.choose_game_archive)
        menu.add_command(label=workbench_bridge.MENU_LABEL, command=lambda: workbench_bridge.open_window(self))
        menu.add_separator()
        advanced = tk.Menu(menu, tearoff=False)
        advanced.add_command(label="Register portable catalogue (exported package)…", command=self.register_portable)
        advanced.add_command(label="Open compiled scene ZIP…", command=self.import_scene)
        advanced.add_command(label="Attach rendered audio folder…", command=self.attach_audio)
        menu.add_cascade(label="Advanced", menu=advanced)
        try:
            menu.tk_popup(self.import_button.winfo_rootx(),
                          self.import_button.winfo_rooty() + self.import_button.winfo_height())
        finally:
            menu.grab_release()

    def choose_game_folder(self):
        path = filedialog.askdirectory(parent=self.root,
                                       title="Select the original DOS game folder or the Steam Special Edition folder")
        if path:
            self.import_game(path)

    def choose_game_archive(self):
        path = filedialog.askopenfilename(
            parent=self.root, title="Select an original DOS game file, ZIP, Special Edition .pak or Doom .wad",
            filetypes=(("DOS game files, ZIPs, SE paks and Doom WADs", "*.lfl *.lec *.000 *.001 *.zip *.pak *.wad"),
                       ("All files", "*.*")))
        if path:
            self.import_game(path)

    def import_game(self, path):
        self.import_button.configure(state="disabled")
        self.status.set(f"Importing original game files from {path}…")

        def failed(error):
            self.import_button.configure(state="normal")
            self.status.set("Game-file import failed. Open Error details for the decoder report.")

        def complete(result):
            catalogue, receipt = result
            try:
                self.game.set(self.mount(catalogue, receipt=receipt))
                self.change_library()
                replaced = library_list.replace_older(self, catalogue, delete=True)
                self.save_settings()
            finally:
                self.import_button.configure(state="normal")
            operation = "Reopened" if receipt["reused"] else "Imported"
            self.status.set(
                f"{operation} {receipt['asset_count']:,} assets and {receipt['references']:,} media links "
                f"from {receipt['source']}"
                + (f" (classic files from {receipt['pak_source']['pak']})" if receipt.get("pak_source") else "")
                + f" · {receipt['decode_failures']:,} media issues, "
                f"{receipt['unavailable_costume_selections']:,} unavailable costume selections. See Coverage."
                + (f" Skipped {len(receipt['inaccessible_cache_folders'])} earlier import folder(s) Windows "
                   "would not let this account open." if receipt.get("inaccessible_cache_folders") else "")
                + (f" Animations: {receipt['sprite_animations']}." if receipt.get("sprite_animations") else "")
                + (f" {replaced[0]}" if replaced else ""))

        self.submit(f"Import original DOS game from {path}",
                    lambda: build_import(path, self.import_cache, self.import_progress.put),
                    complete, failed=failed)

    def save_settings(self):
        label = self.game.get()
        saved = {row["path"]: row for row in self.preferences.data["libraries"].values()}
        saved.update({str(path): {"path": str(path), "edition": self.editions[key][1],
                                  "origin": "game-files" if key in self.import_info else "portable"}
                      for key, path in self.paths.items()})
        self.preferences.save(dict(self.preferences.data, geometry=self.root.geometry(),
                                   active_library=str(self.paths[label]) if label in self.paths else "",
                                   libraries=saved))

    def change_library(self, event=None):
        label = self.game.get()
        identity = self.editions.get(label)
        for button in (self.verify_button, self.coverage_button):
            button.configure(state="normal" if identity else "disabled")
        self.asset_id = None
        if identity:
            self.library = self.libraries[label]
        self.records = dict(self.library.query(*identity)) if identity else {}
        receipt = self.import_info.get(label)
        self.status.set(f"Game files: {receipt['source']}" if receipt else
                        f"Library made by ScummBucketBridge: {self.paths[label]}"
                        if identity and bridge_link.library_name(self.paths[label]) else
                        f"Portable package {self.paths[label]} — an exported catalogue without the game-import "
                        "extras (decoded object names, room kits, costume motion). Import the game files for those."
                        if identity else "Import your original DOS VGA game files to begin.")
        self.refresh()
        if event is not None:
            self.save_settings()

    def submit(self, operation, action, completed, current=lambda: True, failed=None, *, preview=False):
        future = (self.preview_executor if preview else self.executor).submit(action)
        self.jobs.append((future, operation, completed, current, failed))
        return future

    def show_progress(self, message):
        """Status text plus a percentage bar for import steps that say how far they are."""
        fraction = getattr(message, "fraction", None)
        if fraction is None:
            self.status.set(message)
            return
        self.status.set(f"{message}  ({round(fraction * 100)}%)")
        self.progress["value"] = fraction * 100
        if not self.progress_shown:
            self.progress.pack(before=self.status_label, side="bottom", fill="x", padx=18)
            self.progress_shown = True

    def poll(self):
        while True:
            try:
                self.show_progress(self.import_progress.get_nowait())
            except Empty:
                break
        if self.progress_shown and not self.jobs and getattr(self, "restore_future", None) is None:
            self.progress.pack_forget()
            self.progress_shown = False
        for job in self.jobs[:]:
            future, operation, completed, current, failed = job
            if not future.done():
                continue
            self.jobs.remove(job)
            if future.cancelled() or not current():
                continue
            try:
                completed(future.result())
            except Exception as exc:
                self.report_error(operation, exc)
                if failed is not None:
                    failed(exc)
        self.poll_after = self.root.after(20, self.poll)

    def coverage(self):
        label = self.game.get()
        if label not in self.editions:
            self.status.set("Register a game library to view its coverage.")
            return
        identity = self.editions[label]
        dialog = tk.Toplevel(self.root)
        dialog.title("Library coverage")
        dialog.geometry("740x560")
        dialog.transient(self.root)
        content = tk.Text(dialog, wrap="word", bg=PANEL, fg=INK, padx=12, pady=12)
        scroll = ttk.Scrollbar(dialog, command=content.yview)
        scroll.pack(side="right", fill="y")
        content.configure(yscrollcommand=scroll.set)
        content.pack(fill="both", expand=True)
        path = self.paths[label]
        content.insert("end", f"{identity[0]} / {identity[1]}\n\n")
        for kind, row in coverage_summary(self.records.values()).items():
            details = ", ".join(f"{status}: {total:,}" for status, total in sorted(row["statuses"].items()))
            content.insert("end", f"{kind.title()} · {row['with_media']:,} of {row['records']:,} with media"
                           f" · {row['media_references']:,} references\n  {details}\n")
        content.insert("end", "\nWorkbench capabilities and evidence\n")
        for description, count in functional_coverage(self.records.values()).items():
            content.insert("end", f"{description}: {count:,}\n")
        content.insert("end", "\nWAV references, renderable formats and packaged selections "
                       "describe available inputs. Actual playback and runtime behavior "
                       "require separate verification.\n")
        content.insert("end", "\nCatalogue details\n")
        receipt = self.import_info.get(label)
        if receipt:
            content.insert("end", f"Original game files: {receipt['source']}\n"
                           f"Local cache: {path.parent}\n\n")
            content.insert("end", path.with_name("import-coverage.json").read_text(encoding="utf-8"))
        else:
            content.insert("end", str(path) + "\n\n")
            content.insert("end", json.dumps(self.library.coverage(*identity), indent=2))
        content.configure(state="disabled")

        library = self.libraries[label]
        asset = AssetId(*identity, "native-costume-audit")

        def run_native_audit():
            source = self.palette_archive(asset, library)
            if not source:
                return
            audit_button.configure(state="disabled", text="Auditing native costume selections...")

            def measure():
                from .costume_pose_audit import audit_archive, v5_costume_archive
                from .game_archive import V5Archive

                original = matching_archive(source, asset, library)
                if isinstance(original, V5Archive):
                    original = v5_costume_archive(original.report, original.data)
                result = audit_archive(original)
                return result["counts"], result["resource_counts"]

            def finished(result):
                counts, resources = result
                content.configure(state="normal")
                content.insert("end", "\n\nNative cold-start audit\n")
                for name, total in sorted(counts.items()):
                    content.insert("end", f"{name.replace('_', ' ').capitalize()}: {total:,} selections\n")
                for name, total in sorted(resources.items()):
                    content.insert("end", f"{name.replace('_', ' ').capitalize()}: {total:,} resources\n")
                content.insert("end", "Runtime timing, required initialization, and original RGB palettes need separate evidence.\n")
                content.configure(state="disabled")
                content.see("end")
                audit_button.configure(state="normal", text="Audit native costume selections")

            self.submit("Audit native costume selections", measure, finished, dialog.winfo_exists,
                        lambda exc: audit_button.configure(state="normal", text="Audit native costume selections"))

        audit_button = ttk.Button(dialog, text="Audit native costume selections", command=run_native_audit)
        audit_button.pack(side="bottom", before=content, pady=5)


    def validate(self):
        label = self.game.get()
        identity = self.editions[label]
        path = self.paths[label]
        receipt = self.import_info.get(label)
        self.status.set(f"Validating {path.name}…")

        def check():
            if receipt:
                import_receipt(path)
                sources = json.loads(path.read_bytes())["sources"]
                if checked_archive(Path(receipt["source"])).sources != sources:
                    raise ValueError("Original game files differ from this library. Import the current files again.")
            library = self.new_library()
            library.register(path, edition=identity[1])
            return library.validate(*identity)

        self.submit(f"Validate library {path}", check, lambda result: self.status.set(
            f"{identity[0]} verified · {result['references']:,} media references · "
            f"{result['unique_files']:,} unique files"),
            lambda: self.game.get() == label)

    def schedule_refresh(self, *_):
        if self.refresh_after is not None:
            self.root.after_cancel(self.refresh_after)
        self.refresh_after = self.root.after(125, self.refresh)

    def refresh(self, event=None):
        if self.refresh_after is not None:
            self.root.after_cancel(self.refresh_after)
            self.refresh_after = None
        collections = sorted({name for item in self.preferences.data["annotations"].values()
                              for name in item.get("collections", [])}, key=str.casefold)
        categories = ("All assets", *CATEGORIES, *UNKNOWN_KINDS, "Classified, identity unknown", "Inventory", "Favourites",
                      *(f"Collection · {name}" for name in collections))
        self.categories.configure(values=categories)
        if self.category.get() not in categories:
            self.category.set("All assets")
        self.tree.delete(*self.tree.get_children())
        self.visible = {}
        selected = None
        rows = []
        for asset_id, record in sorted(self.records.items(), key=lambda pair: list_key(*pair)):
            annotation = self.preferences.annotation(asset_id)
            if not matches(record, annotation, self.category.get(), self.search.get(), self.media_only.get(),
                           show_hidden=bool(self.preferences.data.get("show_hidden_assets", False))):
                continue
            name = asset_name(asset_id, record, annotation)
            text = ("★ " if annotation.get("favourite") else "") + name
            if name != asset_id.key:
                text += f" · {asset_id.key}"
            rows.append((asset_id, record, text))

        inventory = self.current_room_objects()
        sound_rooms = (self.object_evidence.sound_rooms(inventory["game"], inventory["edition"])
                       if inventory and self.view.get() == "By room" else None)
        rows = sort_rows(rows, self.sort_by.get(), inventory, sound_rooms)

        def asset_group(asset_id, record):
            annotation = self.preferences.annotation(asset_id)
            group = group_of(record["semantics"])
            if annotation.get("group"):
                return "user-group:" + annotation["group"], annotation["group"]
            if group.get("name"):
                return "source-group:" + group["id"], group["name"]
            return None

        by_key = {"asset:" + asset_id.key: asset_id for asset_id, _, _ in rows}
        for iid, parent, text, is_open in tree_layout(rows, inventory, self.view.get(),
                                                      character_group=asset_group, sound_rooms=sound_rooms):
            self.tree.insert(parent, "end", iid=iid, text=text, open=is_open)
            asset = by_key.get(iid) or by_key.get(iid.partition("@room:")[0])
            if asset is not None:
                self.visible[iid] = asset
                if asset == self.asset_id and (selected is None or "@room:" not in iid):
                    selected = iid
        self.count.configure(text=f"{len(set(self.visible.values())):,} of {len(self.records):,} assets")
        if selected:
            self.tree.selection_set(selected)
            self.tree.see(selected)
            self.inspect()
        else:
            self.select()

    def load_roll(self, role):
        """The piano roll for the selected sound: the notes of its MIDI version, with loop marks."""
        self.roll = self.roll_marks = None
        tag = roll_view.tag_for(role)
        if tag is None or self.asset_id is None:
            return
        folder, _, entry = self.music.entry(self.asset_id)
        row = next((row for row in (entry or {}).get("midi", []) if row["tag"] == tag), None)
        if row is None:
            return
        try:
            self.roll = piano_roll.parse_file(folder / "midi" / row["file"])
        except (OSError, ValueError):
            return
        points = native_audio_ui.loop_points(self, self.asset_id, role)
        self.roll_marks = (points,) if points else None

    def update_playhead(self, now):
        if self.roll is None or self.roll_geometry is None:
            return
        elapsed = now - self.audio_started
        if self.roll_loop:
            if self.roll_loop[0] == "whole":
                elapsed %= max(self.roll_loop[1], 0.001)
            else:
                start, end = self.roll_loop[1]
                elapsed = start + elapsed % max(end - start, 0.001)
        roll_view.move_playhead(self.canvas, self.roll_geometry, elapsed)

    def change_loop(self):
        """Apply the Loop toggle immediately to audio that is already sounding."""
        self.preferences.save(dict(self.preferences.data, loop_audio=self.loop_audio.get()))
        if self.audio and self.playing:
            self.stop()
            self.toggle_play()

    def change_sort(self, event=None):
        self.preferences.save(dict(self.preferences.data, explore_sort=self.sort_by.get()))
        self.refresh()

    def activate_row(self, event):
        """Double-click an asset row: play it as soon as its preview is ready (it loads in the background)."""
        iid = self.tree.identify_row(event.y)
        asset = self.visible.get(iid) if iid else None
        if asset is None:
            return None
        if asset != self.asset_id:
            self.tree.selection_set(iid)
        self.autoplay = asset
        self.start_autoplay()
        return "break"

    def sound_row_menu(self, event):
        """Right-click a sound: export it without waiting for its preview or making a scene."""
        iid = self.tree.identify_row(event.y)
        asset = self.visible.get(iid) if iid else None
        if asset is None or self.records[asset]["kind"] != "sound":
            return None
        self.tree.selection_set(iid)
        ready = bool(sound_versions(self, asset))
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Export audio…" if ready else "Export audio… (no audio rendered yet)",
                         state="normal" if ready else "disabled", command=lambda: export_sound_dialog(self, asset))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    def start_autoplay(self):
        if (getattr(self, "autoplay", None) is None or self.autoplay != self.asset_id
                or not (self.audio or self.scene) or not self.play.instate(["!disabled"])):
            return
        self.autoplay = None
        if self.playing:
            self.stop()
        self.toggle_play()

    def wheel_zoom(self, event):
        """Mouse wheel over the preview: step the zoom, keeping the point under the pointer in place."""
        if self.image is None:
            return None
        up = event.delta > 0 or getattr(event, "num", 0) == 4
        index = ZOOMS.index(self.zoom.get()) if self.zoom.get() in ZOOMS else 0
        if self.zoom.get() == "Fit":
            index = 0
        target = max(0, min(len(ZOOMS) - 1, index + (1 if up else -1)))
        if target == index:
            return "break"
        canvas = self.canvas
        width, height = max(1, canvas.winfo_width()), max(1, canvas.winfo_height())
        region = [float(v) for v in canvas.cget("scrollregion").split()] or [0, 0, width, height]
        old_w, old_h = max(1.0, region[2] - region[0]), max(1.0, region[3] - region[1])
        fx, fy = canvas.canvasx(event.x) / old_w, canvas.canvasy(event.y) / old_h
        self.zoom.set(ZOOMS[target])
        self.draw()
        region = [float(v) for v in canvas.cget("scrollregion").split()]
        new_w, new_h = max(1.0, region[2] - region[0]), max(1.0, region[3] - region[1])
        canvas.xview_moveto(max(0.0, fx - event.x / new_w))
        canvas.yview_moveto(max(0.0, fy - event.y / new_h))
        return "break"

    def tools_menu(self):
        """Rarely used commands, kept out of the main layout. Entries mirror the state of their widgets."""
        def state(widget):
            return "normal" if str(widget.cget("state")) != "disabled" else "disabled"

        menu = tk.Menu(self.root, tearoff=False)
        has_library = self.game.get() in self.editions
        shown = tk.BooleanVar(value=bool(self.preferences.data.get("show_hidden_assets", False)))

        def toggle_hidden():
            self.preferences.save(dict(self.preferences.data, show_hidden_assets=shown.get()))
            self.refresh()

        menu.add_checkbutton(label="Show unused sounds and empty slots", variable=shown, command=toggle_hidden)
        menu._keep = shown
        menu.add_command(label="Review classifications…", state="normal" if has_library else "disabled",
                         command=lambda: ClassificationReview(self))
        menu.add_command(label="Validate library", command=self.validate, state=state(self.verify_button))
        menu.add_command(label="Coverage", command=self.coverage, state=state(self.coverage_button))
        menu.add_cascade(label="Native audio", menu=native_audio_ui.menu(self))
        menu.add_cascade(label="Music cues", menu=music_cues_ui.menu(self))
        menu.add_command(label="Soundfonts…", command=lambda: workbench_soundfonts.open_panel(self))
        menu.add_separator()
        menu.add_command(label="Link room ZIP…", command=self.link_room, state=state(self.link_button))
        menu.add_command(label="Costume palette…", command=self.choose_costume_palette,
                         state=state(self.costume_palette_button))
        menu.add_command(label="Preview initialization…", command=self.choose_costume_initializer,
                         state=state(self.costume_init_button))
        menu.add_command(label=str(self.studio.cget("text")), command=self.open_studio, state=state(self.studio))
        if self.plugin_commands:
            menu.add_separator()
            for label, command in self.plugin_commands:
                menu.add_command(label=label, command=command)
        try:
            menu.tk_popup(self.tools_button.winfo_rootx(),
                          self.tools_button.winfo_rooty() + self.tools_button.winfo_height())
        finally:
            menu.grab_release()

    def change_view(self, event=None):
        self.preferences.save(dict(self.preferences.data, explore_view=self.view.get()))
        self.refresh()

    def select(self, event=None):
        selection = self.tree.selection()
        asset_id = self.visible.get(selection[0]) if selection else None
        if asset_id == self.asset_id and event is not None:
            return
        self.asset_id = asset_id
        if getattr(self, "autoplay", None) != asset_id:
            self.autoplay = None
        motion = self.costume_motion(asset_id)
        self.options = (media_options(self.records[asset_id], self.preferences.annotation(asset_id), motion)
                        if asset_id else [])
        if asset_id and self.records[asset_id]["kind"] == "sound":
            native = any(suffix == ".wav" for _, _, suffix in self.options)
            self.options.extend(self.music.options(
                asset_id, include_midi=not native_audio_ui.midi_hidden(self, asset_id) and (
                    not native or native_audio_ui.show_midi(self.preferences)),
                include_special_edition=special_edition_enabled(self.preferences)))
            self.options.extend(doom_adlib.options(self.records[asset_id]))
            _, _, entry = self.music.entry(asset_id)
            self.options.extend(soundfonts.options(self.preferences, (entry or {}).get("midi", [])))
        self.linked_rooms = {}
        self.room_variants = {}
        self.archive_preview = None
        self.components = {name for name in self.components if not name.startswith("Hide room/")}
        room = bool(asset_id and self.records[asset_id]["kind"] == "room")
        if room:
            self.room_variants = available_configurations(asset_id, self.records[asset_id])
            kit, hidden = self.room_kit(asset_id)
            self.kit_hidden = set(hidden)
            if kit:
                self.room_variants[KIT_ROLE] = kit
                for name in hidden:
                    if ("Show room/" + name) not in self.components:
                        self.components.add("Hide room/" + name)
            for role, config in self.room_variants.items():
                self.options.append((f"Assembled · {config['label']}", role, ".zip"))
            for link in self.preferences.data.get("room_scenes", {}).get(self.room_link_key(), []):
                role = "local_scene_" + link["sha256"][:16]
                self.linked_rooms[role] = link
                self.options.append((f"Local animation · {Path(link['path']).stem}", role, ".zip"))
        if room and self.records[asset_id]["metadata"].get("palette_cycles"):
            self.options.append(("Palette cycle · archive-only preview", "archive_palette_preview", ".zip"))
        animated = None
        if room:
            curated = {role: row for role, row in self.room_variants.items() if role != KIT_ROLE}
            can_compile = ((curated or self.records[asset_id]["metadata"].get("palette_cycles")) and
                           self.palette_archive(asset_id, self.library, prompt=False))
            animated = self.animated_room_index(allow_archive=bool(can_compile))
            # An assembled preview is the default whenever the room has one (curated first).
            assembled = [i for i, (_, role, _) in enumerate(self.options) if role in self.room_variants]
            assembled.sort(key=lambda i: self.options[i][1] == KIT_ROLE)
            if assembled:
                animated = assembled[0]
        self.room_mode.configure(state="readonly" if room else "disabled")
        mode = "Assembled" if animated is not None and self.options[animated][1] in self.room_variants else "Animated"
        modes = ["Static"]
        if self.room_variants:
            modes.append("Assembled")
        if room and (self.animated_room_index() is not None or
                     self.records[asset_id]["metadata"].get("palette_cycles") or
                     any(configuration.get("palette_cycle") for configuration in self.room_variants.values())):
            modes.append("Animated")
        if room and any(suffix == ".zip" for _, _, suffix in self.options):
            modes.append("Layers")
        self.room_mode.configure(values=modes)
        self.room_mode.set(mode if animated is not None else "Static" if room else "")
        self.link_button.configure(state="normal" if room else "disabled")
        self.click_area_toggle.configure(
            state="normal" if room and click_areas(self.current_room_objects(),
                                                   self.records[asset_id]["metadata"].get("id")) else "disabled")
        self.role.configure(values=[label for label, _, _ in self.options],
                            state="readonly" if self.options else "disabled")
        self.role.set("")
        if self.options:
            self.role.current(animated if animated is not None else default_option(self.options, motion))
        self.pickers.load(self.records[asset_id] if asset_id else None, self.options)
        self.inspect()
        self.choose_media()

    def inspect(self):
        asset_id = self.asset_id
        self.details.configure(state="normal")
        self.details.delete("1.0", "end")
        self.title.configure(text="Select an asset")
        for button in (self.edit, self.star, self.technical):
            button.configure(state="normal" if asset_id else "disabled")
        kind = self.records[asset_id]["kind"] if asset_id else None
        self.costume_palette_button.configure(state="normal" if kind == "costume" else "disabled")
        self.costume_init_button.configure(state="normal" if kind == "costume" and self.options else "disabled")
        studio = {"font": "Font Studio…", "sound": "Audio Studio…"}
        if asset_id and is_doom(asset_id.game):
            # The studios read SCUMM files; a Doom font comes with a package that Font Studio can open.
            studio = {"font": "Font Studio…"} if self.has_font_package(self.records[asset_id]) else {}
        if asset_id and asset_id.game == "monkey2":
            studio.update(room="Environmental evidence…", object="Environmental evidence…")
        self.export.configure(text="Export audio…" if kind == "sound" else "Export media")
        self.studio.configure(text=studio.get(kind, "Studio…"),
                              state="normal" if kind in studio else "disabled")
        if asset_id:
            record = self.records[asset_id]
            annotation = self.preferences.annotation(asset_id)
            self.title.configure(text=asset_name(asset_id, record, annotation))
            self.star.configure(text="Unfavourite" if annotation.get("favourite") else "Favourite")
            for heading, rows in inspector_sections(asset_id, record, annotation):
                self.details.insert("end", heading + "\n", "heading")
                for label, value in rows:
                    self.details.insert("end", f"{label}  ", "label")
                    self.details.insert("end", value + "\n", "value")
        else:
            self.details.insert("end", "Select an asset to see its details.", "muted")
        self.details.configure(state="disabled")

    def choose_costume_initializer(self):
        index = self.role.current()
        if index < 0 or not (target := DIRECTION.fullmatch(self.options[index][1])):
            return
        asset, role = self.asset_id, self.options[index][1]
        directions = {int(match[1]) for _, option, _ in self.options
                      if (match := DIRECTION.fullmatch(option)) and match[2] == target[2]}
        animation = simpledialog.askinteger(
            "Authored preview initialization",
            f"Initialization animation for facing {target[2]} degrees: "
            f"{', '.join(map(str, sorted(directions)))}. Enter -1 to reset. This is an authored preview.",
            initialvalue=1 if 1 in directions else min(directions), minvalue=-1, maxvalue=255, parent=self.root)
        if animation is None:
            return
        if animation == -1:
            self.costume_initializers.pop((asset, role), None)
        elif animation in directions:
            ticks = simpledialog.askinteger("Initialization ticks", "Advance the initialization by this many ticks:",
                                            initialvalue=0, minvalue=0, maxvalue=10000, parent=self.root)
            if ticks is None:
                return
            self.costume_initializers[asset, role] = (animation, ticks)
        else:
            self.status.set(f"Animation {animation} has no packaged selection in this direction.")
            return
        self.choose_media()

    def choose_costume_palette(self):
        asset = self.asset_id
        room = simpledialog.askinteger(
            "Costume preview palette",
            "Physical room ID for the original archive CLUT. Enter 0 to restore the packaged palette. "
            "This changes Explore only.",
            initialvalue=self.costume_palettes.get(asset, (0, None))[0], minvalue=0, maxvalue=255,
            parent=self.root)
        if room is None:
            return
        if room == 0:
            self.costume_palettes.pop(asset, None)
        else:
            source = self.palette_archive(asset, self.library)
            if not source:
                return
            self.costume_palettes[asset] = (room, source)
        self.choose_media()

    @staticmethod
    def has_font_package(record):
        return record["kind"] == "font" and any(ref["role"] == PACKAGE_ROLE for ref in record.get("media", ()))

    def open_studio(self):
        asset, library = self.asset_id, self.library
        if asset is None:
            return
        record = self.records[asset]
        if self.has_font_package(record):
            fonts = [key for key, row in self.records.items() if self.has_font_package(row)]

            def read():
                return {key: for_windows(read_package(library.media_path(key, PACKAGE_ROLE))[0]) for key in fonts}

            def show(packages):
                facts = {"game": asset.game, "edition": asset.edition, "sources": library.archive_sources(asset.game, asset.edition),
                         "unicode_mapping": packages[asset]["provenance"]["unicode_mapping"]}
                rows = [(key.key, lambda package=package: package) for key, package in packages.items()]
                font_dialog(self, asset, record["metadata"], None, font_of(packages[asset]), package=packages[asset],
                            export_all=lambda folder: write_windows_fonts(rows, folder, facts))

            self.submit(f"Open Font Studio for {asset.key}", read, show)
        elif record["kind"] in {"font", "room", "object"}:
            source = self.palette_archive(asset, library)
            if not source:
                return
            if record["kind"] == "font":
                metadata = record["metadata"]
                self.submit(f"Open Font Studio for {asset.key}",
                            lambda: checked_font(Path(source), asset, library, metadata),
                            lambda result: font_dialog(self, asset, metadata, *result))
            elif asset.game == "monkey2":
                self.submit(f"Audit environmental evidence for {asset.key}",
                            lambda: room_evidence(Path(source), asset, library, record),
                            lambda result: self.show_environmental_evidence(asset, result, source))
        elif record["kind"] == "sound":
            audio_studio(self, asset, library, record)

    def show_environmental_evidence(self, asset, record, source):
        room = record["room"]
        if "object" in record:
            related = [(f"Room {room}", f"room:{room}")]
        else:
            related = [(f"Object {row['object_id']} · {row['stored_states']} stored states",
                        f"object:{room}:{row['object_id']}") for row in record["object_index"]]
        self.record_dialog(asset, record, "Environmental evidence", source, related=related)

    def reveal_related_asset(self, asset):
        if asset not in self.records:
            self.status.set(f"{asset.key} is unavailable in the active catalogue.")
            return
        self.category.set("All assets")
        self.search.set("")
        self.media_only.set(False)
        self.refresh()
        key = f"asset:{asset.key}"
        self.tree.selection_set(key)
        self.tree.see(key)
        self.select()

    def show_source_record(self):
        asset_id = self.asset_id
        if asset_id is None:
            return
        label = self.game.get()
        receipt = self.import_info.get(label)
        provenance = f"Game files: {receipt['source']}" if receipt else str(self.paths[label])
        self.record_dialog(asset_id, self.records[asset_id], "Source record", provenance)

    def record_dialog(self, asset_id, record, title, provenance, *, related=()):
        dialog = tk.Toplevel(self.root)
        dialog.title(f"{title} · {asset_id.game} / {asset_id.key}")
        dialog.transient(self.root)
        dialog.geometry("780x600")
        dialog.configure(bg=BG)
        header = ttk.Frame(dialog, padding=10)
        header.pack(fill="x")
        ttk.Label(header, text=provenance,
                  wraplength=540).pack(side="left", fill="x", expand=True)
        payload = json.dumps(record, indent=2, ensure_ascii=False)

        def copy_record():
            dialog.clipboard_clear()
            dialog.clipboard_append(payload)
            copy.configure(text="Copied")

        copy = ttk.Button(header, text="Copy JSON", command=copy_record)
        copy.pack(side="right")
        visible = {label: key for label, key in related
                   if AssetId(asset_id.game, asset_id.edition, key) in self.records}
        if visible:
            navigation = ttk.Frame(dialog, padding=(10, 0, 10, 8))
            navigation.pack(fill="x")
            picker = ttk.Combobox(navigation, state="readonly", values=list(visible), width=42)
            picker.current(0)
            picker.pack(side="left")
            ttk.Button(navigation, text="Show in Explore", command=lambda: self.reveal_related_asset(
                AssetId(asset_id.game, asset_id.edition, visible[picker.get()]))).pack(side="left", padx=6)
        content = tk.Text(dialog, wrap="word", bg=PANEL, fg=INK, padx=12, pady=10)
        scroll = ttk.Scrollbar(dialog, command=content.yview)
        content.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        content.pack(fill="both", expand=True)
        content.insert("end", payload)
        content.configure(state="disabled")
        dialog.bind("<Escape>", lambda event: dialog.destroy())

    def favourite(self):
        annotation = self.preferences.annotation(self.asset_id)
        self.preferences.annotate(self.asset_id, dict(annotation, favourite=not annotation.get("favourite")))
        self.refresh()

    def edit_annotation(self):
        asset_id = self.asset_id
        annotation = self.preferences.annotation(asset_id)
        dialog = tk.Toplevel(self.root)
        dialog.title("Edit annotation")
        dialog.transient(self.root)
        dialog.configure(bg=BG)
        dialog.grab_set()
        form = ttk.Frame(dialog, padding=18)
        form.pack(fill="both", expand=True)
        fields = {}
        for row, (name, label) in enumerate((
            ("name", "Display name"), ("description", "Description"), ("tags", "Tags (comma-separated)"),
            ("classification", "Classification"), ("group", "Character or cue group"),
            ("collections", "Collections (comma-separated)"),
        )):
            value = annotation.get(name, "")
            var = tk.StringVar(value=", ".join(value) if isinstance(value, list) else value)
            fields[name] = var
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=5)
            widget = (ttk.Combobox(form, textvariable=var, state="readonly",
                                   values=("", *sorted(CLASSIFICATIONS)))
                      if name == "classification" else ttk.Entry(form, textvariable=var, width=42))
            widget.grid(row=row, column=1, sticky="ew")

        def save():
            update = {name: var.get().strip() for name, var in fields.items()}
            for name in ("tags", "collections"):
                update[name] = list(dict.fromkeys(
                    item.strip() for item in update[name].split(",") if item.strip()))
            if update["classification"]:
                update["classification_status"] = "user-confirmed"
            self.preferences.annotate(asset_id, dict(annotation, **update))
            dialog.destroy()
            self.refresh()

        ttk.Button(form, text="Save annotation", style="Accent.TButton", command=save).grid(
            row=len(fields), column=1, sticky="e", pady=(12, 0))
        dialog.bind("<Escape>", lambda event: dialog.destroy())

    def room_link_key(self):
        return json.dumps([str(self.paths[self.game.get()]), self.asset_id.key])

    def animated_room_index(self, allow_archive=False):
        packaged = next((i for i, (_, role, suffix) in enumerate(self.options)
                         if suffix == ".zip" and role not in ("archive_palette_preview", KIT_ROLE) and
                         (allow_archive or not role.startswith("room_configuration_"))), None)
        if packaged is not None or not allow_archive:
            return packaged
        return next((i for i, (_, role, _) in enumerate(self.options)
                     if role == "archive_palette_preview"), None)

    def link_room(self):
        path = filedialog.askopenfilename(parent=self.root, title="Link a compiled room scene",
                                          filetypes=[("Compiled scene ZIP", "*.zip")])
        if not path:
            return
        path = Path(path).resolve()
        library, asset, key = self.library, self.asset_id, self.room_link_key()
        def prepare():
            try:
                with ZipFile(path) as package:
                    compiled = "scene.json" in package.namelist()
            except BadZipFile:
                compiled = False
            if not compiled:
                raise ValueError("That file isn't a compiled room scene (it has no scene.json). Game files are "
                                 "added with Import game files…, and assembled rooms are built in the Workbench.")
            checksum = digest_file(path)
            room, _ = library.open_scene_package(asset.game, asset.edition, path)
            if room != asset or digest_file(path) != checksum:
                raise ValueError("Package does not match the selected room or changed during validation")
            return {"path": str(path), "sha256": checksum}
        def complete(link):
            links = dict(self.preferences.data.get("room_scenes", {}))
            links[key] = [row for row in links.get(key, []) if row["path"] != link["path"]] + [link]
            self.preferences.save(dict(self.preferences.data, room_scenes=links))
            if self.asset_id == asset and self.room_link_key() == key:
                self.select()
        self.submit(f"Link room scene {path}", prepare, complete)

    def select_room_mode(self, event=None):
        if self.room_mode.get() == "Layers":
            if self.unfiltered_scene is None:
                index = self.animated_room_index(allow_archive=True)
                if index is not None:
                    self.role.current(index)
                    self.choose_media()
            else:
                self.room_layers()
            return
        mode = self.room_mode.get()
        if mode == "Assembled":
            index = next((i for i, (_, role, _) in enumerate(self.options) if role in self.room_variants), None)
        elif mode == "Animated":
            index = self.animated_room_index(allow_archive=True)
        else:
            index = next((i for i, (_, role, _) in enumerate(self.options) if role == "room_layer"), None)
        if index is not None:
            self.role.current(index)
            self.choose_media()
        else:
            self.room_mode.set("Static")
            self.timing_note.set("Static-only or partial coverage · no compiled room animation linked.")

    def open_side_panel(self, title, kind="panel"):
        """A closeable pane at the right edge of Explore; returns its empty body frame."""
        self.close_side_panel()
        frame = ttk.Frame(self.panels, width=340)
        head = ttk.Frame(frame, padding=(8, 0, 4, 4))
        head.pack(fill="x")
        ttk.Label(head, text=title, font=("Segoe UI Semibold", 12)).pack(side="left")
        ttk.Button(head, text="✕", width=3, style="Quiet.TButton", command=self.close_side_panel).pack(side="right")
        body = ttk.Frame(frame)
        body.pack(fill="both", expand=True)
        self.panels.add(frame, weight=2)
        self.side, self.side_kind = frame, kind
        return body

    def close_side_panel(self):
        frame, self.side, self.side_kind = getattr(self, "side", None), None, None
        if frame is not None:
            try:
                self.panels.forget(frame)
            except tk.TclError:
                pass
            frame.destroy()

    def room_layers(self):
        holder = self.open_side_panel("Room layers", kind="layers")
        panel = scrollable_panel(holder, width=330)
        configured = self.unfiltered_scene.source.get("room_configuration", {}) if self.unfiltered_scene else {}
        tracks = tuple(dict.fromkeys(row["category"] for row in configured.get("components", ())))
        if configured.get("actors"):
            tracks += (ACTOR_TRACK,)
        layers = ["Background", *(tracks or ROOM_TRACKS), "Depth masks"]
        if self.unfiltered_scene and self.unfiltered_scene.palette_frames:
            layers.insert(1, "Palette cycling")
        for name in layers:
            flag = tk.BooleanVar(value=name in self.components)
            def change(name=name, flag=flag):
                if flag.get():
                    self.components.add(name)
                else:
                    self.components.discard(name)
                self.apply_room_filter()
            label = "Object layers" if name == "Animated objects" else name
            ttk.Checkbutton(panel, text=label, variable=flag, command=change).pack(anchor="w")
        if self.unfiltered_scene and self.unfiltered_scene.entities:
            ttk.Separator(panel).pack(fill="x", pady=6)
            for name, label in room_component_rows(self.unfiltered_scene):
                key = f"Hide room/{name}"
                visible = tk.BooleanVar(value=key not in self.components)

                def toggle(key=key, visible=visible, name=name):
                    if visible.get():
                        self.components.discard(key)
                        self.components.add("Show room/" + name)
                    else:
                        self.components.add(key)
                        self.components.discard("Show room/" + name)
                    self.apply_room_filter()

                ttk.Checkbutton(panel, text=label, variable=visible, command=toggle).pack(anchor="w")
        index = self.role.current()
        if index >= 0 and self.options[index][1] == KIT_ROLE and self.asset_id is not None:
            asset = self.asset_id
            room_id = self.records[asset]["metadata"].get("id")
            choices = self.object_states.setdefault(asset, {})
            rows = multi_state_objects(self.current_room_objects(), room_id)
            entered, suggestions = self.object_state_evidence(asset)
            if self.current_room_objects():
                ttk.Separator(panel).pack(fill="x", pady=6)
                line = ttk.Frame(panel)
                line.pack(anchor="w", fill="x")
                ttk.Label(line, text="Arrangement").pack(anchor="w")
                arrangement = tk.StringVar(value=ARRANGEMENTS[self.object_arrangement.get(asset, DEFAULT_ARRANGEMENT)])
                chooser = ttk.Combobox(line, textvariable=arrangement, state="readonly", width=34,
                                       values=list(ARRANGEMENTS.values()))
                chooser.pack(anchor="w", pady=(2, 0))
                settled = len(entered or {})
                shared = sum(len(group) - 1 for group in shared_boxes(self.current_room_objects(), room_id))
                ttk.Label(panel, foreground=MUTED, wraplength=300, justify="left",
                          text=(f"Typical view: {settled} state(s) the entry script sets unconditionally "
                                "(SCRIPT-STATIC ALIGNED), otherwise each object's first state; "
                                f"{shared} alternative(s) sharing a box hidden (the engine shows one per box); "
                                "solid covers and placeholders hidden. As the game starts: the index's initial "
                                "states (ARCHIVE DECODED) plus the entry script; most objects start hidden. "
                                "None of this is runtime-verified.")).pack(anchor="w")

                def arrange(event=None):
                    key = next(name for name, label in ARRANGEMENTS.items() if label == arrangement.get())
                    self.object_arrangement[asset] = key
                    choices.clear()
                    self.components = {name for name in self.components
                                       if not name.startswith(("Hide room/room-object-", "Show room/room-object-"))}
                    kit, hidden = self.room_kit(asset)
                    self.room_variants[KIT_ROLE] = kit
                    self.components.update("Hide room/" + name for name in hidden)
                    self.kit_hidden = set(hidden)
                    self.close_side_panel()
                    self.choose_media()
                    self.root.after_idle(self.room_layers)

                chooser.bind("<<ComboboxSelected>>", arrange)
                def rebuild_kit():
                    kit, hidden = self.room_kit(asset)
                    self.room_variants[KIT_ROLE] = kit
                    # Swap the previous default hides for the new ones; hides the user chose stay.
                    self.components -= {"Hide room/" + name for name in self.kit_hidden}
                    self.components.update("Hide room/" + name for name in hidden
                                           if "Show room/" + name not in self.components)
                    self.kit_hidden = set(hidden)
                    self.close_side_panel()
                    self.choose_media()
                    self.root.after_idle(self.room_layers)

                owned = tk.BooleanVar(value=self.object_owned.get(asset, "hide") == "show")

                def toggle_owned(owned=owned):
                    self.object_owned[asset] = "show" if owned.get() else "hide"
                    rebuild_kit()

                ttk.Checkbutton(panel, variable=owned, command=toggle_owned,
                                text="Show objects the scripts give away or pick up (suggested/AUTHORED; "
                                     "hidden by default: SCRIPT-STATIC ALIGNED)").pack(anchor="w")

                inventory = self.current_room_objects()
                game_room = self.records[asset]["metadata"].get("id")
                document = self.object_evidence.document(inventory["game"], inventory["edition"])
                context = self.object_evidence.room_context(inventory["game"], inventory["edition"], game_room)
                options = phase_options(context, document)
                if options:
                    ttk.Label(panel, text="Room phase", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(8, 0))
                    ttk.Label(panel, foreground=MUTED, wraplength=300, justify="left",
                              text="Story variables the room's scripts test (SCRIPT-STATIC ALIGNED). Pick values to "
                                   "keep only the actors, object states and sequences that version of the room "
                                   "shows. 'Any' ignores a variable.").pack(anchor="w")
                    chosen = dict(self.current_phase(asset, context, document))
                    if asset not in self.room_phase and chosen:
                        ttk.Label(panel, foreground=MUTED, wraplength=300, justify="left",
                                  text="Opened at the game-start version: story variables at 0 "
                                       "(AUTHORED default). Pick 'Any' to see every branch.").pack(anchor="w")
                    for row in options:
                        line = ttk.Frame(panel)
                        line.pack(anchor="w", fill="x")
                        labels = ["Any"] + [option["label"] for option in row["options"]]
                        current = next((option["label"] for option in row["options"]
                                        if row["variable"] in chosen and option["value"] == chosen[row["variable"]]),
                                       "Any")
                        pick = tk.StringVar(value=current)

                        def choose(_=None, row=row, pick=pick):
                            values = dict(self.current_phase(asset, context, document))
                            match = next((option for option in row["options"] if option["label"] == pick.get()), None)
                            if match is None:
                                values.pop(row["variable"], None)
                            else:
                                values[row["variable"]] = match["value"]
                            self.room_phase[asset] = values
                            rebuild_kit()

                        box = ttk.Combobox(line, textvariable=pick, values=labels, state="readonly", width=22)
                        box.bind("<<ComboboxSelected>>", choose)
                        box.pack(side="left")
                        ttk.Label(line, foreground=MUTED,
                                  text=f"  {row['variable']} · {row['operations']} operations · "
                                       f"{row['writers'] or 'writer not found'}"
                                  ).pack(side="left")
                    _, _, _, notes = self.room_phase_view(asset)
                    for note in notes:
                        ttk.Label(panel, foreground=MUTED, wraplength=300, justify="left",
                                  text=f"Inferred: {note}").pack(anchor="w")
                    external = tk.BooleanVar(value=self.external_actors.get(asset, False))

                    def toggle_external(external=external):
                        self.external_actors[asset] = external.get()
                        rebuild_kit()

                    ttk.Checkbutton(panel, variable=external, command=toggle_external,
                                    text="Also include actors placed by cutscenes and global scripts").pack(anchor="w")
                override = room_override(inventory["game"], game_room)
                if override.get("note"):
                    ttk.Label(panel, foreground=MUTED, wraplength=300, justify="left",
                              text=f"Room research applied: {override['note']} (docs/research/"
                                   "MI1_ROOM_LEFTOVERS_20261208.md, SCRIPT-STATIC ALIGNED).").pack(anchor="w")
                metadata = self.records[asset]["metadata"]
                width, height = metadata.get("size") or (metadata.get("width"), metadata.get("height"))
                view = room_camera(context, width, height)
                if view:
                    crop = tk.BooleanVar(value=self.kit_camera.get(asset, True))

                    def toggle_crop(crop=crop):
                        self.kit_camera[asset] = crop.get()
                        rebuild_kit()

                    ttk.Checkbutton(panel, variable=crop, command=toggle_crop,
                                    text=f"Show only the game's {view['label']}").pack(anchor="w")
                actors = self.room_actors(asset)
                if actors:
                    include = tk.BooleanVar(value=self.kit_actors.get(asset, True))

                    def toggle_actors(include=include):
                        self.kit_actors[asset] = include.get()
                        rebuild_kit()

                    ttk.Checkbutton(panel, variable=include, command=toggle_actors,
                                    text=f"Include actors placed by room scripts ({len(actors)})").pack(anchor="w")
                    for actor in actors:
                        ttk.Label(panel, foreground=MUTED,
                                  text=f"  {actor['label']} at {tuple(actor['position'])}"
                                       + (" · parked off-screen, hidden" if actor["hidden"] else "")).pack(anchor="w")
                    ttk.Label(panel, foreground=MUTED, wraplength=300, justify="left",
                              text="Costume, position, facing and animation come from the entry script and the locals "
                                   "it starts (SCRIPT-STATIC ALIGNED). Conditional actors appear only in some "
                                   "game states. Toggle each one under the room's layers.").pack(anchor="w")
                if suggestions:
                    sequence = tk.BooleanVar(value=self.object_sequences.get(asset, True))

                    def toggle_sequences(sequence=sequence):
                        self.object_sequences[asset] = sequence.get()
                        rebuild_kit()

                    ttk.Checkbutton(panel, variable=sequence, command=toggle_sequences,
                                    text=f"Animate script-backed state sequences, also offered as Create keyframes "
                                         f"({len(suggestions)} object(s))").pack(anchor="w")
                    for obj, suggestion in sorted(suggestions.items()):
                        ttk.Label(panel, foreground=MUTED, text=f"  object {obj}: {suggestion['description']}"
                                  ).pack(anchor="w")
                    order = tk.BooleanVar(value=self.object_draw_order.get(asset, "number") == "scripts")

                    def toggle_order(order=order):
                        self.object_draw_order[asset] = "scripts" if order.get() else "number"
                        rebuild_kit()

                    ttk.Checkbutton(panel, variable=order, command=toggle_order,
                                    text="Draw script-drawn pieces above static pieces inside their box "
                                         "(AUTHORED, off by default = object-number order)").pack(anchor="w")
                    ttk.Label(panel, foreground=MUTED, wraplength=300, justify="left",
                              text="Order and delays are descumm-aligned; breakHere is converted at 6 jiffies "
                                   "(RUNTIME OBSERVED in Room 7); waits are given 1 s (AUTHORED).").pack(anchor="w")
            if rows:
                ttk.Separator(panel).pack(fill="x", pady=6)
                ttk.Label(panel, text="Object states (decoded images; which one the game shows depends on scripts)",
                          foreground=MUTED).pack(anchor="w")
            for item in rows:
                line = ttk.Frame(panel)
                line.pack(anchor="w", fill="x")
                ttk.Label(line, text=(item["name"] or f"Scenery piece {item['object']}")
                          + f" · object {item['object']}").pack(side="left")
                shown = {row["object"]: int(row["image"][2:], 16)
                         for row in (self.room_variants.get(KIT_ROLE) or {}).get("components", ())}
                state = tk.StringVar(value=str(choices.get(item["object"], shown.get(item["object"], 1))))
                picker = ttk.Combobox(line, textvariable=state, width=4, state="readonly",
                                      values=[str(n) for n in range(1, item["image_states"] + 1)])
                picker.pack(side="left", padx=6)

                def pick(event=None, item=item, state=state):
                    choices[item["object"]] = int(state.get())
                    self.components.discard(f"Hide room/room-object-{item['object']}")
                    self.room_variants[KIT_ROLE] = self.room_kit(asset)[0]
                    self.choose_media()

                picker.bind("<<ComboboxSelected>>", pick)

    def apply_room_filter(self):
        if self.unfiltered_scene is None:
            return
        asset = self.asset_id
        components = self.components
        role = self.options[self.role.current()][1] if self.options else None
        if role != KIT_ROLE:
            # The kit's default hides (typical view, solid covers) are for the kit only: another
            # configuration of the room, such as a forest-maze location, uses the same object names.
            components = components - {"Hide room/" + name for name in self.kit_hidden}
        self.scene = filter_room(self.unfiltered_scene, components, lambda costume:
                                 self.library.semantics(AssetId(asset.game, asset.edition, f"costume:{costume}"))["classification"])
        self.rendered_ms = None
        self.seek(self.position)

    def palette_archive(self, asset, library, *, prompt=True):
        label = self.game.get()
        digest = library.catalogue_digest(asset.game, asset.edition)
        paths = self.preferences.data.get("palette_archives", {})
        if digest in paths and Path(paths[digest]).exists():
            return paths[digest]
        receipt = self.import_info.get(label)
        if receipt and Path(receipt["source"]).exists():
            return receipt["source"]
        rows = library.archive_sources(asset.game, asset.edition)
        files = [Path(row["label"]) for row in rows]
        if files and all(path.is_absolute() and path.is_file() and path.parent == files[0].parent for path in files):
            return str(files[0].parent)
        if prompt:
            return filedialog.askdirectory(parent=self.root, title="Locate the matching original DOS game folder")
        return None

    def change_play_mode(self, event=None):
        self.stop()
        if self.timing and self.play_mode.get() == MODES[2]:
            self.seek(self.timing.intro)
            if not self.timing.period:
                self.timing_note.set(self.timing.label + " · no repeating section")
        elif self.timing:
            self.timing_note.set(self.timing.label)

    def step_preview(self, direction):
        self.stop()
        tick = self.timing.tick if self.timing else STEP
        self.seek((int(self.position // tick) + direction) * tick)

    def retry_room_preview(self):
        if self.retry_role is not None:
            self.role.current(self.retry_role)
            self.choose_media()

    def choose_role(self, role):
        """Show and play one entry of the media list, by its role (the animation boxes)."""
        self.role.current([value for _, value, _ in self.options].index(role))
        self.autoplay = self.asset_id
        self.choose_media()

    def choose_media(self, event=None):
        self.retry_role = None
        self.retry_preview.pack_forget()
        if self.preview_future:
            self.preview_future.cancel()
        self.generation += 1
        generation = self.generation
        self.stop()
        self.scene = self.image = self.audio = self.audio_midi = None
        self.roll = self.roll_marks = self.roll_loop = None
        self.draw()
        self.timing = self.unfiltered_scene = None
        self.archive_preview = None
        self.position = 0.0
        self.rendered_ms = None
        self.draw()
        self.canvas.xview_moveto(0)
        self.canvas.yview_moveto(0)
        self.set_transport()
        self.layer_button.configure(state="disabled")
        if self.side_kind == "layers":
            self.close_side_panel()
        self.timing_note.set("")
        index = self.role.current()
        self.export.configure(state="disabled")
        self.compose.configure(state="disabled")
        if index < 0:
            note = no_media_note(self.records[self.asset_id]) if self.asset_id else ""
            if self.asset_id and self.records[self.asset_id]["kind"] == "sound":
                lines = native_audio_ui.sound_notes(self, self.asset_id)
                note = " ".join(lines) if lines else note
            self.preview_note.set(note)
            return
        self.preview_note.set("Loading and checking media…")
        asset_id, (_, role, _) = self.asset_id, self.options[index]
        self.pickers.show(role)
        if self.status.get().startswith("Making the AdLib"):
            self.status.set("")
        if doom_adlib.handles(role):
            self.preview_note.set("Making the AdLib version. The first time takes up to a minute…")
        elif soundfonts.handles(role):
            self.preview_note.set("Making the soundfont version. The first time can take a minute…")
        library = self.library
        link = self.linked_rooms.get(role)
        catalogue = self.paths[self.game.get()]
        configuration = self.room_variants.get(role)
        archive = None
        override = self.costume_palettes.get(asset_id)
        initializer = self.costume_initializers.get((asset_id, role))
        record = self.records[asset_id]

        def adlib_progress(fraction):
            if generation != self.generation:
                raise doom_adlib.Stopped("Another preview was chosen")
            self.import_progress.put(Step("Making the AdLib version…", fraction))

        def prepare():
            if not current():
                raise ValueError("Another preview was chosen")      # nobody sees this: it only leaves the queue sooner
            if archive:
                if configuration:
                    scene, package, note = room_configuration_scene(
                        library, asset_id, catalogue, archive, self.preferences.path.parent / "room-variants",
                        configuration)
                    return "archive_configuration", (scene, package, archive, note)
                try:
                    result = palette_scene(library, asset_id, catalogue, archive,
                                           self.preferences.path.parent / "palette-previews")
                except NoVisiblePaletteChange as exc:
                    return "static_only", str(exc)
                return "archive_palette", (*result, archive)
            if link:
                if digest_file(Path(link["path"])) != link["sha256"]:
                    raise ValueError("Linked scene package changed. Link it again to verify the replacement.")
                return "scene", library.open_scene_package(asset_id.game, asset_id.edition, link["path"])[1]
            if DIRECTION.fullmatch(role) and (override or initializer is not None or role.endswith("_initialized")):
                from .workbench_playback import costume_playback

                source = SourceLibrary(catalogue, library, (asset_id.game, asset_id.edition))
                palette_context = None
                if override:
                    room, original = override
                    game = matching_archive(original, asset_id, library)
                    if room not in game.rooms:
                        raise ValueError(f"Physical room {room} is unavailable in the original archive")
                    palette_context = room, game.background(room)["initial_palette"]
                return "costume", costume_playback(source.preview_selection(asset_id, role,
                                                                           palette_context=palette_context,
                                                                           initialize_with=initializer))
            if doom_adlib.handles(role):
                return "audio", doom_adlib.prepare(record, self.music, asset_id, role, self.preferences.path.parent / "adlib-renders",
                                                   adlib_progress)
            if soundfonts.handles(role):
                return "audio", soundfonts.prepare(self.preferences, self.music, asset_id, role,
                                                   self.preferences.path.parent / "soundfont-renders")
            if self.music.handles(role):
                return self.music.prepare(asset_id, role, self.preferences.path.parent / "music-cache")
            return open_preview(library, asset_id, role)
        def current():
            return generation == self.generation

        def fallback(reason, *, retry=False):
            if not current():
                return
            if retry:
                self.retry_role = index
                self.retry_preview.pack(side="left", padx=(4, 0))
            room_image = next((i for i, (_, option, _) in enumerate(self.options)
                               if option == "room_layer"), None)
            if role == "room_layer" or room_image is None:
                self.preview_note.set(reason)
                return
            self.room_mode.set("Static")
            self.role.current(room_image)
            self.preview_note.set(f"{reason} · Checking static fallback…")

            def show_static(result):
                self.show_media(result)
                self.timing_note.set(f"Static fallback · {reason}")

            def fallback_failed(_):
                if current():
                    self.preview_note.set(f"{reason} · Static fallback unavailable")

            self.preview_future = self.submit(
                f"Load static fallback for {asset_id.key}",
                lambda: open_preview(library, asset_id, "room_layer"), show_static, current, fallback_failed, preview=True)

        def completed(result):
            if result[0] == "static_only":
                fallback(result[1])
            else:
                self.show_media(result)

        def preview_failed(exc):
            action = "Animated preview" if room_animation else "Preview"
            fallback(f"{action} failed: {exc}", retry=True)

        room_animation = self.records[asset_id]["kind"] == "room" and role != "room_layer"
        if role == "archive_palette_preview" or configuration:
            archive = self.palette_archive(asset_id, library)
            if not archive:
                fallback("Original game folder not selected", retry=True)
                return
        self.preview_future = self.submit(
            f"Load preview for {asset_id.game}/{asset_id.edition}/{asset_id.key} ({role})",
            prepare, completed, current, preview_failed, preview=True)

    def show_media(self, result):
        kind, payload = result
        record = self.records[self.asset_id]
        if kind == "costume":
            self.scene, self.timing = payload
            name = self.scene.entities[0][0]
            origin = next(iter(self.scene.track_provenance.get(name, ())), {})
            palette = origin.get("palette", {})
            room = palette.get("room", origin.get("palette_room"))
            stored = origin.get("palette_source") == "storage room"
            context = ("Selected archive CLUT" if self.asset_id in self.costume_palettes else
                       "CLUT of the costume's storage room" if stored else "Packaged provisional CLUT")
            if room is not None:
                context += f", room {room}"
            index = self.role.current()
            role = self.options[index][1] if index >= 0 else ""
            if (self.asset_id, role) in self.costume_initializers:
                context += " | Authored initialization"
            self.timing = replace(self.timing, label=f"{self.timing.label} | {context}")
            self.play_mode.set(MODES[0])
            self.timing_note.set(self.timing.label)
            self.seek(0)
        elif kind in {"scene", "archive_palette", "archive_configuration"}:
            note = None
            if kind == "archive_configuration":
                payload, path, archive, note = payload
            elif kind != "scene":
                payload, path, archive = payload
            if kind != "scene":
                self.archive_preview = path
                digest = self.library.catalogue_digest(self.asset_id.game,self.asset_id.edition)
                paths = dict(self.preferences.data.get("palette_archives",{}), **{digest:archive})
                self.preferences.save(dict(self.preferences.data,palette_archives=paths))
            self.scene = payload
            if record["kind"] == "room":
                self.unfiltered_scene = payload
                self.layer_button.configure(state="normal")
                show_layers = self.room_mode.get() == "Layers"
                configuration = payload.source.get("room_configuration")
                mode = "Assembled" if configuration else "Animated"
                self.room_mode.set("Layers" if show_layers else mode)
                if configuration:
                    sequenced = sum(1 for row in configuration["components"] if row.get("timeline"))
                    actors = len(configuration.get("actors", ())) if not (note or "").startswith("Actors left") else 0
                    living = ([f"{sequenced} script sequence(s), SCRIPT-STATIC ALIGNED"] if sequenced else []) + (
                        [f"{actors} script-placed actor(s)"] if actors else [])
                    palette = " · palette cadence authored" if payload.background_animated else ""
                    self.timing_note.set(configuration["label"] + palette
                                         + (" · " + " · ".join(living) if living else
                                            "" if payload.background_animated else " · static scenery")
                                         + (f" · {note}" if note else ""))
                    if not payload.background_animated and not living:
                        from .workbench_playback import Playback
                        self.timing = Playback("Static assembled configuration", payload.duration_ms, STEP, pose=True)
                else:
                    self.timing_note.set("Palette-only animation · archive cycle records · authored timing"
                                         if kind == "archive_palette" else
                                         "Reconstructed room · supported tracks only · cast is optional")
                self.apply_room_filter()
                if show_layers:
                    self.room_layers()
            else:
                self.seek(0)
                note = record["metadata"].get("bundle_origin_note")
                if note:
                    self.timing_note.set(note)
        elif kind == "image":
            view = self.room_camera_view(self.asset_id, payload) if record["kind"] == "room" else None
            self.image = payload.crop((view["x"], 0, view["x"] + view["width"], view["height"])) if view else payload
            self.image_offset = (view["x"], 0) if view else (0, 0)
            self.draw()
            self.preview_note.set(f"{payload.width} × {payload.height} px · decoded library image" + (
                f" · showing the game's {view['label']}; the stored image is wider (export keeps it whole)"
                if view else ""))
            if record["kind"] == "room":
                self.room_mode.set("Static")
                partial = record["metadata"].get("palette_cycles")
                note = ("Static preview" if self.animated_room_index() is not None else
                        "Static preview · choose Animated to compile the indexed palette cycles." if partial else
                        "Static-only room · no reconstructed scene linked.")
                self.timing_note.set(note)
        elif kind == "midi":
            path, seconds, row = payload
            self.audio, self.audio_midi = path, seconds
            sequences = row.get("sequences", 1)
            self.preview_note.set(
                f"{native_audio_ui.GM_LABEL} · notes only, {seconds:.1f} s"
                + (f" · first of {sequences} sequences" if sequences > 1 else ""))
            self.timing_note.set(" ".join(native_audio_ui.sound_notes(self, self.asset_id)))
        else:
            self.audio, rendition = payload
            role = self.options[self.role.current()][1]
            provenance = "Verified native rendition" if rendition else "Packaged WAV"
            if doom_adlib.handles(role):
                provenance = doom_adlib.NOTE
                self.status.set("The AdLib version is ready.")
            elif soundfonts.handles(role):
                provenance = soundfonts.note(self.preferences, role)
            elif self.music.handles(role):
                provenance = "Special Edition recording decoded from your local banks (parked, opt-in)"
            else:
                provenance = native_audio_ui.wav_note(self.library, self.asset_id, role) or provenance
            self.preview_note.set(provenance + " · Windows audio playback")
            if record["kind"] == "sound":
                self.timing_note.set(" ".join(native_audio_ui.sound_notes(self, self.asset_id)))
        if record["kind"] == "sound":
            self.load_roll(self.options[self.role.current()][1])
            self.draw()
        self.set_transport()
        _, role, suffix = self.options[self.role.current()]
        # A mirrored view has no file of its own to export; Create exports it as shown.
        if (role not in self.linked_rooms and not is_mirrored(role) and not role.endswith("_initialized") and not self.archive_preview
                and (not self.music.handles(role) or role.startswith("music_midi_"))) or (self.scene is not None and (
                    role in self.linked_rooms or self.archive_preview)):
            self.export.configure(state="normal")
        record = self.records[self.asset_id]
        if ((record["kind"] == "room" and (role == "room_layer" or suffix == ".zip"))
                or (record["kind"] == "costume" and DIRECTION.fullmatch(role))
                or (record["kind"] == "object" and (
                    role.startswith("im") and "_zp" not in role
                    or suffix == ".zip" and role.startswith(BUNDLE_ROLE_PREFIX)))
                or self.has_font_package(record)):
            self.compose.configure(state="normal")

    def change_workspace(self, event=None):
        selected = self.tabs.select()
        if selected != str(self.create_tab):
            self.editor.stop()
        else:
            self.stop()

    def new_document(self):
        if hasattr(self, "editor") and self.editor.winfo_exists():
            self.editor.stop()
        editor = SceneEditor(self.document_tabs, self)
        tooltips(editor)
        self.documents[str(editor)] = editor
        self.document_tabs.add(editor, text="New scene")
        self.document_tabs.select(editor)
        self.editor = editor
        return editor

    def switch_document(self, event=None):
        current = self.documents.get(self.document_tabs.select())
        if current is not None and current is not self.editor:
            if self.editor.winfo_exists():
                self.editor.stop()
            self.editor = current

    def new_blank_scene(self):
        """A black stage keyed to the selected library, for audio-only (and text-only) projects."""
        label = self.game.get()
        if label not in self.editions:
            self.status.set("Select a library in Explore first: a blank scene still draws its layers and fonts "
                            "from a library.")
            return
        choices = [f"{w} × {h}" for w, h in audio_mix.BLANK_SIZES]
        answer = simpledialog.askstring("New audio-only scene", "Stage size (" + ", ".join(choices) + "):",
                                        initialvalue=choices[0], parent=self.root)
        if not answer:
            return
        try:
            width, height = (int(part) for part in answer.replace("×", "x").lower().split("x"))
            key = audio_mix.blank_key(width, height)
        except ValueError as exc:
            self.status.set(f"No blank scene: {exc}")
            return
        game, edition = self.editions[label]
        asset = AssetId(game, edition, key)
        editor = self.editor if not self.editor.model else self.new_document()
        editor.start_room(asset, audio_mix.blank_scene(key), None, self.libraries[label], self.paths[label],
                          {"blank": [width, height]})
        self.tabs.select(self.create_tab)
        self.status.set("Blank scene ready. Add audio in the Audio tracks section on the right (Add WAV… or Add "
                        "selected sound); layers and text can be added as usual.")

    def new_from_room(self):
        self.tabs.select(0)
        self.search_box.focus_set()
        self.status.set("Select a room and click Use in Create to open a new scene document.")

    def update_document_title(self, editor):
        if editor.model and str(editor) in self.documents:
            name = editor.project_path.stem if editor.project_path else f"{editor.model.asset.game} {editor.model.asset.key}"
            self.document_tabs.tab(editor, text=name + (" *" if editor.dirty() else ""))

    def autosave_path(self, editor):
        return self.preferences.path.parent / "recovery" / f"{editor.document_id}.json"

    def autosave(self):
        try:
            for editor in self.documents.values():
                if editor.dirty() and editor.background_ref:
                    write_project(self.autosave_path(editor), project_document(editor))
        except (ValueError, OSError) as exc:
            self.report_error("Autosave scene projects", exc)
        finally:
            self.autosave_after = self.root.after(15000, self.autosave)

    def save_project(self, editor=None, save_as=False):
        editor = editor or self.editor
        if not editor.model or not editor.background_ref:
            return False
        path = editor.project_path
        if path is None or save_as:
            target = filedialog.asksaveasfilename(parent=self.root, title="Save editable scene",
                       defaultextension=".scummscene", filetypes=[("ScummBucket project", "*.scummscene")])
            if not target:
                return False
            path = Path(target).resolve()
        write_project(path, project_document(editor))
        editor.project_path, editor.saved_state = path, editor.document_state()
        self.autosave_path(editor).unlink(missing_ok=True)
        self.remember_project(path)
        self.update_document_title(editor)
        self.status.set(f"Saved editable scene to {path}")
        return True

    def remember_project(self, path):
        path = str(Path(path).resolve())
        recent = self.preferences.data.get("recent_projects", [])
        self.preferences.save(dict(self.preferences.data,
                                   recent_projects=[path, *(p for p in recent if p != path)][:10]))

    def project_menu(self):
        menu = tk.Menu(self.root, tearoff=False)
        for path in self.preferences.data.get("recent_projects", []):
            menu.add_command(label=Path(path).name, command=lambda path=path: self.open_project(path))
        recovery = self.preferences.path.parent / "recovery"
        if recovery.is_dir():
            recoveries = sorted(recovery.glob("*.json"), key=lambda path: path.stat().st_mtime, reverse=True)
            if recoveries:
                menu.add_separator()
            for path in recoveries[:10]:
                data = read_project(path)
                room = data["room"]
                menu.add_command(label=f"Recover {room['game']} {room['key']} · {path.stem[:8]}",
                                 command=lambda path=path: self.open_project(path, recovering=True))
        if menu.index("end") is None:
            menu.add_command(label="No recent projects or recovery files", state="disabled")
        try:
            menu.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())
        finally:
            menu.grab_release()

    def open_project(self, path=None, recovering=False):
        if self.restore_future is not None:
            self.status.set("Wait for saved libraries to finish checking before opening a project.")
            return
        path = path or filedialog.askopenfilename(parent=self.root, title="Open an editable scene",
                                                   filetypes=[("ScummBucket project", "*.scummscene")])
        if not path:
            return
        registered = self.registered_sources()

        def prepare():
            document = read_project(path)
            available = library_list.with_set_aside(self, registered, library_list.project_references(document))
            asset = AssetId(**document["room"])
            identity = asset.game, asset.edition
            primary = resolve_project_source(document["library"], identity, available)
            catalogue, library = primary.path, primary.library
            bindings = {primary.digest: primary}
            if document["schema"] == MULTI_SCHEMA:
                for key, ref in document["sources"].items():
                    if ref.get("kind") == FONT_PACKAGE_KIND:
                        bindings[key] = resolve_font_package(ref, path)
                        if bindings[key].digest != key:
                            raise ValueError("Project font package key differs from its fingerprint")
                        continue
                    binding = resolve_project_source(ref, (ref["game"], ref["edition"]), available)
                    if binding.digest != key:
                        raise ValueError("Project source key differs from catalogue fingerprint")
                    bindings[key] = binding
            bg = document["background"]
            if "blank" in bg:
                if not audio_mix.is_blank(asset) or audio_mix.blank_key(*bg["blank"]) != asset.key:
                    raise ValueError("Project blank stage does not match its room key")
                base = audio_mix.blank_scene(asset.key)
                return document, asset, base, None, catalogue, library, bindings
            if "package" in bg:
                media = resolve_project_package(path, bg)
                matched, base = library.open_scene_package(*identity, media)
                if digest_file(media) != bg["sha256"]:
                    raise ValueError("Project background ZIP changed while opening")
                document["background"] = dict(bg, package=str(media))
                if matched != asset:
                    raise ValueError("Compiled package belongs to a different room")
                bindings.update(verified_scene_sources(base, library_list.with_set_aside(
                    self, available, library_list.scene_references(base))))
            else:
                media = library.media_path(asset, bg["role"])
                if digest_file(media) != bg["sha256"]:
                    raise ValueError("Project background media differs from its saved fingerprint")
                base, _ = load_room(library, asset, bg["role"], None)
            if "components" in bg:
                filtered = filter_room(base, set(bg["components"]), lambda cost:
                    library.semantics(AssetId(asset.game,asset.edition,f"costume:{cost}"))["classification"])
                base = replace(filtered, entities=base.entities)
            return document, asset, base, load_room_mask(library, asset, base, "zp01"), catalogue, library, bindings

        def complete(result):
            document, asset, base, mask, catalogue, library, bindings = result
            existing = next((doc for doc in self.documents.values()
                             if doc.document_id == document["id"]), None)
            if existing:
                self.document_tabs.select(existing)
                self.editor = existing
                self.tabs.select(self.create_tab)
                return
            editor = self.editor if not self.editor.model else self.new_document()
            try:
                editor.start_room(asset, base, mask, library, catalogue, document["background"])
                editor.sources.update(bindings)
                model, loop = restore_recipe(document, editor.model)
                editor.serial = max((int(key[6:]) for key in model.layers), default=0)
                editor.document_id = document["id"]
                editor.view = restore_view(document["view"])
                editor.update_model(model, document["selected"], loop=loop, repeat=document["repeat"], record=False)
                editor.seek(document["playhead"])
            except Exception:
                self.discard_document(editor)
                raise
            if not recovering:
                editor.project_path = Path(path).resolve()
                editor.saved_state = editor.document_state()
                self.remember_project(path)
            self.update_document_title(editor)
            self.tabs.select(self.create_tab)
            self.status.set("Recovered unsaved scene" if recovering else f"Opened project {path}")

        self.submit(f"Open project {path}", prepare, complete)

    def confirm_close_document(self, editor):
        if not editor.dirty():
            return True
        result = messagebox.askyesnocancel("Unsaved scene",
                    "Save your changes before closing this scene?", parent=self.root)
        if result is None:
            return False
        return self.save_project(editor) if result else True

    def discard_document(self, editor):
        if editor.inspector and editor.inspector.winfo_exists():
            editor.inspector.close()
        self.documents.pop(str(editor))
        self.document_tabs.forget(editor)
        if editor.thumbnail_timer is not None:
            editor.after_cancel(editor.thumbnail_timer)
        editor.destroy()
        if not self.documents:
            self.new_document()
        else:
            self.switch_document()

    def close_scene(self):
        editor = self.editor
        if self.confirm_close_document(editor):
            self.autosave_path(editor).unlink(missing_ok=True)
            self.discard_document(editor)

    def bind_shortcuts(self):
        keys = {
            "<Control-z>": lambda: self.editor.restore_history("undo"),
            "<Control-y>": lambda: self.editor.restore_history("redo"),
            "<Control-Shift-Z>": lambda: self.editor.restore_history("redo"),
            "<Control-s>": self.save_project,
            "<Control-Shift-S>": lambda: self.save_project(save_as=True),
            "<Control-d>": lambda: self.editor.deselect(),
            "<Control-Shift-D>": lambda: self.editor.duplicate_layer(),
            "<plus>": lambda: self.editor.adjust_layer("scale", 5),
            "<minus>": lambda: self.editor.adjust_layer("scale", -5),
            "<KP_Add>": lambda: self.editor.adjust_layer("scale", 5),
            "<KP_Subtract>": lambda: self.editor.adjust_layer("scale", -5),
            "<x>": lambda: self.editor.flip_layer(),
            "<comma>": lambda: self.editor.cycle_animation(-1),
            "<period>": lambda: self.editor.cycle_animation(1),
            "<h>": lambda: self.editor.toggle_layer_property("visible"),
            "<l>": lambda: self.editor.toggle_layer_property("locked"),
            "<Control-bracketright>": lambda: self.editor.move_layer(1),
            "<Control-bracketleft>": lambda: self.editor.move_layer(-1),
            "<Alt-Up>": lambda: self.editor.adjust_layer("depth", 1),
            "<Alt-Down>": lambda: self.editor.adjust_layer("depth", -1),
            "<Alt-Left>": lambda: self.editor.adjust_layer("phase_ms", -100),
            "<Alt-Right>": lambda: self.editor.adjust_layer("phase_ms", 100),
            "<r>": lambda: self.editor.change_facing(),
            "<F2>": lambda: self.editor.rename_layer(),
            "<m>": lambda: self.editor.toggle_layer_property("occlude"),
            "<Delete>": lambda: self.editor.remove_layer(),
            "<f>": lambda: self.editor.fit_view(),
            "<Home>": lambda: self.editor.seek(0),
            "<Escape>": lambda: self.editor.escape(),
        }
        for name, vector in (("Left",(-1,0)),("Right",(1,0)),("Up",(0,-1)),("Down",(0,1))):
            for prefix, distance in (("",1),("Shift-",10)):
                def move(vector=vector, distance=distance):
                    key = self.editor.selected()
                    if key:
                        self.editor.move_at_playhead(key, vector[0]*distance, vector[1]*distance)
                keys[f"<{prefix}{name}>"] = move
        def invoke(event, action):
            if self.tabs.select() != str(self.create_tab):
                return None
            if event.widget.winfo_class() in {"TEntry","Entry","Text","TCombobox","TScale","Spinbox","TSpinbox"}:
                return None
            action()
            return "break"
        for key, action in keys.items():
            self.root.bind(key, lambda event, action=action: invoke(event, action), add="+")

    def show_shortcuts(self):
        messagebox.showinfo("Scene editor shortcuts",
            "Ctrl+Z Undo · Ctrl+Y or Ctrl+Shift+Z Redo\nCtrl+S Save · Ctrl+Shift+S Save As\n"
            "Ctrl+D Deselect · Ctrl+Shift+D Duplicate · Delete Remove\nArrow keys Move 1 pixel · Shift+arrows Move 10 pixels\n"
            "X Flip left/right · , and . Previous/next animation · Ctrl+wheel Resize\n"
            "+/− Scale 5% · H Visibility · L Lock · Ctrl+[/] Draw order\n"
            "Alt+Up/Down Depth 1 · Alt+Left/Right Phase 100 ms · R Facing · F2 Rename · M Depth mask\n"
            "Wheel Zoom · Middle drag or Space+drag Pan\nF Fit · Home Start timeline · Esc Cancel gesture or deselect",
            parent=self.root)

    def send_to_editor(self):
        asset = self.asset_id
        _, role, _ = self.options[self.role.current()]
        record = self.records[asset]
        path = self.paths[self.game.get()]
        if record["kind"] == "font":
            # Projects find a font package by its path, and a library's folder goes away when the game is imported again.
            package = self.library.media_path(asset, PACKAGE_ROLE)
            kept = self.preferences.path.parent / "font-packages" / package.name
            if not kept.is_file():
                kept.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(package, kept)
            self.editor.add_text_layer(kept)
            self.tabs.select(self.create_tab)
            return
        if record["kind"] != "room":
            source = SourceLibrary(path, self.library, (asset.game, asset.edition))
            self.editor.add_layer(asset, role, source=source)
            self.tabs.select(self.create_tab)
            return
        mask = next((ref["role"] for ref in record.get("media", []) if ref["role"] == "zp01"), None)

        library = self.library
        preview_scene = self.scene
        if preview_scene and self.unfiltered_scene:
            preview_scene = replace(preview_scene, entities=self.unfiltered_scene.entities)
        components = set(self.components) if self.unfiltered_scene else None
        link = self.linked_rooms.get(role)
        if self.archive_preview:
            link = reference(self.archive_preview)
            link["path"] = link.pop("package")
        available = self.registered_sources()

        def prepare_room():
            media = Path(link["path"]) if link else library.media_path(asset, role)
            bg = reference(media, None if link else role, components)
            if link and bg["sha256"] != link["sha256"]:
                raise ValueError("Linked room package changed after preview validation")
            if preview_scene is not None and role != "room_layer":
                return (preview_scene, load_room_mask(library, asset, preview_scene, mask), library, path, bg,
                        verified_scene_sources(preview_scene, library_list.with_set_aside(
                            self, available, library_list.scene_references(preview_scene))))
            return (*load_room(library, asset, role, mask), library, path, bg)

        kit = self.room_variants.get(role) if role == KIT_ROLE else None
        hidden_objects = {name[len("Hide room/"):] for name in self.components if name.startswith("Hide room/")}

        def finished(result):
            editor = self.editor if not self.editor.model else self.new_document()
            editor.start_room(asset, *result)
            if kit:
                added, skipped = editor.add_room_objects(asset, kit, hidden_objects)
                self.status.set(f"Opened {asset.key} with {added} object layers"
                                + (f" ({skipped} without a packaged image skipped)" if skipped else "")
                                + ". Add waypoints to change object states over time.")
            self.tabs.select(self.create_tab)

        self.submit(f"Open room {asset.key} in Create", prepare_room, finished)

    def set_transport(self):
        self.play.configure(state="normal" if (self.scene and not (self.timing and self.timing.pose)) or self.audio
                            else "disabled")
        self.play_mode.configure(state="readonly" if self.timing and not self.timing.pose else "disabled")
        for widget in [*self.steps, self.timebar, self.speed]:
            widget.configure(state=("readonly" if widget is self.speed else "normal")
                             if self.scene else "disabled")
        self.timebar.configure(to=max(1, (self.timing.duration if self.timing else self.scene.duration_ms) - 1) if self.scene else 1)
        self.root.after_idle(self.start_autoplay)

    def seek(self, position):
        if not self.scene:
            return
        duration = self.timing.duration if self.timing else self.scene.duration_ms
        self.position = max(0, min(float(position), duration - 1))
        ms = int(self.position)
        # Setting the Scale widget directly invokes seek again through its command.
        self.time_value.set(ms)
        if ms != self.rendered_ms:
            self.image = self.scene.frame_at(ms)
            self.rendered_ms = ms
            self.draw()
            self.preview_note.set(
                f"{self.image.width} × {self.image.height} px · compiled playback · "
                f"{ms / 1000:.2f} / {duration / 1000:.2f} s")

    def toggle_play(self):
        if self.playing:
            self.stop()
            return
        if self.audio and self.audio_midi is not None:
            try:
                self.midi.play(self.audio)
            except ValueError as exc:
                self.preview_note.set(str(exc))
                return
            self.audio_end = time.monotonic() + self.audio_midi
            self.roll_loop = ("whole", self.audio_midi) if self.loop_audio.get() else None
        elif self.audio:
            with wave.open(str(self.audio), "rb") as audio:
                duration = audio.getnframes() / audio.getframerate()
            role = self.options[self.role.current()][1]
            loop = native_audio_ui.loop_file(self, self.asset_id, role, self.audio)
            if loop is not None:
                winsound.PlaySound(str(loop), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
                                   | winsound.SND_LOOP)
                self.audio_end = float("inf")
                self.roll_loop = ("points", native_audio_ui.loop_points(self, self.asset_id, role))
            elif self.loop_audio.get():
                winsound.PlaySound(str(self.audio), winsound.SND_FILENAME | winsound.SND_ASYNC
                                   | winsound.SND_NODEFAULT | winsound.SND_LOOP)
                self.audio_end = float("inf")
                self.roll_loop = ("whole", duration)
            else:
                winsound.PlaySound(str(self.audio), winsound.SND_FILENAME | winsound.SND_ASYNC
                                   | winsound.SND_NODEFAULT)
                self.audio_end = time.monotonic() + duration
                self.roll_loop = None
        elif not self.scene:
            return
        if self.timing and self.position >= self.timing.duration - 1:
            self.seek(0)
        self.playing = True
        self.last_tick = self.audio_started = time.monotonic()
        self.play.configure(text="Stop" if self.audio else "Pause")
        if self.timing:
            self.timing_note.set(self.timing.label + " · playing")

    def stop(self):
        if self.audio and self.playing:
            if self.audio_midi is not None:
                self.midi.stop()
            else:
                winsound.PlaySound(None, 0)
        self.playing = False
        if self.roll is not None:
            roll_view.move_playhead(self.canvas, self.roll_geometry, 0)
        self.play.configure(text="Play")
        if self.timing:
            self.timing_note.set(self.timing.label)

    def tick(self):
        self.editor.tick()
        try:
            if self.playing:
                now = time.monotonic()
                if self.scene:
                    elapsed = (now - self.last_tick) * 1000 * float(self.speed.get())
                    self.last_tick = now
                    if self.timing:
                        position, playing = self.timing.advance(self.position + elapsed, self.play_mode.get())
                        self.seek(position)
                        if not playing:
                            self.stop()
                            self.timing_note.set(self.timing.label + " · holding terminal pose")
                    else:
                        self.seek((self.position + elapsed) % self.scene.duration_ms)
                elif now >= self.audio_end:
                    if self.audio_midi is not None and self.loop_audio.get():
                        self.midi.play(self.audio)
                        self.audio_end = now + self.audio_midi
                    else:
                        self.stop()
                else:
                    self.update_playhead(now)
        except Exception as exc:
            self.report_error(f"Play {self.asset_id.key if self.asset_id else 'preview'}", exc)
            self.stop()
        finally:
            self.tick_after = self.root.after(33, self.tick)

    def draw(self, event=None):
        if self.image is None:
            self.canvas.itemconfigure(self.canvas_image, image="")
            self.photo = None
            self.canvas.configure(scrollregion=(0, 0, 0, 0))
            self.canvas.delete("roll")
            self.roll_geometry = None
            if self.roll is not None:
                self.roll_geometry = roll_view.draw(self.canvas, self.roll, self.canvas.winfo_width(),
                                                    self.canvas.winfo_height(), self.roll_marks)
            return
        self.canvas.delete("roll")
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        iw, ih = self.image.size
        choice = self.zoom.get()
        ratio = (min(width / iw, height / ih) if choice == "Fit" else int(choice[:-1]))
        size = max(1, int(iw * ratio)), max(1, int(ih * ratio))
        scaled = self.image.resize(size, Image.Resampling.NEAREST)
        if self.photo is not None and (self.photo.width(), self.photo.height()) == size:
            self.photo.paste(scaled)
        else:
            self.photo = ImageTk.PhotoImage(scaled, master=self.root)
            self.canvas.itemconfigure(self.canvas_image, image=self.photo)
        sw, sh = max(width, size[0]), max(height, size[1])
        self.canvas.configure(scrollregion=(0, 0, sw, sh))
        self.canvas.coords(self.canvas_image, sw // 2, sh // 2)
        self.draw_click_areas((sw - size[0]) // 2, (sh - size[1]) // 2, ratio)

    def draw_click_areas(self, left, top, ratio):
        """Outline decoded interactive boxes over a room preview (room coordinates, camera-aware)."""
        self.canvas.delete("click-area")
        asset = self.asset_id
        if (not self.show_click_areas.get() or asset is None or self.image is None
                or self.records[asset]["kind"] != "room"):
            return
        room_id = self.records[asset]["metadata"].get("id")
        camera = (self.scene.camera_at(int(self.position)) if self.scene is not None
                  else getattr(self, "image_offset", (0, 0)))
        for x, y, w, h, label in click_areas(self.current_room_objects(), room_id):
            x0, y0 = left + (x - camera[0]) * ratio, top + (y - camera[1]) * ratio
            self.canvas.create_rectangle(x0, y0, x0 + w * ratio, y0 + h * ratio, outline="#ffd75e",
                                         width=1, tags="click-area")
            self.canvas.create_text(x0 + 3, y0 + 2, text=label, anchor="nw", fill="#ffd75e",
                                    font=("Segoe UI", 8), tags="click-area")

    def registered_sources(self):
        return [(self.paths[key], library, self.editions[key]) for key, library in self.libraries.items()]

    def export_scene(self, mode):
        """Export the Create scene (PNG, GIF, sprite sheet, MP4 or ZIP) with the Export tab's options."""
        workbench_export.export_scene(self, mode)

    def export_media(self):
        asset_id = self.asset_id
        _, role, suffix = self.options[self.role.current()]
        if self.scene is not None and (role in self.linked_rooms or self.archive_preview):
            return self.export_assembled(asset_id, role)
        if role.startswith("music_midi_"):
            role = native_audio_ui.export_midi(self, asset_id, role)
            if role is None:
                return
            suffix = ".mid" if role.startswith("music_midi_") else ".wav"
        if self.records[asset_id]["kind"] == "sound" and suffix == ".wav":
            export_sound_dialog(self, asset_id, role)
            return
        output = filedialog.asksaveasfilename(parent=self.root, defaultextension=suffix,
                                             initialfile=asset_id.key.replace(":", "-") + "-" + role + suffix)
        if output:
            library = self.library
            if role.startswith("music_midi_"):
                action = lambda: native_audio_ui.export_midi_file(self, asset_id, role, output)
            else:
                action = lambda: library.export_media(asset_id, role, output)
            self.submit(f"Export media to {output}", action,
                        lambda _: self.status.set(f"Media saved to {output}"))

    def export_assembled(self, asset_id, role):
        """Save what the assembled preview shows: this frame as PNG, or the whole loop as a GIF.

        The current room layers and phase apply, because the filtered scene is what is exported."""
        scene, ms = self.scene, int(self.position or 0)
        output = filedialog.asksaveasfilename(
            parent=self.root, title="Export the assembled room",
            filetypes=[("Current frame (PNG)", "*.png"), ("Whole loop (animated GIF)", "*.gif")],
            defaultextension=".png", initialfile=asset_id.key.replace(":", "-") + "-assembled.png")
        if not output:
            return
        if output.lower().endswith(".gif"):
            self.submit(f"Export assembled room to {output}",
                        lambda: export_scene_gif(scene, Path(output), Fraction(10), loop=True),
                        lambda _: self.status.set(f"Assembled loop saved to {output}"))
        else:
            self.submit(f"Export assembled frame to {output}",
                        lambda: scene.frame_at(min(ms, scene.duration_ms - 1)).save(output),
                        lambda _: self.status.set(f"Frame at {ms / 1000:.2f} s saved to {output}"))

    def report_error(self, operation, error):
        summary, details = record_error(self.log_path, operation, error)
        self.errors.append(details)
        self.show_error_banner(summary)

    def show_error_banner(self, summary):
        self.error_summary.set(summary)
        self.error_banner.pack(before=self.tabs, fill="x", padx=14, pady=(0, 6))
        if not (self.audio and self.playing):       # Windows plays one sound at a time: the bell would cut the music off
            self.root.bell()

    def show_errors(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("ScummBucket error details")
        dialog.transient(self.root)
        dialog.geometry("840x460")
        ttk.Label(dialog, text=f"Diagnostic log  {self.log_path}", padding=8).pack(anchor="w")
        content = tk.Text(dialog, wrap="word", bg=PANEL, fg=INK, padx=10, pady=10)
        scroll = ttk.Scrollbar(dialog, command=content.yview)
        content.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        content.pack(fill="both", expand=True)
        content.insert("end", "\n".join(reversed(self.errors)))
        for crash_path in filter(None, (self.crash_log.previous, self.crash_log.path)):
            self.show_crash_log(content, crash_path)
        content.configure(state="disabled")

    def show_crash_log(self, content, crash_path):
        try:
            if crash_path.exists() and crash_path.stat().st_size:
                # The on-disk log retains the full history. Bound the amount shown in Tk.
                with crash_path.open("rb") as stream:
                    stream.seek(max(0, crash_path.stat().st_size - 65536))
                    crash = stream.read(65536).decode("utf-8", errors="replace")
                content.insert("end", f"\nCrash log  {crash_path}\n\n{crash}")
        except OSError as exc:
            self.report_error(f"Read crash diagnostics at {crash_path}", exc)
            content.insert("end", f"\n{self.error_summary.get()}\n")

    def report_callback_exception(self, kind, value, traceback):
        operation = "Workbench interface"
        if self.asset_id:
            operation += f" ({self.asset_id.game}/{self.asset_id.key})"
        self.report_error(operation, value.with_traceback(traceback))

    def close(self):
        for editor in tuple(self.documents.values()):
            if not self.confirm_close_document(editor):
                return
        for editor in self.documents.values():
            editor.stop()
            if editor.inspector and editor.inspector.winfo_exists():
                editor.inspector.close()
            self.autosave_path(editor).unlink(missing_ok=True)
        self.stop()
        self.save_settings()
        for callback in (self.poll_after, self.tick_after, self.refresh_after, self.autosave_after):
            if callback is not None:
                self.root.after_cancel(callback)
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.preview_executor.shutdown(wait=False, cancel_futures=True)
        workbench_bridge.stop(self)
        native_audio_ui.stop(self)  # renders in progress finish; the rest resumes next time
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--settings", type=Path, default=Path(
        os.environ.get("LOCALAPPDATA", Path.home())) / "ScummBucket" / "workbench.json")
    args = parser.parse_args()
    crash_log = CrashLog(args.settings)
    root = None
    try:
        crash_log.start()
        root = tk.Tk()
        root.withdraw()
        Workbench(root, Preferences(args.settings), crash_log=crash_log)
        root.deiconify()
        root.mainloop()
    except Exception as exc:
        path = args.settings.with_suffix(".errors.log")
        summary, details = record_error(path, "Run ScummBucket", exc)
        message = f"{summary}\n\nDiagnostic log  {path}"
        if "Could not write the diagnostic log" in details:
            message = details
        ctypes.windll.user32.MessageBoxW(None, message, "ScummBucket stopped", 0x00040010)
        return 1
    finally:
        crash_log.finish()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
