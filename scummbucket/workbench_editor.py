"""Interactive room, layer and waypoint editing for the Windows Workbench."""

from dataclasses import replace
import time
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from .compiled_scene import Scene, load_scene
from .workbench_assets import DIRECTION, media_options
from .workbench_composition import (
    Composition, Layer, Waypoint, circulation_route, read_image, seeded_route, still_sequence,
)
from .workbench_loop_ui import LoopInspector
from .workbench_loops import LoopRegion


class SceneEditor(ttk.Frame):
    def __init__(self, parent, workbench):
        super().__init__(parent, padding=8)
        self.app = workbench
        self.model = self.scene = None
        self.catalogue_path = None
        self.source_library = None
        self.loop_region = None
        self.inspector = None
        self.records = {}
        self.sequences = {}
        self.playing = False
        self.position = 0
        self.serial = 0
        self.drag_layer = None
        self.drag_asset = None
        self.overlay = None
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
        ttk.Checkbutton(tools, text="Repeat", variable=self.loop_enabled, command=self.draw_tracks).pack(side="left", padx=4)
        ttk.Button(tools, text="Loop Inspector…", command=self.open_loop).pack(side="left", padx=4)

        panes = ttk.Panedwindow(self, orient="horizontal")
        panes.pack(fill="both", expand=True)
        sidebar = ttk.Frame(panes, width=236)
        stage = ttk.Frame(panes, width=630)
        props = ttk.Frame(panes, width=294)
        panes.add(sidebar, weight=1)
        panes.add(stage, weight=5)
        panes.add(props, weight=1)

        ttk.Label(sidebar, text="Layers").pack(anchor="w")
        self.layers = ttk.Treeview(sidebar, show="tree", height=5, selectmode="browse")
        self.layers.pack(fill="both", expand=True)
        self.layers.bind("<<TreeviewSelect>>", self.populate_layer)
        layer_buttons = ttk.Frame(sidebar)
        layer_buttons.pack(fill="x", pady=4)
        for text, action in (("Remove", self.remove_layer), ("Up", lambda: self.move_layer(-1)),
                             ("Down", lambda: self.move_layer(1))):
            ttk.Button(layer_buttons, text=text, command=action).pack(side="left")
        ttk.Label(sidebar, text="Room library").pack(anchor="w", pady=(10, 0))
        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *_: self.filter_assets())
        ttk.Entry(sidebar, textvariable=self.search).pack(fill="x", pady=3)
        self.assets = ttk.Treeview(sidebar, show="tree", height=5, selectmode="browse")
        scroll = ttk.Scrollbar(sidebar, command=self.assets.yview)
        self.assets.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.assets.pack(fill="both", expand=True)
        self.assets.bind("<ButtonPress-1>", self.start_asset_drag)
        self.assets.bind("<ButtonRelease-1>", self.drop_asset)
        self.assets.bind("<Double-1>", self.add_clicked_asset)
        self.assets.bind("<Return>", self.add_selected_asset)

        self.canvas = tk.Canvas(stage, bg="#111217", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=8)
        self.canvas_image = self.canvas.create_image(0, 0, anchor="nw")
        self.canvas.bind("<Configure>", lambda _: self.render())
        self.canvas.bind("<ButtonPress-1>", self.start_layer_drag)
        self.canvas.bind("<ButtonRelease-1>", self.drop_layer)
        self.canvas.bind("<B1-Motion>", self.move_drag_outline)
        self.clock = tk.StringVar()
        ttk.Label(stage, textvariable=self.clock, foreground="#b9b5af").pack(anchor="w", padx=8)
        self.scrubber_position = tk.DoubleVar()
        self.scrubber = ttk.Scale(stage, variable=self.scrubber_position, from_=0, to=1,
                                  command=self.seek)
        self.scrubber.pack(fill="x", padx=8)

        ttk.Label(props, text="Layer properties", font=("Segoe UI Semibold", 13)).pack(anchor="w")
        settings = ttk.Frame(props)
        settings.pack(fill="x")
        self.values = {}
        for row, (label, key) in enumerate((("Name", "name"), ("Scale (%)", "scale"), ("Depth", "depth"), ("Phase (ms)", "phase_ms"))):
            ttk.Label(settings, text=label).grid(row=row, column=0, sticky="w", pady=2)
            value = self.values[key] = tk.StringVar()
            ttk.Entry(settings, textvariable=value, width=12).grid(row=row, column=1, sticky="ew", padx=4)
        settings.columnconfigure(1, weight=1)
        for label, key in (("Visible", "visible"), ("Use room depth mask", "occlude"),
                           ("Face travel direction", "auto_face")):
            value = self.values[key] = tk.BooleanVar()
            ttk.Checkbutton(props, text=label, variable=value).pack(anchor="w")
        ttk.Button(props, text="Apply layer", command=self.apply_layer).pack(anchor="w", pady=4)

        ttk.Label(props, text="Camera", font=("Segoe UI Semibold", 13)).pack(anchor="w", pady=(10, 0))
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

        timeline = ttk.Frame(self)
        timeline.pack(before=panes, side="bottom", fill="x", pady=(8, 0))
        ttk.Label(timeline, text="Timeline", font=("Segoe UI Semibold", 12)).pack(anchor="w")
        columns = ("time", "x", "y", "animation")
        tracks = ttk.Frame(timeline)
        tracks.pack(fill="x")
        self.track_canvas = tk.Canvas(tracks, height=132, bg="#24252b", highlightthickness=0, width=420)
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
        self.point_role = ttk.Combobox(buttons, state="readonly", width=27)
        self.point_role.pack(side="left", padx=4)
        for label, action in (("Set waypoint", self.set_waypoint), ("Use playhead", self.use_playhead),
                              ("Remove waypoint", self.remove_waypoint), ("Patrol return", self.patrol)):
            ttk.Button(buttons, text=label, command=action).pack(side="left", padx=(0, 4))

    def start_room(self, asset, base, mask, source_library, catalogue_path):
        self.stop()
        if self.inspector and self.inspector.winfo_exists():
            self.inspector.close()
        self.loop_region = LoopRegion(0, base.duration_ms)
        self.loop_enabled.set(True)
        self.source_library = source_library
        self.catalogue_path = catalogue_path
        self.records = dict(source_library.query(asset.game, asset.edition))
        self.sequences.clear()
        self.serial = 0
        self.position = 0
        self.title_line.configure(text=f"{asset.key} · {base.background.width} × {base.background.height}")
        model = Composition(asset, base, base.duration_ms, mask,
                            camera_points={0: base.camera}, viewport_width=base.size[0])
        self.update_model(model)
        self.camera_x.set(str(base.camera[0]))
        self.search.set("")
        self.filter_assets()

    def filter_assets(self):
        self.assets.delete(*self.assets.get_children())
        self.palette = {}
        search = self.search.get().casefold().split()
        if self.model is None:
            return
        for asset, record in self.records.items():
            if record["kind"] not in {"costume", "object"}:
                continue
            name = self.app.preferences.annotation(asset).get("name") or record["semantics"].get("display_name") or asset.key
            if not all(term in f"{name} {asset.key}".casefold() for term in search):
                continue
            options = self.layer_options(asset)
            if options:
                self.palette[asset.key] = (asset, options[0][1])
                self.assets.insert("", "end", iid=asset.key, text=f"{name} · {asset.key}" if name != asset.key else name)

    def layer_options(self, asset):
        kind = self.records[asset]["kind"]
        return [(label, role) for label, role, suffix in media_options(self.records[asset])
                if (kind == "costume" and DIRECTION.fullmatch(role)) or
                (kind == "object" and suffix == ".png" and role.startswith("im") and "_zp" not in role)]

    def sequence_for(self, asset, role):
        key = asset, role
        if key not in self.sequences:
            path = self.source_library.media_path(asset, role)
            if DIRECTION.fullmatch(role):
                preview = load_scene(path)
                if len(preview.entities) != 1 or len(preview.entities[0][2]) != 1:
                    raise ValueError(f"{asset.key} / {role} needs a standalone costume package")
                sequence = preview.entities[0][2][0][1]
            else:
                sequence = still_sequence(read_image(path))
            self.sequences[key] = sequence
        return self.sequences[key]

    def has_role(self, asset, role):
        return any(media["role"] == role for media in self.records[asset].get("media", []))

    def add_layer(self, asset, role, position=None):
        if self.model is None or (asset.game, asset.edition) != (self.model.asset.game, self.model.asset.edition):
            raise ValueError("Start with a room from the same game and edition")
        if role not in {option for _, option in self.layer_options(asset)}:
            raise ValueError("Choose a standalone costume animation or object image state")
        if position is None:
            x, y = self.scene.camera_at(self.position)
            width, height = self.scene.size
            position = (x + width // 2, y + height * 3 // 4)
        record = self.records[asset]
        name = self.app.preferences.annotation(asset).get("name") or record["semantics"].get("display_name") or asset.key
        self.serial += 1
        key = f"layer-{self.serial}"
        layers = dict(self.model.layers, **{key: Layer(name, asset, [Waypoint(0, position, role)])})
        self.update_model(replace(self.model, layers=layers), key)

    def start_asset_drag(self, event):
        self.drag_asset = self.assets.identify_row(event.y)

    def drop_asset(self, event):
        asset, self.drag_asset = self.drag_asset, None
        if asset in self.palette:
            point = self.room_point(event.x_root - self.canvas.winfo_rootx(),
                                    event.y_root - self.canvas.winfo_rooty())
            if point:
                self.add_layer(*self.palette[asset], point)

    def add_clicked_asset(self, event):
        self.drag_asset = None
        key = self.assets.identify_row(event.y)
        if key in self.palette:
            self.add_layer(*self.palette[key])
        return "break"

    def add_selected_asset(self, event=None):
        selection = self.assets.selection()
        if selection:
            self.add_layer(*self.palette[selection[0]])

    def selected(self):
        if self.model is None:
            return None
        selection = self.layers.selection()
        return selection[0] if selection and selection[0] in self.model.layers else None

    def update_model(self, model, select=None):
        compiled = model.compile(self.sequence_for, self.has_role)
        self.stop()
        key = select or self.selected()
        changed_room = self.model is None or model.asset != self.model.asset
        if self.loop_region is None or (self.scene and self.loop_region == LoopRegion(0, self.scene.duration_ms)):
            self.loop_region = LoopRegion(0, compiled.duration_ms)
        elif self.loop_region.end > compiled.duration_ms:
            end = compiled.duration_ms
            self.loop_region = LoopRegion(min(self.loop_region.start, end - 1), end)
        self.model, self.scene = model, compiled
        self.position = min(self.position, compiled.duration_ms - 1)
        self.duration_value.set(str(model.duration))
        self.camera_width.set(str(compiled.size[0]))
        if changed_room:
            self.camera_x.set(str(compiled.camera_at(0)[0]))
        self.play_button.configure(state="normal")
        self.scrubber.configure(to=max(1, compiled.duration_ms - 1))
        self.layers.delete(*self.layers.get_children())
        for name, layer in model.layers.items():
            self.layers.insert("", "end", iid=name, text=layer.name if layer.visible else f"{layer.name} (hidden)")
        if key in model.layers:
            self.layers.selection_set(key)
            self.layers.see(key)
        self.populate_layer()
        self.seek(self.position)

    def populate_layer(self, event=None):
        key = self.selected()
        self.points.delete(*self.points.get_children())
        if not key:
            for var in self.values.values():
                var.set(False if isinstance(var, tk.BooleanVar) else "")
            for var in self.point_fields:
                var.set("")
            self.point_role.configure(values=())
            self.point_role.set("")
            return
        layer = self.model.layers[key]
        for name, var in self.values.items():
            var.set(getattr(layer, name))
        self.active_options = self.layer_options(layer.asset)
        labels = {role: label for label, role in self.active_options}
        self.point_role.configure(values=tuple(label for label, _ in self.active_options))
        for point in layer.points:
            self.points.insert("", "end", iid=str(point.time),
                               values=(point.time, *point.position, labels[point.role]))
        point = next((p for p in reversed(layer.points) if p.time <= self.position), layer.points[0])
        self.load_waypoint(point)

    def load_waypoint(self, point):
        for var, value in zip(self.point_fields, (point.time, *point.position)):
            var.set(str(value))
        self.point_role.current(next(i for i, (_, role) in enumerate(self.active_options) if role == point.role))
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
        if self.loop_enabled.get():
            for time_ms in (self.loop_region.start, self.loop_region.end):
                x = min(end, start + (end - start) * time_ms / duration)
                canvas.create_line(x, 3, x, 111, fill="#e8b178", dash=(2, 3))
        marker = start + (end - start) * self.position / duration
        canvas.create_line(marker, 3, marker, 112, fill="#f3efe8")
        canvas.create_text(start, 122, anchor="w", fill="#b9b5af", text="0 s")
        canvas.create_text(end, 122, anchor="e", fill="#b9b5af", text=f"{self.scene.duration_ms / 1000:g} s")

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

    def apply_layer(self):
        key = self.selected()
        if key:
            values = {name: var.get() for name, var in self.values.items()}
            values.update(scale=int(values["scale"]), depth=int(values["depth"]), phase_ms=int(values["phase_ms"]))
            if not values["name"].strip() or not 1 <= values["scale"] <= 400:
                raise ValueError("Enter a layer name and a scale between 1% and 400%")
            self.replace_layer(key, replace(self.model.layers[key], **values))

    def remove_layer(self):
        key = self.selected()
        if key:
            self.update_model(replace(self.model, layers={name: layer for name, layer in self.model.layers.items()
                                                         if name != key}))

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

    def put_waypoint(self, key, point):
        layer = self.model.layers[key]
        values = {item.time: item for item in layer.points}
        values[point.time] = point
        self.replace_layer(key, replace(layer, points=[values[t] for t in sorted(values)]))

    def set_waypoint(self):
        key = self.selected()
        if key:
            time_ms, x, y = (int(var.get()) for var in self.point_fields)
            index = self.point_role.current()
            if index < 0:
                raise ValueError("Choose an animation or object state")
            prior = next((p for p in self.model.layers[key].points if p.time == time_ms), None)
            self.put_waypoint(key, Waypoint(time_ms, (x, y), self.active_options[index][1],
                                           jump=bool(prior and prior.jump)))
            self.points.selection_set(str(time_ms))
            self.points.see(str(time_ms))
            self.seek(time_ms)

    def use_playhead(self):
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
        index = self.point_role.current()
        role = self.active_options[index][1] if index >= 0 else previous.role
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

    def room_point(self, x, y):
        if not self.scene:
            return None
        origin_x, origin_y, width, height = self.preview_rect
        if not (origin_x <= x < origin_x + width and origin_y <= y < origin_y + height):
            return None
        camera_x, camera_y = self.scene.camera_at(self.position)
        return (camera_x + (x - origin_x) * self.scene.size[0] // width,
                camera_y + (y - origin_y) * self.scene.size[1] // height)

    def start_layer_drag(self, event):
        if not self.scene or not self.room_point(event.x, event.y):
            return
        self.stop()
        ox, oy, width, height = self.preview_rect
        x = (event.x - ox) * self.scene.size[0] // width
        y = (event.y - oy) * self.scene.size[1] // height
        for key, sprite, (sx, sy), _ in reversed(list(self.scene.drawables_at(self.position))):
            if key not in self.model.layers or not (0 <= x-sx < sprite.width and 0 <= y-sy < sprite.height):
                continue
            if sprite.getpixel((x-sx, y-sy))[3]:
                self.layers.selection_set(key)
                self.populate_layer()
                self.drag_layer = (key, self.room_point(event.x, event.y), event.x, event.y)
                break

    def move_drag_outline(self, event):
        if self.drag_layer:
            self.canvas.delete("drag-guide")
            self.canvas.create_oval(event.x-5, event.y-5, event.x+5, event.y+5,
                                    outline="#e8b178", width=2, tags="drag-guide")

    def drop_layer(self, event):
        drag, self.drag_layer = self.drag_layer, None
        self.canvas.delete("drag-guide")
        if not drag or abs(drag[2]-event.x) + abs(drag[3]-event.y) < 3:
            return
        point = self.room_point(event.x, event.y)
        if point:
            key, start, _, _ = drag
            current = self.scene.motion[key].at(self.position)
            layer = self.model.layers[key]
            active = next(p for p in reversed(layer.points) if p.time <= self.position)
            self.put_waypoint(key, Waypoint(self.position, tuple(a+b-c for a,b,c in zip(current, point, start)),
                                           active.role, jump=active.time == self.position and active.jump))

    def seek(self, value):
        if self.scene:
            self.position = max(0, min(int(float(value)), self.scene.duration_ms - 1))
            self.scrubber_position.set(self.position)
            self.render()

    def render(self):
        if not self.scene:
            return
        frame = self.scene.frame_at(self.position)
        self.preview_frame = frame
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        ratio = min(width / frame.width, height / frame.height)
        size = max(1, int(frame.width * ratio)), max(1, int(frame.height * ratio))
        ox, oy = (width - size[0]) // 2, (height - size[1]) // 2
        self.preview_rect = (ox, oy, *size)
        image = frame.resize(size, Image.Resampling.NEAREST)
        if self.photo and (self.photo.width(), self.photo.height()) == size:
            self.photo.paste(image)
        else:
            self.photo = ImageTk.PhotoImage(image, master=self)
            self.canvas.itemconfigure(self.canvas_image, image=self.photo)
        self.canvas.coords(self.canvas_image, ox, oy)
        self.clock.set(f"{self.position / 1000:.2f} / {self.scene.duration_ms / 1000:.2f} s")
        self.draw_tracks()

    def toggle_play(self):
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
        self.playing = False
        self.play_button.configure(text="Play")

    def tick(self):
        if self.playing:
            try:
                elapsed = (time.monotonic() - self.play_start) * 1000
                if self.loop_enabled.get():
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
    mask = None
    record = library.query(asset.game, asset.edition, key=asset.key)[0][1]
    if mask_role and any(ref["role"] == mask_role for ref in record.get("media", [])):
        mask = read_image(library.media_path(asset, mask_role)).convert("L")
        if mask.size != base.background.size or any(mask.histogram()[1:255]):
            raise ValueError("Room depth mask must match the background and have binary alpha")
    return mask
