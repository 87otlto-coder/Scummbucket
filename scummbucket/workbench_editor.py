"""Interactive room, layer and waypoint editing for the Windows Workbench."""

from bisect import bisect_right
from dataclasses import replace
from pathlib import Path
import time
from uuid import uuid4
import tkinter as tk
from tkinter import filedialog, simpledialog, ttk

from PIL import Image, ImageTk

from .asset_library import AssetId
from .compiled_scene import Scene, Sequence, load_scene
from . import layer_assets, layer_groups
from .role_facing import facing_of, role_at
from .workbench_assets import DIRECTION, animation_labels, list_key, load_costume_motion
from .workbench_canvas import CanvasView
from .workbench_classify import thumbnail_frame
from .workbench_composition import (
    HIDDEN_ROLE,
    Composition, Layer, Waypoint, circulation_route, read_image, seeded_route,
)
from .workbench_loop_ui import LoopInspector
from .workbench_loops import LoopRegion
from .workbench_project import History
from .workbench_playback import hidden_room_tracks, room_component_rows
from .workbench_room_kit import repeated, state_tag
from .workbench_tooltips import HELP, attach
from .workbench_sources import SourceLibrary, layer_options
from .workbench_text_source import ROLE as TEXT_ROLE, FontPackageSource
from .text_layer import default_settings as default_text_settings, text_codes
from .workbench_text import text_dialog
from . import workbench_audio_tracks as audio_tracks
from . import panel_sections
from .audio_mix import is_blank


class SceneEditor(ttk.Frame):
    def __init__(self, parent, workbench):
        super().__init__(parent, padding=8)
        self.app = workbench
        self.model = self.scene = None
        self.catalogue_path = None
        self.source_library = None
        self.sources = {}
        self.asset_source = None
        self.document_id = str(uuid4())
        self.project_path = None
        self.history = History()
        self.saved_state = None
        self.background_ref = None
        self.library_digest = None
        self.loop_region = None
        self.inspector = None
        self.records = {}
        self.playing = False
        self.preview_span = None        # (playhead to return to, end) while a chosen animation shows itself
        self.phases = []
        self.position = 0
        self.serial = 0
        self.drag_layer = None
        self.drag_asset = None
        self.palette = {}
        self.view = CanvasView()
        self.pan_origin = None
        self.space_down = False
        self.thumbnail_images = {}
        self.placeholder = tk.PhotoImage(width=24, height=24, master=self)
        self.placeholder.put("#39373d", to=(3,3,21,21))
        self.thumbnail_pending = set()
        self.collapsed = set()
        self.role_choices = []
        self.asset_details = {}
        self.thumbnail_generation = 0
        self.thumbnail_timer = None
        self.drag_sprite = None
        self.photo = None
        self.build()

    def build(self):
        tools = ttk.Frame(self)
        tools.pack(fill="x", pady=(0, 6))
        self.title_line = ttk.Label(tools, text="Choose a room in Explore, then select Use in Create.")
        self.title_line.pack(side="left", padx=(0, 12))
        self.play_button = ttk.Button(tools, text="Play", command=self.toggle_play, state="disabled")
        self.play_button.pack(side="left")
        ttk.Button(tools, text="Restart", command=lambda: self.seek(0)).pack(side="left", padx=4)
        ttk.Label(tools, text="Duration (ms)").pack(side="left", padx=(12, 4))
        self.duration_value = tk.StringVar(value="8000")
        ttk.Entry(tools, width=8, textvariable=self.duration_value).pack(side="left")
        ttk.Button(tools, text="Apply duration", command=self.change_duration).pack(side="left", padx=4)
        self.loop_enabled = tk.BooleanVar(value=True)
        ttk.Checkbutton(tools, text="Repeat", variable=self.loop_enabled, command=self.change_repeat).pack(side="left", padx=4)
        ttk.Button(tools, text="Loop Inspector…", command=self.open_loop).pack(side="left", padx=4)
        self.room_components_button = ttk.Button(tools, text="Scene components…", command=self.open_components,
                                                 state="disabled")
        self.room_components_button.pack(side="left", padx=4)

        panes = ttk.Panedwindow(self, orient="horizontal")
        panes.pack(fill="both", expand=True)
        sidebar = ttk.Frame(panes, width=236)
        stage = ttk.Frame(panes, width=630)
        property_panel = ttk.Frame(panes, width=294)
        panes.add(sidebar, weight=1)
        panes.add(stage, weight=5)
        panes.add(property_panel, weight=1)
        property_canvas = tk.Canvas(property_panel, bg="#191a1e", highlightthickness=0, width=245)
        property_scroll = ttk.Scrollbar(property_panel, command=property_canvas.yview)
        property_scroll.pack(side="right", fill="y")
        property_canvas.configure(yscrollcommand=property_scroll.set)
        property_canvas.pack(side="left", fill="both", expand=True)
        props = ttk.Frame(property_canvas)
        property_window = property_canvas.create_window(0, 0, window=props, anchor="nw")
        props.bind("<Configure>", lambda _: property_canvas.configure(scrollregion=property_canvas.bbox("all")))
        property_canvas.bind("<Configure>", lambda event: property_canvas.itemconfigure(property_window, width=event.width))
        property_canvas.bind("<MouseWheel>", lambda event: property_canvas.yview_scroll(-event.delta // 120, "units"))
        self.property_canvas = property_canvas
        bodies = self.build_sections(props)

        ttk.Label(sidebar, text="Layers").pack(anchor="w")
        self.layers = ttk.Treeview(sidebar, show="tree", height=5, selectmode="extended")
        self.layers.pack(fill="both", expand=True)
        self.layers.bind("<<TreeviewSelect>>", lambda event: (self.populate_layer(event), self.draw_selection()))
        self.layers.bind("<Button-3>", self.layer_tree_menu)
        self.layers.bind("<<TreeviewOpen>>", lambda _: self.remember_collapsed())
        self.layers.bind("<<TreeviewClose>>", lambda _: self.remember_collapsed())
        layer_buttons = ttk.Frame(sidebar)
        layer_buttons.pack(fill="x", pady=4)
        text_buttons = ttk.Frame(sidebar)
        text_buttons.pack(fill="x")
        for text, action in (("Add text…", self.add_text_layer), ("Edit text…", self.edit_text_layer)):
            ttk.Button(text_buttons, text=text, command=action, style="Quiet.TButton").pack(side="left", padx=(0, 4))
        for text, action in (("Group", self.group_selected), ("Ungroup", self.ungroup_selected),
                             ("Remove", self.remove_layer), ("Up", lambda: self.move_layer(-1)),
                             ("Down", lambda: self.move_layer(1))):
            ttk.Button(layer_buttons, text=text, command=action, style="Quiet.TButton", width=7).pack(side="left")
        ttk.Label(sidebar, text="Asset library").pack(anchor="w", pady=(10, 0))
        self.source_picker = ttk.Combobox(sidebar, state="readonly", width=24,
                                          postcommand=self.list_source_options)
        self.source_picker.pack(fill="x")
        self.source_picker.bind("<<ComboboxSelected>>", self.change_asset_source)
        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *_: self.filter_assets())
        ttk.Entry(sidebar, textvariable=self.search).pack(fill="x", pady=3)
        self.assets = ttk.Treeview(sidebar, show="tree", height=5, selectmode="browse")
        scroll = ttk.Scrollbar(sidebar, command=self.assets.yview)
        def scroll_assets(first, last):
            scroll.set(first, last)
            self.schedule_thumbnails()
        self.assets.configure(yscrollcommand=scroll_assets)
        scroll.pack(side="right", fill="y")
        self.assets.pack(fill="both", expand=True)
        self.asset_info = tk.StringVar()
        ttk.Label(sidebar, textvariable=self.asset_info, wraplength=215, justify="left", foreground="#b9b5af",
                  font=("Segoe UI", 8)).pack(side="bottom", anchor="w", pady=(4, 0))
        self.assets.bind("<ButtonPress-1>", self.start_asset_drag)
        self.assets.bind("<ButtonRelease-1>", self.drop_asset)
        self.assets.bind("<B1-Motion>", self.preview_asset_drag)
        self.assets.bind("<Map>", lambda _: self.schedule_thumbnails())
        self.assets.bind("<Double-1>", self.add_clicked_asset)
        self.assets.bind("<<TreeviewSelect>>", self.show_asset_info)
        self.assets.bind("<Return>", self.add_selected_asset)

        self.canvas = tk.Canvas(stage, bg="#111217", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=8)
        self.canvas_image = self.canvas.create_image(0, 0, anchor="nw")
        self.canvas.bind("<Configure>", lambda _: self.render())
        self.canvas.bind("<ButtonPress-1>", self.start_layer_drag)
        self.canvas.bind("<ButtonRelease-1>", self.drop_layer)
        self.canvas.bind("<B1-Motion>", self.move_drag_outline)
        self.canvas.bind("<Button-3>", self.layer_menu)
        self.canvas.bind("<MouseWheel>", lambda e: self.change_zoom(1 if e.delta > 0 else -1, (e.x, e.y)))
        self.canvas.bind("<Control-MouseWheel>", lambda e: (self.resize_layer(wheel=e.delta > 0), "break")[1])
        self.canvas.bind("<ButtonPress-2>", self.start_pan)
        self.canvas.bind("<B2-Motion>", self.pan)
        self.canvas.bind("<ButtonRelease-2>", self.end_pan)
        self.canvas.bind("<KeyPress-space>", lambda _: self.hold_space(True))
        self.canvas.bind("<KeyRelease-space>", lambda _: self.hold_space(False))
        self.canvas.bind("<FocusOut>", lambda _: self.hold_space(False))
        self.canvas.bind("<Escape>", lambda _: self.escape())
        view_controls = ttk.Frame(stage)
        view_controls.pack(fill="x", padx=8)
        for label, action in (("−", lambda: self.change_zoom(-1)), ("+", lambda: self.change_zoom(1)),
                              ("Fit", self.fit_view), ("100%", self.actual_view), ("Reset view", self.fit_view)):
            ttk.Button(view_controls, text=label, command=action, width=10 if label == "Reset view" else 4).pack(side="left")
        self.zoom_note = tk.StringVar()
        ttk.Label(view_controls, textvariable=self.zoom_note, padding=(8, 0)).pack(side="left")
        self.placement = tk.StringVar()
        ttk.Label(view_controls, textvariable=self.placement).pack(side="right")
        self.clock = tk.StringVar()
        ttk.Label(stage, textvariable=self.clock, foreground="#b9b5af").pack(anchor="w", padx=8)
        self.scrubber_position = tk.DoubleVar()
        self.scrubber = ttk.Scale(stage, variable=self.scrubber_position, from_=0, to=1,
                                  command=self.seek)
        self.scrubber.pack(fill="x", padx=8)

        props = bodies["layer"]
        self.layer_source_note = tk.StringVar()
        ttk.Label(props, textvariable=self.layer_source_note, wraplength=225).pack(anchor="w")
        settings = ttk.Frame(props)
        settings.pack(fill="x")
        self.values = {}
        self.fields = {}
        for row, (label, key) in enumerate((("Name", "name"), ("Scale (%)", "scale"),
                                              ("Depth", "depth"), ("Phase (ms)", "phase_ms"))):
            ttk.Label(settings, text=label).grid(row=row, column=0, sticky="w", pady=2)
            value = self.values[key] = tk.StringVar()
            field = self.fields[key] = ttk.Entry(settings, textvariable=value, width=12)
            field.grid(row=row, column=1, sticky="ew", padx=4)
            attach(field, HELP[label])
            field.bind("<FocusIn>", lambda event: setattr(event.widget, "layer_key", self.selected()))
            field.bind("<Return>", lambda event, name=key: self.commit_field(name, event.widget))
            field.bind("<FocusOut>", lambda event, name=key: self.commit_field(name, event.widget))
        settings.columnconfigure(1, weight=1)
        ttk.Label(settings, text="Facing").grid(row=4, column=0, sticky="w", pady=2)
        self.facing_field = ttk.Combobox(settings, state="disabled", width=12)
        attach(self.facing_field, HELP["Facing"])
        self.facing_field.grid(row=4, column=1, sticky="ew", padx=4)
        self.facing_field.bind("<<ComboboxSelected>>", lambda _: self.change_facing(int(self.facing_field.get()[:-1])))
        sizing = ttk.Frame(props)
        sizing.pack(anchor="w", pady=(4, 2))
        ttk.Label(sizing, text="Size").grid(row=0, column=0)
        for column, (text, action, tip) in enumerate((("−", lambda: self.resize_layer(-1), "Smaller (next preset size)"),
                                  ("+", lambda: self.resize_layer(1), "Larger (next preset size)"),
                                  ("100%", lambda: self.resize_layer(to=100), "Back to the asset's own size"),
                                  ("⇆ Flip", self.flip_layer, "Mirror left/right (X)"),
                                  ("Clear keys", self.clear_scale_keys,
                                   "Remove size keys: the layer keeps its starting size"))):
            button = ttk.Button(sizing, text=text, command=action, style="Quiet.TButton",
                                width=9 if len(text) > 6 else 6 if len(text) > 2 else 3)
            wide = text == "Clear keys"         # on a row of its own, so the panel's usual width shows it whole
            button.grid(row=int(wide), column=1 if wide else column + 1, columnspan=4 if wide else 1, sticky="w", padx=1, pady=(2, 0) if wide else 0)
            attach(button, tip)
        for label, key in (("Visible", "visible"), ("Flipped left/right", "flip"), ("Use room depth mask", "occlude"),
                           ("Face travel direction", "auto_face"), ("Locked", "locked")):
            value = self.values[key] = tk.BooleanVar()
            toggle = self.fields[key] = ttk.Checkbutton(
                props, text=label, variable=value, command=lambda name=key: self.commit_field(name))
            toggle.pack(anchor="w")

        actions = ttk.Frame(props)
        actions.pack(anchor="w", pady=4)
        self.default_actions = {}
        for kind in ("Walking", "Idle"):
            button = ttk.Button(actions, text=kind, state="disabled",
                                command=lambda selected=kind: self.use_action(selected))
            button.grid(row=0, column=len(self.default_actions), padx=(0, 4))
            self.default_actions[kind] = button
        self.follow_button = ttk.Button(actions, text="Add follow-up", state="disabled", command=self.add_follow_up)
        self.follow_button.grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))
        props = bodies["camera"]
        camera = ttk.Frame(props)
        camera.pack(fill="x")
        self.camera_width = tk.StringVar()
        self.camera_x = tk.StringVar()
        for row, (label, value) in enumerate((("Viewport width", self.camera_width), ("Camera X", self.camera_x))):
            ttk.Label(camera, text=label).grid(row=row, column=0, sticky="w", pady=2)
            ttk.Entry(camera, width=10, textvariable=value).grid(row=row, column=1, sticky="ew", padx=4)
        camera.columnconfigure(1, weight=1)
        ttk.Button(props, text="Set camera at playhead", command=self.apply_camera).pack(anchor="w", pady=4)
        ttk.Button(props, text="Reset camera", command=self.reset_camera).pack(anchor="w")
        ttk.Button(props, text="Close camera path", command=self.close_camera_path).pack(anchor="w", pady=4)
        ttk.Button(props, text="Loop path tools…", command=self.path_tools).pack(anchor="w", pady=4)
        audio_tracks.build_audio_panel(self, bodies["audio"])
        self.apply_sections()

        timeline = ttk.Frame(self)
        timeline.pack(before=panes, side="bottom", fill="x", pady=(8, 0))
        ttk.Label(timeline, text="Timeline", font=("Segoe UI Semibold", 12)).pack(anchor="w")
        columns = ("time", "x", "y", "animation")
        tracks = ttk.Frame(timeline)
        tracks.pack(fill="x")
        self.track_canvas = tk.Canvas(tracks, height=154, bg="#24252b", highlightthickness=0, width=420)
        self.track_canvas.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.track_canvas.bind("<Configure>", lambda _: self.draw_tracks())
        self.track_canvas.bind("<Button-1>", self.select_track_time)
        self.points = ttk.Treeview(tracks, columns=columns, show="headings", height=3, selectmode="browse")
        for col, label, width in zip(columns, ("Time (ms)", "X", "Y", "Media"), (75, 48, 48, 205)):
            self.points.heading(col, text=label)
            self.points.column(col, width=width, stretch=col == "animation")
        waypoint_scroll = ttk.Scrollbar(tracks, command=self.points.yview)
        waypoint_scroll.pack(side="right", fill="y")
        self.points.configure(yscrollcommand=waypoint_scroll.set)
        self.points.pack(side="right", fill="both", expand=True)
        self.points.bind("<<TreeviewSelect>>", self.populate_waypoint)
        buttons = ttk.Frame(timeline)
        buttons.pack(fill="x", pady=(5, 0))
        self.point_fields = [tk.StringVar() for _ in range(3)]
        for label, value in zip(("Time (ms)", "X", "Y"), self.point_fields):
            ttk.Label(buttons, text=label).pack(side="left", padx=(4, 2))
            ttk.Entry(buttons, textvariable=value, width=7).pack(side="left")
        self.point_phase = ttk.Combobox(buttons, state="readonly", width=17)      # shown for assets with headings only
        self.point_phase.bind("<<ComboboxSelected>>", self.choose_phase)
        attach(self.point_phase, HELP["Phase"])
        self.point_role = ttk.Combobox(buttons, state="readonly", width=40)
        self.point_role.pack(side="left", padx=4)
        self.point_role.bind("<<ComboboxSelected>>", self.choose_animation)
        for text, step, tip in (("◀", -1, "Previous animation (,)"), ("▶", 1, "Next animation (.)")):
            cycle = ttk.Button(buttons, text=text, width=3, style="Quiet.TButton",
                               command=lambda step=step: self.cycle_animation(step))
            cycle.pack(side="left")
            attach(cycle, tip)
        for label, action in (("Set waypoint", self.set_waypoint), ("Use playhead", self.use_playhead),
                              ("Remove waypoint", self.remove_waypoint), ("Patrol return", self.patrol)):
            ttk.Button(buttons, text=label, command=action).pack(side="left", padx=(0, 4))

    def build_sections(self, props):
        """Fold-open headers for the side panel's groups; returns each group's body frame."""
        style = ttk.Style(self)
        style.configure("Section.TButton", anchor="w", font=("Segoe UI Semibold", 12))
        self.section_kind = "picture"
        self.accordion = tk.BooleanVar(value=panel_sections.load(self.app.preferences.data)["accordion"])
        option = ttk.Checkbutton(props, text="Only one section open at a time", variable=self.accordion,
                                 command=self.change_accordion)
        option.pack(anchor="w", pady=(0, 4))
        attach(option, "On: opening a section folds the others, so the one in use stays in view")
        self.section_headers, self.section_bodies = {}, {}
        for name in panel_sections.SECTIONS:
            holder = ttk.Frame(props)
            holder.pack(fill="x", pady=(2, 0))
            header = ttk.Button(holder, text=panel_sections.header_text(name, False), style="Section.TButton",
                                command=lambda name=name: self.toggle_section(name))
            header.pack(fill="x")
            header.bind("<Return>", lambda _, name=name: self.toggle_section(name))
            body = ttk.Frame(holder, padding=(6, 2, 0, 6))
            self.section_headers[name], self.section_bodies[name] = header, body
        return self.section_bodies

    def section_state(self):
        return panel_sections.load(self.app.preferences.data)

    def open_sections(self):
        return self.section_state()["open"][self.section_kind]

    def store_sections(self, opened=None, accordion=None):
        state = panel_sections.update(self.section_state(), self.section_kind, opened, accordion)
        self.app.preferences.save(panel_sections.save(self.app.preferences.data, state))
        self.apply_sections()

    def toggle_section(self, name):
        opened = self.open_sections()
        self.store_sections(panel_sections.toggle(opened, name, self.accordion.get()))
        if name not in opened and self.accordion.get():
            self.property_canvas.yview_moveto(0)

    def open_section(self, name):
        opened = self.open_sections()
        if name not in opened:
            self.toggle_section(name)

    def change_accordion(self):
        self.store_sections(accordion=self.accordion.get())

    def apply_sections(self):
        opened = self.open_sections()
        for name, body in self.section_bodies.items():
            self.section_headers[name].configure(text=panel_sections.header_text(name, name in opened))
            if name in opened:
                body.pack(fill="x")
            else:
                body.pack_forget()

    def open_components(self):
        if not self.model:
            return
        rows = room_component_rows(self.model.base)
        if not rows:
            return
        dialog = tk.Toplevel(self)
        dialog.title("Scene components")
        dialog.transient(self.winfo_toplevel())
        panel = ttk.Frame(dialog, padding=12)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Component visibility keeps the scene depth mask.").pack(anchor="w", pady=(0, 6))
        for key, label in rows:
            visible = tk.BooleanVar(value=key not in self.model.hidden_room_components)
            ttk.Checkbutton(panel, text=label, variable=visible,
                            command=lambda key=key, visible=visible:
                            self.set_room_component(key, visible.get())).pack(anchor="w", fill="x")

    def set_room_component(self, key, visible):
        hidden = self.model.hidden_room_components
        updated = hidden - {key} if visible else hidden | {key}
        if updated != hidden:
            self.update_model(replace(self.model, hidden_room_components=updated))

    def start_room(self, asset, base, mask, source_library, catalogue_path, background=None, sources=None):
        binding = SourceLibrary(catalogue_path, source_library, (asset.game, asset.edition))
        self.library_digest = binding.digest
        self.sources = {**(sources or {}), binding.digest: binding}
        self.asset_source = binding
        self.list_source_options()
        label = next((label for label, path in self.app.paths.items() if path == Path(catalogue_path)), "")
        self.source_picker.set(label)
        self.background_ref = background
        self.room_components_button.configure(state="normal" if base.entities else "disabled")
        self.stop()
        if self.inspector and self.inspector.winfo_exists():
            self.inspector.close()
        self.loop_region = LoopRegion(0, base.duration_ms)
        self.loop_enabled.set(True)
        self.source_library = source_library
        self.catalogue_path = catalogue_path
        self.records = binding.records
        if not base.source:
            primary = source_library.query(asset.game, asset.edition, key=asset.key)[0][1]
            base = replace(base, source={"archive": binding.descriptor()["archives"],
                                        "room_id": primary["metadata"]["id"],
                                        "room_sha256": primary["metadata"]["source_sha256"]})
        base = replace(base, source={**base.source, "game": asset.game, "edition": asset.edition,
                                     "catalogue_sha256": binding.digest})
        self.thumbnail_images.clear()
        self.thumbnail_pending.clear()
        self.thumbnail_generation += 1
        self.view = CanvasView()
        self.serial = 0
        self.position = 0
        flags = set(background["components"]) if background and "components" in background else None
        hidden = hidden_room_tracks(base, flags, lambda cost: source_library.semantics(
            AssetId(asset.game, asset.edition, f"costume:{cost}"))["classification"])
        self.title_line.configure(text=f"{asset.game} · {asset.key} · {base.background.width} × {base.background.height}")
        self.section_kind = panel_sections.scene_kind(is_blank(asset))
        self.apply_sections()
        model = Composition(asset, base, base.duration_ms, mask,
                            camera_points=dict(zip(base.camera_track.times, base.camera_track.positions))
                            if base.camera_track else {0: base.camera},
                            viewport_width=base.size[0], palette_excerpt=base.palette_excerpt,
                            hidden_room_components=hidden)
        self.update_model(model, record=False)
        self.camera_x.set(str(base.camera[0]))
        self.search.set("")
        self.filter_assets()

    def filter_assets(self):
        self.assets.delete(*self.assets.get_children())
        self.palette = {}
        search = self.search.get().casefold().split()
        self.asset_details = {}
        if self.model is None:
            return
        motion = self.asset_motion()
        for asset, record in sorted(self.asset_source.records.items(), key=lambda pair: list_key(*pair)):
            if record["kind"] not in {"costume", "object"}:
                continue
            name = self.app.preferences.annotation(asset).get("name") or record["semantics"].get("display_name") or asset.key
            if not all(term in f"{name} {asset.key}".casefold() for term in search):
                continue
            options = self.layer_options(asset, self.asset_source)
            if options:
                animations = animation_labels(record, self.app.preferences.annotation(asset))
                walking = next((role for _,role in options if (match := DIRECTION.fullmatch(role))
                                and animations.get(match[1], {}).get("type") == "Walking"), None)
                self.palette[asset.key] = (asset, walking or options[0][1])
                badge, detail = layer_assets.summary(record, self.app.preferences.annotation(asset), options,
                                                     motion.get(asset.key, {}))
                self.asset_details[asset.key] = f"{name}\n{detail}" if detail else ""
                label = f"{name} · {asset.key}" if name != asset.key else name
                self.assets.insert("", "end", iid=asset.key,
                                   image=self.thumbnail_images.get(asset.key, self.placeholder),
                                   text=f"{label}   {badge}" if badge else label)
        self.schedule_thumbnails()

    def schedule_thumbnails(self):
        if self.thumbnail_timer is None:
            self.thumbnail_timer = self.after(65, self.load_thumbnails)

    def load_thumbnails(self):
        self.thumbnail_timer = None
        if not self.model or not self.assets.winfo_ismapped():
            return
        generation = self.thumbnail_generation
        library = self.asset_source.library
        visible = dict.fromkeys(self.assets.identify_row(y)
                                for y in range(1, self.assets.winfo_height(), 14))
        keys = [key for key in visible if key in self.palette
                and key not in self.thumbnail_images and key not in self.thumbnail_pending][:12]
        if not keys:
            return
        self.thumbnail_pending.update(keys)
        items = [(key, *self.palette[key]) for key in keys]

        def prepare():
            results = {}
            for key, asset, role in items:
                try:
                    results[key] = thumbnail_frame(library, asset, role, 26,
                                                    self.app.preferences.path.parent / "thumbnails")
                except (OSError, ValueError) as exc:
                    results[key] = exc
            return results

        def complete(results):
            for key, image in results.items():
                if isinstance(image, Exception):
                    self.thumbnail_images[key] = self.placeholder
                    self.app.report_error(f"Thumbnail {key}", image)
                    continue
                photo = self.thumbnail_images[key] = (
                    ImageTk.PhotoImage(image, master=self) if image is not None else self.placeholder)
                if self.assets.exists(key):
                    self.assets.item(key, image=photo)
            self.thumbnail_pending.difference_update(keys)
            self.schedule_thumbnails()

        self.app.submit("Generate visible room-library thumbnails", prepare, complete,
                        lambda: self.winfo_exists() and self.thumbnail_generation == generation)

    def list_source_options(self):
        self.source_picker.configure(values=tuple(self.app.libraries))

    def remember_source(self, binding):
        return self.sources.setdefault(binding.digest, binding)

    def change_asset_source(self, event=None):
        if not self.model:
            return
        label = self.source_picker.get()
        binding = SourceLibrary(self.app.paths[label], self.app.libraries[label], self.app.editions[label])
        self.asset_source = self.remember_source(binding)
        self.thumbnail_generation += 1
        self.thumbnail_images.clear()
        self.thumbnail_pending.clear()
        self.filter_assets()

    def layer_options(self, asset, source=None):
        binding = source or self.sources[self.library_digest]
        if isinstance(binding, FontPackageSource):
            return [("Text", TEXT_ROLE)]
        record, annotation = binding.record(asset), self.app.preferences.annotation(asset)
        options = layer_options(record, annotation)
        if record["kind"] != "costume":
            return options
        cache = self.__dict__.setdefault("_binding_motion", {})
        if binding.path not in cache:
            try:
                cache[binding.path] = load_costume_motion(binding.path)
            except (OSError, ValueError, KeyError):
                cache[binding.path] = {}
        return layer_assets.plain_options(record, annotation, options, cache[binding.path].get(asset.key, {}))

    def binding_for(self, layer):
        key = layer.source or self.library_digest
        if key not in self.sources:
            raise ValueError(f"Register the source library for {layer.asset.game}/{layer.asset.edition}/{layer.asset.key}")
        return self.sources[key]

    def text_for(self, layer):
        binding = self.binding_for(layer)
        if not isinstance(binding, FontPackageSource):
            raise ValueError(f"{layer.name} is a text layer but its source is not a font package")
        return binding.text_selection(layer)

    def add_text_layer(self, path=None):
        """Add a text layer in a game font from a font package (Font Studio › Save font package…)."""
        if self.model is None:
            raise ValueError("Open a room or a blank scene in Create before adding text")
        path = path or filedialog.askopenfilename(parent=self, title="Choose a font package",
                                                  filetypes=[("ScummBucket font package", "*.sbfont.json"),
                                                             ("JSON", "*.json")])
        if not path:
            return
        source = self.remember_source(FontPackageSource.open(path))
        sample = "Text"
        try:
            text_codes(source.package, sample)
        except ValueError:
            sample = ""
        x, y = self.scene.camera_at(self.position)
        width, height = self.scene.size
        self.serial += 1
        key = f"layer-{self.serial}"
        layer = Layer(f"Text ({source.package.get('name', 'font')})", source.asset,
                      [Waypoint(0, (x + width // 2, y + height // 3), TEXT_ROLE)], source=source.digest,
                      text=dict(default_text_settings(sample), anchor="top",
                                **({"colour": {"mode": "font"}} if source.package.get("default_colour") == "font" else {})))
        self.update_model(replace(self.model, layers=dict(self.model.layers, **{key: layer})), key)
        text_dialog(self, key)

    def edit_text_layer(self):
        key = self.selected()
        if not key or self.model.layers[key].text is None:
            raise ValueError("Select a text layer first")
        text_dialog(self, key)

    def sequence_for(self, asset, role):
        return self.sources[self.library_digest].selection(asset, role)[0]

    def has_role(self, asset, role):
        return self.sources[self.library_digest].has_role(asset, role)

    def add_layer(self, asset, role, position=None, *, source=None):
        if self.model is None:
            raise ValueError("Open a room in Create before adding a layer")
        binding = self.remember_source(source or self.sources[self.library_digest])
        if not binding.has_role(asset, role):
            raise ValueError("Choose a standalone costume animation or object image state")
        if position is None:
            x, y = self.scene.camera_at(self.position)
            width, height = self.scene.size
            position = (x + width // 2, y + height * 3 // 4)
        record = binding.record(asset)
        name = self.app.preferences.annotation(asset).get("name") or record["semantics"].get("display_name") or asset.key
        self.serial += 1
        key = f"layer-{self.serial}"
        layers = dict(self.model.layers, **{key: Layer(name, asset, [Waypoint(0, position, role)], source=binding.digest)})
        self.update_model(replace(self.model, layers=layers), key)

    def add_room_objects(self, room, configuration, hidden_names=()):
        """Turn a room-object kit into one editable layer per object, at its decoded position.

        Each layer starts in the kit's chosen state (or hidden), so state changes can be keyframed
        with ordinary waypoints. The backdrop's own copies of these objects are switched off.
        """
        if self.model is None:
            raise ValueError("Open a room in Create before adding room objects")
        binding = self.sources[self.library_digest]
        layers = dict(self.model.layers)
        hidden_tracks = set(self.model.hidden_room_components)
        added = skipped = 0
        for component in configuration["components"]:
            track = f"room-object-{component['object']}"
            asset = AssetId(room.game, room.edition, f"object:{configuration['physical_room']}:{component['object']}")
            role = HIDDEN_ROLE if track in hidden_names else component["image"].casefold()
            if not binding.has_role(asset, role):
                skipped += 1  # no layer replaces it, so the room's own copy must stay visible (no hole)
                continue
            hidden_tracks.add(track)
            position = tuple(component["position"])
            points = [Waypoint(0, position, role)]
            if component.get("keyframes"):
                frames = repeated(component["keyframes"], component.get("repeat_ms"), self.model.duration)
                roles = [HIDDEN_ROLE if state == 0 else state_tag(state).casefold() for _, state in frames]
                if all(binding.has_role(asset, name) for name in roles):
                    timed = {}
                    for (time, _), name in zip(frames, roles):
                        timed[time] = name  # a later state at the same instant wins
                    if 0 not in timed:  # animation begins in the kit's chosen state until its first change
                        timed[0] = role
                    points = [Waypoint(time, position, name) for time, name in sorted(timed.items())
                              if 0 <= time <= self.model.duration]
            self.serial += 1
            layers[f"layer-{self.serial}"] = Layer(component.get("label") or asset.key, asset, points,
                                                   source=binding.digest)
            added += 1
        groups = dict(self.model.groups)
        fresh = [key for key in layers if key not in self.model.layers]
        if len(fresh) > 1:  # one parent for the parts, so a many-piece room stays manageable
            layers, groups, _ = layer_groups.make_group(layers, groups, fresh, "Room objects")
        self.update_model(replace(self.model, layers=layers, groups=groups,
                                  hidden_room_components=frozenset(hidden_tracks)))
        return added, skipped

    def start_asset_drag(self, event):
        self.drag_asset = self.assets.identify_row(event.y)
        self.drag_sprite = None

    def drop_asset(self, event):
        asset, self.drag_asset = self.drag_asset, None
        self.clear_drag()
        if asset in self.palette:
            point = self.room_point(event.x_root - self.canvas.winfo_rootx(),
                                    event.y_root - self.canvas.winfo_rooty())
            if point:
                self.add_layer(*self.palette[asset], point, source=self.asset_source)

    def add_clicked_asset(self, event):
        self.drag_asset = None
        key = self.assets.identify_row(event.y)
        if key in self.palette:
            self.add_layer(*self.palette[key], source=self.asset_source)
        return "break"

    def add_selected_asset(self, event=None):
        selection = self.assets.selection()
        if selection:
            self.add_layer(*self.palette[selection[0]], source=self.asset_source)

    def selected(self):
        if self.model is None:
            return None
        selection = self.layers.selection()
        return selection[0] if selection and selection[0] in self.model.layers else None

    def selected_group(self):
        if self.model is None:
            return None
        selection = self.layers.selection()
        return selection[0] if selection and selection[0] in self.model.groups else None

    def selected_layers(self):
        if self.model is None:
            return []
        return [key for key in self.layers.selection() if key in self.model.layers]

    def layer_locked(self, layer):
        return layer_groups.is_locked(layer, self.model.groups)

    def remember_collapsed(self):
        """Remember which groups are folded (a view setting, not part of the saved document)."""
        if self.model is None:
            return
        for gid in self.model.groups:
            if self.layers.exists(gid):
                (self.collapsed.discard if self.layers.item(gid, "open") else self.collapsed.add)(gid)

    def group_selected(self):
        """Put the selected layers into a new group (selected groups are grouped too)."""
        if self.model is None:
            return
        keys = self.selected_layers()
        if not keys:
            self.app.status.set("Select one or more layers to group (Ctrl-click or Shift-click for several).")
            return
        name = simpledialog.askstring("New group", "Group name", initialvalue="Group", parent=self)
        if not name:
            return
        layers, groups, gid = layer_groups.make_group(self.model.layers, self.model.groups, keys, name)
        self.update_model(replace(self.model, layers=layers, groups=groups), gid)

    def ungroup_selected(self):
        """Dissolve the selected group (or the group of the selected layer); its layers are kept."""
        if self.model is None:
            return
        gid = self.selected_group()
        if gid is None and self.selected_layers():
            gid = self.model.layers[self.selected_layers()[0]].group
        if gid is None:
            self.app.status.set("Select a group (or a layer inside one) to ungroup.")
            return
        layers, groups = layer_groups.ungroup(self.model.layers, self.model.groups, gid)
        self.update_model(replace(self.model, layers=layers, groups=groups))

    def toggle_group_property(self, name):
        gid = self.selected_group()
        if gid:
            group = self.model.groups[gid]
            self.update_model(replace(self.model, groups=dict(self.model.groups,
                                                              **{gid: replace(group, **{name: not getattr(group, name)})})), gid)

    def rename_group(self):
        gid = self.selected_group()
        if gid:
            name = simpledialog.askstring("Rename group", "Group name", initialvalue=self.model.groups[gid].name,
                                          parent=self)
            if name and name.strip():
                self.update_model(replace(self.model, groups=dict(
                    self.model.groups, **{gid: replace(self.model.groups[gid], name=name.strip())})), gid)

    def move_selected_to_group(self, gid):
        keys = self.selected_layers()
        if keys:
            self.update_model(replace(self.model, layers=layer_groups.move_layers(
                self.model.layers, self.model.groups, keys, gid)))

    def move_group_by(self, dx, dy):
        gid = self.selected_group()
        if gid:
            self.update_model(replace(self.model, layers=layer_groups.translate(
                self.model.layers, self.model.groups, gid, dx, dy)), gid)

    def layer_tree_menu(self, event):
        """Right-click in the layer list: group actions."""
        if self.model is None:
            return
        row = self.layers.identify_row(event.y)
        if row and row not in self.layers.selection():
            self.layers.selection_set(row)
        menu = tk.Menu(self.layers, tearoff=False)
        gid = self.selected_group()
        menu.add_command(label="Group selected layers…", command=self.group_selected)
        if gid:
            menu.add_command(label="Rename group…", command=self.rename_group)
            menu.add_command(label="Show / hide group", command=lambda: self.toggle_group_property("visible"))
            menu.add_command(label="Lock / unlock group", command=lambda: self.toggle_group_property("locked"))
            for label, vector in (("Nudge group left 10 px", (-10, 0)), ("Nudge group right 10 px", (10, 0)),
                                  ("Nudge group up 10 px", (0, -10)), ("Nudge group down 10 px", (0, 10))):
                menu.add_command(label=label, command=lambda v=vector: self.move_group_by(*v))
        if self.selected_layers():
            target = tk.Menu(menu, tearoff=False)
            target.add_command(label="(no group)", command=lambda: self.move_selected_to_group(None))
            for group_id, group in self.model.groups.items():
                target.add_command(label=group.name, command=lambda g=group_id: self.move_selected_to_group(g))
            menu.add_cascade(label="Move to group", menu=target)
        menu.add_command(label="Ungroup", command=self.ungroup_selected)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def flip_layer(self):
        self.toggle_layer_property("flip")

    def resize_layer(self, direction=0, *, to=None, wheel=None):
        """Size in presets (±), straight to a value, or a smooth wheel step."""
        key = self.selected()
        if not key:
            return
        if str(self.fields["scale"].cget("state")) == "disabled":
            return
        layer = self.model.layers[key]
        current = layer_assets.scale_at(layer.scale, layer.scale_keys, self.position)
        value = (to if to is not None else layer_assets.wheel_scale(current, wheel) if wheel is not None
                 else layer_assets.step_scale(current, direction))
        self.values["scale"].set(str(value))
        self.commit_field("scale")

    def cycle_animation(self, step, mode="animation"):
        """Move the active waypoint to the next or previous animation (or facing) at the playhead."""
        self.end_preview()
        active = self.active_waypoint()
        if not active or active[1].locked or self.layer_locked(active[1]):
            return
        key, layer, point = active
        options = next((own for _, own in self.phases if point.role in {value for _, value in own}), self.active_options)
        self.switch_animation(self.as_faced(layer, point, layer_assets.step_role(options, point.role, step, mode)))

    def as_faced(self, layer, point, role):
        """``role`` at the side the layer had before it was hidden; unchanged when the animation at ``point`` has a side of its own."""
        available = {value for _, value in self.active_options}.__contains__
        if role is None or facing_of(point.role, available) is not None:
            return role
        facing = layer_assets.kept_facing(layer.points, point.time, self.active_options)
        return (role_at(role, facing, available) if facing is not None else None) or role

    def switch_animation(self, role):
        """Give the layer ``role`` from the playhead on, and show it once when the scene is paused."""
        self.end_preview()
        key, layer, point = self.active_waypoint()
        if role != point.role:
            self.put_waypoint(key, replace(point, time=self.position, role=role,
                                           position=self.scene.motion[key].at(self.position),
                                           jump=point.jump and point.time == self.position, facing_override=True))
            labels = {r: label for label, r in self.active_options}
            self.app.status.set(f"{layer.name}: {labels.get(role, role)}")
        self.preview_animation(key)

    def choose_phase(self, event=None):
        """A heading picked beside the animation box: list its animations and switch to the first."""
        self.end_preview()
        active, index = self.active_waypoint(), self.point_phase.current()
        if not active or index < 0 or active[1].locked or self.layer_locked(active[1]):
            return
        role = active[2].role
        own = self.phases[index][1]
        if role not in {value for _, value in own}:
            available = {value for _, value in self.active_options}.__contains__
            facing = facing_of(role, available)
            wanted = (role_at(own[0][1], facing, available) if facing is not None else None) or own[0][1]
            self.switch_animation(self.as_faced(active[1], active[2], wanted))

    def choose_animation(self, event=None):
        """An animation picked in the box starts at the playhead at once, unless other waypoint values were typed first."""
        self.end_preview()
        active, role = self.active_waypoint(), self.chosen_role()
        if not active or role is None or active[1].locked or self.layer_locked(active[1]):
            return
        point = active[2]
        if [var.get() for var in self.point_fields] == [str(value) for value in (point.time, *point.position)]:
            self.switch_animation(role)

    def preview_animation(self, key):
        """Play from the playhead to the end of the layer's animation (a cycle runs twice), then return to the playhead."""
        if self.playing or not self.scene:
            return
        state = self.scene.entity_state_at(next(row for row in self.scene.entities if row[0] == key), self.position)
        if not isinstance(state[1], Sequence) or len(state[1].ends) < 2:
            return
        layer = self.model.layers[key]
        cycle = layer_assets.repeats(self.binding_for(layer).record(layer.asset), self.active_waypoint()[2].role)
        end = min(self.position + state[1].ends[-1] * (2 if cycle else 1), self.scene.duration_ms - 1)
        if end > self.position:
            self.toggle_play()
            self.play_button.configure(text="Play")
            self.preview_span = self.position, end

    def end_preview(self):
        if self.preview_span:
            self.stop()

    def show_asset_info(self, event=None):
        selection = self.assets.selection()
        info = getattr(self, "asset_details", {}).get(selection[0]) if selection else None
        self.asset_info.set(info or "")

    def asset_motion(self):
        cache = self.__dict__.setdefault("_motion", {})
        path = self.asset_source.path
        if path not in cache:
            try:
                cache[path] = load_costume_motion(path)
            except (OSError, ValueError, KeyError):
                cache[path] = {}
        return cache[path]

    def document_state(self):
        return self.model, self.loop_region, self.loop_enabled.get()

    def dirty(self):
        return self.model is not None and self.document_state() != self.saved_state

    def change_repeat(self):
        if self.model:
            self.history.record((self.model, self.loop_region, not self.loop_enabled.get()))
            self.app.update_document_title(self)
        self.draw_tracks()

    def update_model(self, model, select=None, *, loop=None, repeat=None, record=True):
        compiled = model.compile(self.sequence_for, self.has_role, bind_layer=self.binding_for,
                                 text_for=self.text_for)
        previous = self.document_state()
        self.stop()
        key = select or self.selected() or self.selected_group()
        changed_room = self.model is None or model.asset != self.model.asset
        if self.loop_region is None or (self.scene and self.loop_region == LoopRegion(0, self.scene.duration_ms)):
            self.loop_region = LoopRegion(0, compiled.duration_ms)
        elif self.loop_region.end > compiled.duration_ms:
            end = compiled.duration_ms
            self.loop_region = LoopRegion(min(self.loop_region.start, end - 1), end)
        if loop is not None:
            loop.validate(compiled.duration_ms)
            self.loop_region = loop
        if repeat is not None:
            self.loop_enabled.set(repeat)
        self.model, self.scene = model, compiled
        if record and previous[0] is not None and previous != self.document_state():
            self.history.record(previous)
        self.app.update_document_title(self)
        self.position = min(self.position, compiled.duration_ms - 1)
        self.duration_value.set(str(model.duration))
        self.camera_width.set(str(compiled.size[0]))
        if changed_room:
            self.camera_x.set(str(compiled.camera_at(0)[0]))
        self.play_button.configure(state="normal")
        self.scrubber.configure(to=max(1, compiled.duration_ms - 1))
        self.layers.delete(*self.layers.get_children())
        for iid, parent, text, is_open in layer_groups.tree(model.layers, model.groups):
            self.layers.insert(parent, "end", iid=iid, text=text,
                               open=(iid not in self.collapsed) if iid in model.groups else is_open)
        if key in model.layers or key in model.groups:
            self.layers.selection_set(key)
            self.layers.see(key)
        self.populate_layer()
        audio_tracks.refresh(self)
        self.seek(self.position)

    def audio_mix_job(self, options):
        """MP4 export hook (workbench_export): writes this scene's audio mix for the export window."""
        return audio_tracks.mix_job(self, options)

    def restore_history(self, direction):
        state = getattr(self.history, direction)(self.document_state())
        if state:
            self.update_model(state[0], loop=state[1], repeat=state[2], record=False)

    def populate_layer(self, event=None):
        key = self.selected()
        self.points.delete(*self.points.get_children())
        if not key:
            for button in (*self.default_actions.values(), self.follow_button):
                button.configure(state="disabled")
            self.layer_source_note.set("")
            for widget in self.fields.values():
                widget.configure(state="disabled")
            self.facing_field.configure(state="disabled", values=())
            self.facing_field.set("")
            for var in self.values.values():
                var.set(False if isinstance(var, tk.BooleanVar) else "")
            for var in self.point_fields:
                var.set("")
            self.point_role.configure(values=())
            self.point_role.set("")
            self.phases = []
            self.point_phase.pack_forget()
            return
        layer = self.model.layers[key]
        for name, var in self.values.items():
            var.set(layer_assets.scale_at(layer.scale, layer.scale_keys, self.position) if name == "scale"
                    else getattr(layer, name))
            supported = (name != "occlude" or self.model.mask is not None) and (
                name not in {"phase_ms", "auto_face"} or layer.asset.key.startswith("costume:"))
            self.fields[name].configure(state="normal" if supported else "disabled")
        binding = self.binding_for(layer)
        self.layer_source_note.set(
            f"{layer.asset.game} / {layer.asset.edition} · {layer.asset.key} · {binding.digest[:8]}")
        self.active_options = self.layer_options(layer.asset, binding)
        labels = {role: label for label, role in self.active_options}
        self.phases = layer_assets.phases(binding.record(layer.asset), self.active_options)
        self.point_phase.configure(values=tuple(name for name, _ in self.phases))
        if self.phases:
            self.point_phase.pack(side="left", padx=(4, 0), before=self.point_role)
        else:
            self.point_phase.pack_forget()
        self.role_choices = layer_assets.animation_choices(self.active_options)
        if any(len(roles) > 1 for _, roles in self.role_choices):
            self.fields["auto_face"].configure(state="normal")
        for point in layer.points:
            self.points.insert("", "end", iid=str(point.time),
                               values=(point.time, *point.position, labels[point.role]))
        point = next((p for p in reversed(layer.points) if p.time <= self.position), layer.points[0])
        self.load_waypoint(point)
        self.refresh_facing()
        for kind, button in self.default_actions.items():
            button.configure(state="normal" if self.action_role(kind) else "disabled")
        self.follow_button.configure(state="normal" if self.follow_up() else "disabled")

    def follow_up(self):
        """``(time, role)`` of the recommended next animation, when the one at the playhead has played once, or None."""
        active = self.active_waypoint()
        if not active or active[1].locked or self.layer_locked(active[1]):
            return None
        key, layer, point = active
        role = layer_assets.follow_up(self.binding_for(layer).record(layer.asset), self.active_options, point.role)
        if role is None:
            return None
        state = self.scene.entity_state_at(next(row for row in self.scene.entities if row[0] == key), self.position)
        end = state[0] + state[1].ends[-1] - state[5] if isinstance(state[1], Sequence) else 0
        return (end, role) if end > point.time else None

    def add_follow_up(self):
        self.end_preview()
        found = self.follow_up()
        if not found:
            return
        time_ms, role = found
        if time_ms > self.model.duration:
            raise ValueError(f"Increase the scene duration to at least {time_ms} ms for the follow-up")
        key, layer, point = self.active_waypoint()
        if any(point.time < other.time <= time_ms for other in layer.points):
            raise ValueError("Another waypoint comes before this animation ends. Move or remove it first.")
        x, y = self.scene.motion[key].at(time_ms)
        dx, dy = layer_assets.follow_up_shift(self.binding_for(layer).record(layer.asset), point.role, layer.scale, layer.flip)
        self.put_waypoint(key, Waypoint(time_ms, (x + dx, y + dy), role, jump=bool(dx or dy)))
        self.seek(min(time_ms, self.scene.duration_ms - 1))

    def action_role(self, kind):
        active = self.active_waypoint()
        if not active or active[1].locked or self.layer_locked(active[1]):
            return None
        _, layer, point = active
        direction = DIRECTION.fullmatch(point.role)
        binding = self.binding_for(layer)
        if not direction:
            return self.as_faced(layer, point, layer_assets.action(binding.record(layer.asset), self.active_options, point.role, kind))
        labels = animation_labels(binding.record(layer.asset), self.app.preferences.annotation(layer.asset))
        roles = [role for _, role in self.active_options if
                 (match := DIRECTION.fullmatch(role)) and match[2] == direction[2] and
                 labels.get(match[1], {}).get("type") == kind]
        return roles[0] if roles else None

    def use_action(self, kind):
        self.end_preview()
        role = self.action_role(kind)
        if role and not DIRECTION.fullmatch(role):
            self.switch_animation(role)
        elif role:
            key, _, point = self.active_waypoint()
            self.put_waypoint(key, replace(point, time=self.position, role=role,
                                           position=self.scene.motion[key].at(self.position),
                                           jump=point.jump and point.time == self.position))

    def active_waypoint(self):
        key = self.selected()
        if key:
            layer = self.model.layers[key]
            return key, layer, next(point for point in reversed(layer.points) if point.time <= self.position)
        return None

    def refresh_facing(self):
        active = self.active_waypoint()
        choices = layer_assets.facings(self.active_options, active[2].role) if active else []
        self.facing_field.configure(values=[f"{angle}°" for angle in choices],
                                    state="readonly" if choices else "disabled")
        if choices:
            effective = next(state[1] for row in self.scene.entities if row[0] == active[0]
                             for state in [self.scene.entity_state_at(row, self.position)])
            self.facing_field.set(f"{getattr(effective, 'facing', self.shown_facing(active[0], active[2].role))}°")
        else:
            self.facing_field.set("")
        return choices

    def shown_facing(self, key, role):
        """The side a layer faces now: automatic turning can differ from the waypoint's own role."""
        times = next(row[1] for row in self.scene.entities if row[0] == key)
        origins = self.scene.track_provenance.get(key, ())
        index = max(0, bisect_right(times, self.position) - 1)
        shown = origins[index].get("role", role) if index < len(origins) else role
        return facing_of(shown, {value for _, value in self.active_options}.__contains__)

    def change_facing(self, facing=None):
        self.end_preview()
        active = self.active_waypoint()
        choices = self.refresh_facing()
        if not choices:
            self.app.status.set("Facing is available for animations that can be shown from more than one side.")
            return
        key, layer, point = active
        if facing is None:
            current = int(self.facing_field.get()[:-1])
            facing = choices[(choices.index(current) + 1) % len(choices)] if current in choices else choices[0]
        if facing in choices:
            available = {value for _, value in self.active_options}.__contains__
            role = (point.role if facing == facing_of(point.role, available)
                    else role_at(point.role, facing, available))
            anchor = self.scene.motion[key].at(self.position)
            self.put_waypoint(key, Waypoint(self.position, anchor, role,
                                           jump=point.time == self.position and point.jump, facing_override=True))

    def load_waypoint(self, point):
        for var, value in zip(self.point_fields, (point.time, *point.position)):
            var.set(str(value))
        phase = next((i for i, (_, own) in enumerate(self.phases) if point.role in {value for _, value in own}), None)
        record = self.binding_for(self.model.layers[self.selected()]).record(self.model.layers[self.selected()].asset)
        self.role_choices = layer_assets.animation_choices(self.active_options if phase is None else self.phases[phase][1])
        self.point_role.configure(values=tuple(layer_assets.short_label(record, label, next(iter(roles.values())))
                                               for label, roles in self.role_choices), width=40 if phase is None else 26)
        if phase is not None:
            self.point_phase.current(phase)
        self.point_role.current(next(i for i, (_, roles) in enumerate(self.role_choices)
                                     if point.role in roles.values()))
        self.draw_tracks()

    def draw_tracks(self):
        canvas = self.track_canvas
        canvas.delete("all")
        if not self.scene:
            return
        start, end = 88, max(89, canvas.winfo_width() - 9)
        duration = max(1, self.scene.duration_ms - 1)
        selected = self.selected()
        items = list(self.model.layers.items())
        index = next((i for i, (key, _) in enumerate(items) if key == selected), 0)
        offset = max(0, min(index - 2, len(items) - 4))
        self.track_rows = [(None, "Camera", sorted(self.model.camera_points))]
        self.track_rows.extend((key, layer.name, [p.time for p in layer.points])
                               for key, layer in items[offset:offset + 4])
        for row, (key, name, times) in enumerate(self.track_rows):
            y = row * 22 + 13
            canvas.create_text(7, y, text=name[:13], fill="#e8b178" if key and key == selected else "#f3efe8",
                               anchor="w", font=("Segoe UI", 9))
            canvas.create_line(start, y, end, y, fill="#57545b")
            for t in times:
                x = start + (end - start) * t / duration
                canvas.create_oval(x-3, y-3, x+3, y+3, fill="#e8b178", outline="")
        audio_tracks.draw_row(self, canvas, 123, start, end, duration)
        if self.loop_enabled.get():
            for time_ms in (self.loop_region.start, self.loop_region.end):
                x = min(end, start + (end - start) * time_ms / duration)
                canvas.create_line(x, 3, x, 133, fill="#e8b178", dash=(2, 3))
        marker = start + (end - start) * self.position / duration
        canvas.create_line(marker, 3, marker, 134, fill="#f3efe8")
        canvas.create_text(start, 145, anchor="w", fill="#b9b5af", text="0 s")
        canvas.create_text(end, 145, anchor="e", fill="#b9b5af", text=f"{self.scene.duration_ms / 1000:g} s")

    def select_track_time(self, event):
        if not self.scene:
            return
        row = max(0, event.y // 22)
        if row < len(self.track_rows):
            key = self.track_rows[row][0]
            if key:
                self.layers.selection_set(key)
        self.stop()
        span = max(1, self.track_canvas.winfo_width() - 97)
        self.seek((event.x - 88) * (self.scene.duration_ms - 1) / span)

    def populate_waypoint(self, event=None):
        key, selection = self.selected(), self.points.selection()
        if key and selection:
            point = next(p for p in self.model.layers[key].points if p.time == int(selection[0]))
            self.load_waypoint(point)
            self.stop()
            self.seek(point.time)

    def replace_layer(self, key, layer):
        self.update_model(replace(self.model, layers=dict(self.model.layers, **{key: layer})), key)

    def commit_field(self, name, widget=None):
        self.end_preview()
        key = self.selected()
        if not key or (widget is not None and getattr(widget, "layer_key", None) != key):
            return "break"
        layer = self.model.layers[key]
        raw = self.values[name].get()
        try:
            value = self.layer_value(name, raw)
        except ValueError as exc:
            self.values[name].set(getattr(layer, name))
            self.app.status.set(str(exc))
            return "break"
        if name == "scale":
            return self.commit_scale(key, layer, value)
        if name == "occlude" and value and self.model.mask is None:
            self.values[name].set(False)
            self.app.status.set("This room has no compatible depth mask.")
        elif value != getattr(layer, name):
            self.replace_layer(key, replace(layer, **{name: value}))
        return "break"

    def commit_scale(self, key, layer, value):
        """Size at the playhead: at 0 ms it is the layer's starting size, later it becomes a scale key."""
        if value == layer_assets.scale_at(layer.scale, layer.scale_keys, self.position):
            return "break"
        base, keys = layer_assets.set_scale(layer.scale, layer.scale_keys, self.position, value)
        self.replace_layer(key, replace(layer, scale=base, scale_keys=keys))
        if self.position:
            self.app.status.set(f"Size {value}% keyed at {self.position / 1000:.2f} s. The size changes smoothly "
                                f"between keys (Size → Clear keys to go back to one size).")
        return "break"

    def clear_scale_keys(self):
        key = self.selected()
        if key and self.model.layers[key].scale_keys:
            layer = self.model.layers[key]
            self.replace_layer(key, replace(layer, scale_keys=[]))
            self.app.status.set("Scale keys cleared. The layer keeps its starting size.")

    @staticmethod
    def layer_value(name, value):
        if name == "name":
            if not value.strip():
                raise ValueError("Enter a layer name.")
            return value.strip()
        limits = {"scale": (1,400), "depth": (-32768,32767), "phase_ms": (0,600000)}
        if name in limits:
            low,high = limits[name]
            try:
                value = int(value)
            except ValueError:
                value = low-1
            if not low <= value <= high:
                raise ValueError(f"{name.replace('_',' ').capitalize()} must be an integer from {low} to {high}.")
        return value

    def adjust_layer(self, name, delta):
        key = self.selected()
        if not key:
            return
        if str(self.fields[name].cget("state")) == "disabled":
            self.app.status.set(f"{name.replace('_',' ').capitalize()} is unavailable for this layer.")
            return
        layer = self.model.layers[key]
        current = (layer_assets.scale_at(layer.scale, layer.scale_keys, self.position) if name == "scale"
                   else getattr(layer, name))
        value = current + delta
        try:
            self.values[name].set(self.layer_value(name, value))
        except ValueError as exc:
            self.app.status.set(str(exc))
            return
        self.commit_field(name)

    def apply_layer(self):
        key = self.selected()
        if key:
            values = {name: var.get() for name, var in self.values.items()}
            values = {name: self.layer_value(name, value) for name,value in values.items()}
            self.replace_layer(key, replace(self.model.layers[key], **values))

    def remove_layer(self):
        keys = self.selected_layers()
        if not keys and self.selected_group():
            self.ungroup_selected()  # removing a group keeps its layers
            self.app.status.set("Group dissolved. Its layers were kept.")
            return
        if keys:
            self.update_model(replace(self.model, layers={name: layer for name, layer in self.model.layers.items()
                                                         if name not in keys}))

    def move_layer(self, step):
        key = self.selected()
        if not key:
            return
        names = list(self.model.layers)
        source = names.index(key)
        target = source + step
        if 0 <= target < len(names):
            names[source], names[target] = names[target], names[source]
            self.update_model(replace(self.model, layers={name: self.model.layers[name] for name in names}), key)

    def chosen_role(self):
        """The role picked in the animation box, at the facing shown in the facing box."""
        index = self.point_role.current()
        if index < 0:
            return None
        facing = self.facing_field.get().removesuffix("°")
        role = layer_assets.role_for_choice(self.role_choices[index][1], int(facing) if facing.isdigit() else None)
        active = self.active_waypoint()
        return self.as_faced(active[1], active[2], role) if active else role

    def put_waypoint(self, key, point):
        layer = self.model.layers[key]
        values = {item.time: item for item in layer.points}
        # A role without a side, such as hidden, remembers the one the layer had, also when it takes the place of that waypoint.
        point = replace(point, facing=layer_assets.kept_facing(layer.points, point.time, self.active_options)
                        if facing_of(point.role, {value for _, value in self.active_options}.__contains__) is None else None)
        values[point.time] = point
        self.replace_layer(key, replace(layer, points=[values[t] for t in sorted(values)]))

    def set_waypoint(self):
        self.end_preview()
        key = self.selected()
        if key:
            time_ms, x, y = (int(var.get()) for var in self.point_fields)
            role = self.chosen_role()
            if role is None:
                raise ValueError("Choose an animation or object state")
            prior = next((p for p in self.model.layers[key].points if p.time == time_ms), None)
            self.put_waypoint(key, Waypoint(time_ms, (x, y), role,
                                           jump=bool(prior and prior.jump), facing_override=bool(prior and prior.facing_override)))
            self.points.selection_set(str(time_ms))
            self.points.see(str(time_ms))
            self.seek(time_ms)

    def use_playhead(self):
        self.end_preview()
        key = self.selected()
        if key:
            layer = self.model.layers[key]
            active = next(point for point in reversed(layer.points) if point.time <= self.position)
            self.load_waypoint(Waypoint(self.position, self.scene.motion[key].at(self.position), active.role))

    def remove_waypoint(self):
        key = self.selected()
        selection = self.points.selection()
        if key and selection:
            time_ms = int(selection[0])
            if time_ms == 0:
                raise ValueError("The initial waypoint at 0 ms is required")
            layer = self.model.layers[key]
            self.replace_layer(key, replace(layer, points=[p for p in layer.points if p.time != time_ms]))

    def patrol(self):
        key = self.selected()
        if not key:
            return
        layer = self.model.layers[key]
        if len(layer.points) < 2:
            raise ValueError("Set a destination waypoint before creating a patrol return")
        initial, last = layer.points[0], layer.points[-1]
        if last.position == initial.position:
            raise ValueError("This path already returns to its starting position")
        previous = next(p for p in reversed(layer.points[:-1]) if p.position != last.position)
        travel_time = next(p.time for p in layer.points if p.time > previous.time) - previous.time
        return_time = last.time + travel_time
        if return_time > self.model.duration:
            raise ValueError(f"Increase the scene duration to at least {return_time} ms for the return")
        role = self.chosen_role() or previous.role
        points = [*layer.points[:-1], replace(last, role=role),
                  Waypoint(return_time, initial.position, last.role if last.role != role else initial.role)]
        self.replace_layer(key, replace(layer, points=points))

    def change_duration(self):
        if self.model:
            duration = int(self.duration_value.get())
            if not 1 <= duration <= 600_000:
                raise ValueError("Scene duration must be between 1 and 600,000 ms")
            self.update_model(replace(self.model, duration=duration))

    def apply_camera(self):
        if self.model:
            width, x = int(self.camera_width.get()), int(self.camera_x.get())
            points = {**self.model.camera_points, self.position: (x, 0)}
            self.update_model(replace(self.model, viewport_width=width, camera_points=points))

    def reset_camera(self):
        if self.model:
            base = self.model.base
            self.update_model(replace(self.model, viewport_width=base.size[0], camera_points={0: base.camera}))
            self.camera_x.set(str(base.camera[0]))

    def open_loop(self):
        if self.scene:
            if self.inspector is not None and self.inspector.winfo_exists():
                self.inspector.lift()
                self.inspector.refresh()
            else:
                self.inspector = LoopInspector(self)

    def close_camera_path(self):
        if self.model:
            region = self.loop_region
            points = dict(self.model.camera_points)
            points[region.start] = self.scene.camera_at(region.start)
            points[region.end] = points[region.start]
            self.update_model(replace(self.model, camera_points=points))

    def path_tools(self):
        key = self.selected()
        if not key:
            raise ValueError("Select a layer to author its loop path")
        layer = self.model.layers[key]
        region = self.loop_region
        start = self.scene.motion[key].at(region.start)
        role = next(point.role for point in reversed(layer.points) if point.time <= region.start)
        dialog = tk.Toplevel(self)
        dialog.title(f"Loop path · {layer.name}")
        dialog.transient(self.winfo_toplevel())
        panel = ttk.Frame(dialog, padding=12)
        panel.pack(fill="both", expand=True)
        left, _ = self.scene.camera_at(region.start)
        width, height = self.scene.size
        entries = {}
        fields = (("Left", min(left, start[0])), ("Top", max(0, min(height - 1, start[1] - 20))),
                  ("Right", max(left + width - 1, start[0])),
                  ("Bottom", max(start[1], min(height - 1, start[1] + 20))),
                  ("Stops", 4), ("Seed", 1), ("Off-screen left X", left - width),
                  ("Off-screen right X", left + width * 2))
        for index, (label, default) in enumerate(fields):
            var = entries[label] = tk.StringVar(value=str(default))
            ttk.Label(panel, text=label).grid(row=index // 2, column=index % 2 * 2, sticky="w", padx=4)
            ttk.Entry(panel, width=7, textvariable=var).grid(row=index // 2, column=index % 2 * 2 + 1, padx=4, pady=3)

        def apply(mode):
            # Capture the selected layer and region when opening the path controls.
            if self.model.layers.get(key) is not layer or self.loop_region != region:
                raise ValueError("The layer or loop region changed. Reopen Loop path tools.")
            get = lambda key: int(entries[key].get())
            if mode == "Close path":
                points = self.scene.motion[key]
                before = [p for p in layer.points if region.start < p.time < region.end]
                path = [Waypoint(region.start, points.at(region.start), role), *before,
                        Waypoint(region.end, points.at(region.start), role)]
            elif mode == "Seeded wander":
                bounds = tuple(get(name) for name in ("Left", "Top", "Right", "Bottom"))
                path = seeded_route(start, role, region.start, region.end, bounds, get("Stops"), get("Seed"))
            else:
                path = circulation_route(start, role, region, get("Off-screen left X"), get("Off-screen right X"))
            prefix = [p for p in layer.points if p.time < region.start]
            suffix = [p for p in layer.points if p.time > region.end]
            self.replace_layer(key, replace(layer, points=[*prefix, *path, *suffix]))
            dialog.destroy()

        for i, mode in enumerate(("Close path", "Seeded wander", "Off-screen circulation")):
            ttk.Button(panel, text=mode, command=lambda mode=mode: apply(mode)).grid(row=4, column=i, padx=4, pady=(8, 0))

    def view_size(self):
        return self.canvas.winfo_width(), self.canvas.winfo_height()

    def room_point(self, x, y, *, clip=True):
        if self.scene:
            return self.view.point((x, y), self.view_size(), self.scene.size,
                                   self.scene.camera_at(self.position), clip=clip)
        return None

    def fit_view(self):
        self.view = CanvasView()
        self.render()

    def actual_view(self):
        self.view = CanvasView(1)
        self.render()

    def change_zoom(self, direction, xy=None):
        if self.scene:
            size = self.view_size()
            xy = xy or (size[0] / 2, size[1] / 2)
            _, _, width, _ = self.view.rect(size, self.scene.size)
            current = width / self.scene.size[0]
            levels = (.25, .5, 1, 2, 3, 4, 6, 8)
            target = next((z for z in (levels if direction > 0 else reversed(levels))
                           if (z-current)*direction > .01), current)
            self.view.zoom_at(target, xy, size, self.scene.size)
            self.render()
        return "break"

    def hold_space(self, value):
        self.space_down = value
        return "break"

    def start_pan(self, event):
        self.canvas.focus_set()
        self.pan_origin = (event.x, event.y, self.view.pan)
        return "break"

    def pan(self, event):
        if self.pan_origin:
            x, y, (px, py) = self.pan_origin
            self.view.pan = (px + event.x-x, py + event.y-y)
            self.render()
        return "break"

    def end_pan(self, event=None):
        self.pan_origin = None
        return "break"

    def hit_layers(self, x, y):
        point = self.room_point(x, y)
        if point is None:
            return []
        camera_x, camera_y = self.scene.camera_at(self.position)
        x, y = point[0] - camera_x, point[1] - camera_y
        return [(key, sprite, (sx, sy)) for key, sprite, (sx, sy), _ in
                reversed(list(self.scene.drawables_at(self.position)))
                if key in self.model.layers and not self.layer_locked(self.model.layers[key])
                and 0 <= x-sx < sprite.width and 0 <= y-sy < sprite.height and sprite.getpixel((x-sx,y-sy))[3]]

    def select_layer(self, key):
        self.layers.selection_set(key)
        self.layers.see(key)
        self.populate_layer()
        self.draw_selection()

    def layer_menu(self, event):
        self.canvas.focus_set()
        self.stop()
        hits = self.hit_layers(event.x, event.y)
        if not hits:
            key = self.selected()
            position = self.room_point(event.x, event.y)
            if key and position and not self.layer_locked(self.model.layers[key]):
                menu = tk.Menu(self.canvas, tearoff=False)
                def waypoint():
                    anchor = self.scene.motion[key].at(self.position)
                    self.move_at_playhead(key, position[0]-anchor[0], position[1]-anchor[1])
                menu.add_command(label="Set waypoint here at playhead", command=waypoint)
                try:
                    menu.tk_popup(event.x_root, event.y_root)
                finally:
                    menu.grab_release()
            return
        key = hits[0][0]
        self.select_layer(key)
        menu = tk.Menu(self.canvas, tearoff=False)
        if len(hits) > 1:
            under = tk.Menu(menu, tearoff=False)
            for other, _, _ in hits:
                under.add_command(label=self.model.layers[other].name, command=lambda k=other: self.select_layer(k))
            menu.add_cascade(label="Select layer", menu=under)
        for label, action in (("Rename…", self.rename_layer), ("Duplicate", self.duplicate_layer),
                              ("Hide", lambda: self.toggle_layer_property("visible")),
                              ("Lock", lambda: self.toggle_layer_property("locked")),
                              ("Bring forward", lambda: self.move_layer(1)),
                              ("Send backward", lambda: self.move_layer(-1)), ("Remove", self.remove_layer)):
            menu.add_command(label=label, command=action)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def rename_layer(self):
        key = self.selected()
        if not key and self.selected_group():
            return self.rename_group()
        if key:
            layer = self.model.layers[key]
            name = simpledialog.askstring("Rename layer", "Layer name", initialvalue=layer.name, parent=self)
            if name and name.strip():
                self.replace_layer(key, replace(layer, name=name.strip()))

    def duplicate_layer(self):
        key = self.selected()
        if key:
            layer = self.model.layers[key]
            self.serial += 1
            copy = f"layer-{self.serial}"
            other = replace(layer, name=f"{layer.name} copy", locked=False, points=list(layer.points))
            self.update_model(replace(self.model, layers=dict(self.model.layers, **{copy: other})), copy)

    def toggle_layer_property(self, name):
        key = self.selected()
        if key:
            layer = self.model.layers[key]
            self.values[name].set(not getattr(layer, name))
            self.commit_field(name)

    def start_layer_drag(self, event):
        self.canvas.focus_set()
        if self.space_down:
            return self.start_pan(event)
        self.stop()
        hits = self.hit_layers(event.x, event.y)
        if hits:
            key, sprite, position = hits[0]
            self.select_layer(key)
            self.drag_layer = (key, self.room_point(event.x, event.y), event.x, event.y)
            anchor = self.scene.motion[key].at(self.position)
            camera = self.scene.camera_at(self.position)
            self.drag_sprite = sprite, tuple(p+c-a for p,c,a in zip(position,camera,anchor))
        else:
            self.deselect()
        return None

    def preview_asset_drag(self, event):
        if self.drag_asset not in self.palette:
            return
        point = self.room_point(event.x_root - self.canvas.winfo_rootx(), event.y_root - self.canvas.winfo_rooty())
        if point:
            if self.drag_sprite is None:
                photo = self.thumbnail_images.get(self.drag_asset)
                if photo:
                    self.drag_sprite = (photo, (0, 0))
            self.draw_drag(point)
        else:
            self.clear_drag()

    def move_drag_outline(self, event):
        if self.pan_origin:
            return self.pan(event)
        if self.drag_layer:
            point = self.room_point(event.x, event.y, clip=False)
            key, start, _, _ = self.drag_layer
            anchor = self.scene.motion[key].at(self.position)
            self.draw_drag(tuple(a+b-c for a,b,c in zip(anchor,point,start)))
        return None

    def draw_drag(self, point):
        self.canvas.delete("drag-guide")
        camera = self.scene.camera_at(self.position)
        x, y = self.view.screen(point, self.view_size(), self.scene.size, camera)
        self.placement.set(f"X {point[0]} · Y {point[1]}")
        if self.drag_sprite:
            sprite, offset = self.drag_sprite
            dx, dy = self.view.screen((point[0]+offset[0], point[1]+offset[1]), self.view_size(), self.scene.size, camera)
            if isinstance(sprite, Image.Image):
                scale = self.preview_rect[2] / self.scene.size[0]
                size = tuple(max(1, round(n*scale)) for n in sprite.size)
                preview = sprite.resize(size, Image.Resampling.NEAREST)
                preview.putalpha(preview.getchannel("A").point(lambda a: a*3//5))
                self.drag_photo = ImageTk.PhotoImage(preview, master=self)
            else:
                self.drag_photo = sprite
            self.canvas.create_image(dx, dy, image=self.drag_photo, anchor="nw", tags="drag-guide")
            self.canvas.create_rectangle(dx,dy,dx+self.drag_photo.width(),dy+self.drag_photo.height(),
                                         outline="#e8b178", dash=(3,2), tags="drag-guide")
        self.canvas.create_line(x-5,y,x+5,y,fill="#e8b178",tags="drag-guide")
        self.canvas.create_line(x,y-5,x,y+5,fill="#e8b178",tags="drag-guide")

    def clear_drag(self):
        self.canvas.delete("drag-guide")
        self.placement.set("")

    def deselect(self):
        selection = self.layers.selection()
        if selection:
            self.layers.selection_remove(*selection)
        self.populate_layer()
        self.draw_selection()

    def escape(self):
        if self.pan_origin is not None or self.drag_layer is not None or self.drag_asset is not None:
            return self.cancel_gesture()
        self.deselect()
        return "break"

    def cancel_gesture(self):
        if self.pan_origin:
            self.view.pan = self.pan_origin[2]
            self.pan_origin = None
            self.render()
        self.drag_layer = self.drag_asset = self.drag_sprite = None
        self.clear_drag()
        return "break"

    def move_at_playhead(self, key, dx, dy):
        layer = self.model.layers[key]
        if self.layer_locked(layer):
            return
        current = self.scene.motion[key].at(self.position)
        active = next(p for p in reversed(layer.points) if p.time <= self.position)
        self.put_waypoint(key, Waypoint(self.position, (current[0]+dx,current[1]+dy), active.role,
                                       jump=active.time == self.position and active.jump))

    def drop_layer(self, event):
        if self.pan_origin:
            return self.end_pan()
        drag, self.drag_layer = self.drag_layer, None
        self.clear_drag()
        if drag and abs(drag[2]-event.x) + abs(drag[3]-event.y) >= 3:
            point = self.room_point(event.x, event.y, clip=False)
            self.move_at_playhead(drag[0], point[0]-drag[1][0], point[1]-drag[1][1])
        return None

    def draw_selection(self):
        self.canvas.delete("selection")
        key = self.selected()
        if not self.scene or not key:
            return
        camera = self.scene.camera_at(self.position)
        def screen(point):
            return self.view.screen(point, self.view_size(), self.scene.size, camera)
        points = self.model.layers[key].points
        for start,end in zip(points,points[1:]):
            if start.position == end.position:
                x, y = screen(start.position)
                self.canvas.create_oval(x-6,y-6,x+6,y+6,outline="#cca27c",tags="selection")
            else:
                self.canvas.create_line(*screen(start.position),*screen(end.position),fill="#cca27c",
                                        dash=(3,2) if end.jump else (),tags="selection")
        for point in points:
            x,y = screen(point.position)
            self.canvas.create_oval(x-2,y-2,x+2,y+2,fill="#e8b178",outline="",tags="selection")
        for name,sprite,(x,y),_ in self.scene.drawables_at(self.position):
            if name == key:
                x += camera[0]; y += camera[1]
                self.canvas.create_rectangle(*screen((x,y)),*screen((x+sprite.width,y+sprite.height)),
                                             outline="#e8b178",tags="selection")
                break
        x,y=screen(self.scene.motion[key].at(self.position))
        self.canvas.create_line(x-5,y,x+5,y,fill="#ffd2a3",tags="selection")
        self.canvas.create_line(x,y-5,x,y+5,fill="#ffd2a3",tags="selection")

    def seek(self, value):
        if self.scene:
            self.position = max(0, min(int(float(value)), self.scene.duration_ms - 1))
            self.scrubber_position.set(self.position)
            self.render()
            if not self.playing:
                self.refresh_facing()
                self.follow_button.configure(state="normal" if self.follow_up() else "disabled")
                self.refresh_size_field()

    def refresh_size_field(self):
        key = self.selected() if self.model else None
        if key and "scale" in self.values:
            layer = self.model.layers[key]
            self.values["scale"].set(layer_assets.scale_at(layer.scale, layer.scale_keys, self.position))

    def render(self):
        if not self.scene:
            return
        changed = (getattr(self, "_display_scene", None) is not self.scene
                   or getattr(self, "_display_time", None) != self.position)
        if changed:
            self.preview_frame = self.scene.frame_at(self.position)
            self._display_scene, self._display_time = self.scene, self.position
        frame = self.preview_frame
        ox, oy, width, height = self.view.rect(self.view_size(), frame.size)
        size = width, height
        self.preview_rect = (ox, oy, *size)
        self.zoom_note.set(f"{width / frame.width:.0%}" + (" · Fit" if self.view.zoom is None else ""))
        if self.photo and (self.photo.width(), self.photo.height()) == size:
            if changed:
                self.photo.paste(frame.resize(size, Image.Resampling.NEAREST))
        else:
            self.photo = ImageTk.PhotoImage(frame.resize(size, Image.Resampling.NEAREST), master=self)
            self.canvas.itemconfigure(self.canvas_image, image=self.photo)
        self.canvas.coords(self.canvas_image, ox, oy)
        self.clock.set(f"{self.position / 1000:.2f} / {self.scene.duration_ms / 1000:.2f} s")
        self.draw_tracks()
        self.draw_selection()

    def toggle_play(self):
        if self.preview_span:           # Play means the scene, not the preview that is still running
            self.end_preview()
        if self.playing:
            self.stop()
        elif self.scene:
            if self.loop_enabled.get() and self.position >= self.loop_region.end:
                self.seek(self.loop_region.start)
            elif not self.loop_enabled.get() and self.position >= self.scene.duration_ms - 1:
                self.seek(0)
            self.playing = True
            self.play_start = time.monotonic() - self.position / 1000
            self.play_button.configure(text="Pause")

    def stop(self):
        audio_tracks.stop_audio(self)
        self.playing = False
        self.play_button.configure(text="Play")
        span, self.preview_span = self.preview_span, None
        if span:
            self.seek(span[0])

    def tick(self):
        if self.playing:
            try:
                elapsed = (time.monotonic() - self.play_start) * 1000
                if self.preview_span:
                    if elapsed >= self.preview_span[1]:
                        self.stop()
                    else:
                        self.seek(elapsed)
                elif self.loop_enabled.get():
                    self.seek(self.loop_region.wrap(elapsed))
                elif elapsed >= self.scene.duration_ms:
                    self.seek(self.scene.duration_ms - 1)
                    self.stop()
                else:
                    self.seek(elapsed)
            except Exception as exc:
                self.stop()
                self.app.report_error("Play composed scene", exc)


def load_room(library, asset, role, mask_role):
    path = library.media_path(asset, role)
    if path.suffix.lower() == ".zip":
        base = load_scene(path)
    else:
        image = read_image(path)
        base = Scene(image, (0, 0), image.size, 8000, ())
    return base, load_room_mask(library, asset, base, mask_role)


def load_room_mask(library, asset, base, mask_role):
    if base.room_depth_mask is not None:
        return base.room_depth_mask
    mask = None
    record = library.query(asset.game, asset.edition, key=asset.key)[0][1]
    if mask_role and any(ref["role"] == mask_role for ref in record.get("media", [])):
        mask = read_image(library.media_path(asset, mask_role)).convert("L")
        if mask.size != base.background.size or any(mask.histogram()[1:255]):
            raise ValueError("Room depth mask must match the background and have binary alpha")
    return mask
