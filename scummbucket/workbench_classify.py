"""Review and batch-edit local asset metadata with sampled thumbnails."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from PIL import Image, ImageTk

from .asset_library import AssetId
from .asset_media import digest_file, publish_file
from .asset_semantics import CLASSIFICATIONS, SCHEMA, parse_overlay
from .compiled_scene import load_scene
from .workbench_assets import (DIRECTION, UNKNOWN_KINDS, classification_status, identity_key,
                               matches, media_options, native_audio_tags, natural_key)
from .workbench_composition import read_image
from .workbench_playback import MODES, costume_playback
from .workbench_project import write_project
from .workbench_tooltips import tooltips

ANIMATION_TYPES = ("Walking", "Idle", "Talking", "Turning", "Interaction", "Reaction",
                   "One-shot action", "Static pose", "Other")
PAGE = 16


def fit_image(image, size):
    alpha = image.getchannel("A")
    box = alpha.getbbox()
    if not box:
        return None
    image = image.crop(box)
    ratio = min(size[0] / image.width, size[1] / image.height)
    return image.resize((max(1, round(image.width * ratio)), max(1, round(image.height * ratio))),
                        Image.Resampling.NEAREST)


def thumbnail_frame(library, asset, role, size, cache):
    path = library.media_path(asset, role)
    key = f"v1-{size}-{digest_file(path)}.png"
    cached = cache / key
    if cached.is_file():
        return read_image(cached)
    if path.suffix.lower() == ".zip":
        scene = load_scene(path)
        images = [scene.frame_at(scene.duration_ms * i // 8) for i in range(8)]
        frame = max(images, key=lambda image: -image.getchannel("A").histogram()[0])
    else:
        frame = read_image(path)
    image = fit_image(frame, (size, size))
    if image is not None:
        cache.mkdir(parents=True, exist_ok=True)
        payload = BytesIO()
        image.save(payload, format="PNG")
        publish_file(cached, BytesIO(payload.getvalue()), sha256(payload.getvalue()).hexdigest())
    return image


def suggestion(record):
    semantics = record["semantics"]
    if semantics["classification"] != "unclassified":
        return (f"{semantics['verification'].capitalize()} catalogue classification: "
                f"{semantics['classification'].replace('_',' ')}. "
                + " ".join(semantics.get("evidence", [])[:1]))
    if record["kind"] == "object":
        count = sum(suffix == ".png" and role.startswith("im") and "_zp" not in role
                    for _, role, suffix in media_options(record))
        return f"Object role unknown. {count} packaged image states; original usage is unverified."
    if record["kind"] == "sound":
        tags = ", ".join(tag.strip() for tag in sorted(native_audio_tags(record)))
        return (f"Audio role unknown. Native renditions: {tags or 'none listed'}. "
                "Open in Explore to inspect or audition available media.")
    return "Role unknown. Review the preview and evidence before assigning a classification."


class ClassificationReview(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.library = app.library
        self.catalogue = app.paths[app.game.get()]
        self.edition = app.editions[app.game.get()]
        self.records = dict(app.records)
        self.title(f"Review classifications · {app.game.get()}")
        self.geometry("990x710")
        self.configure(bg="#191a1e")
        self.page = 0
        self.selected = set()
        self.generation = 0
        self.photos = {}
        self.tiles = {}
        self.scope = tk.StringVar(value="Unknown costume roles")
        self.focus_asset = None
        self.thumb_size = tk.StringVar(value="80")
        self.search = tk.StringVar()
        self.page_note = tk.StringVar()
        self.summary = tk.StringVar()
        self.classification = tk.StringVar()
        self.tags, self.group, self.collection = (tk.StringVar() for _ in range(3))
        self.animation_name, self.animation_type = tk.StringVar(), tk.StringVar()
        self.build()
        self.refresh()
        self.protocol("WM_DELETE_WINDOW", self.close)

    def build(self):
        bar = ttk.Frame(self, padding=8)
        bar.pack(fill="x")
        scope = ttk.Combobox(bar, textvariable=self.scope, state="readonly", width=25,
                             values=(*UNKNOWN_KINDS, "Classified, identity unknown", "Unclassified", "All assets"))
        scope.pack(side="left")
        scope.bind("<<ComboboxSelected>>", lambda _: self.reset_page())
        search = ttk.Entry(bar, textvariable=self.search, width=20)
        search.pack(side="left", padx=5)
        search.bind("<Return>", lambda _: self.reset_page())
        size = ttk.Combobox(bar, values=("48","80","112"), textvariable=self.thumb_size, state="readonly", width=5)
        size.pack(side="left", padx=4)
        size.bind("<<ComboboxSelected>>", lambda _: self.refresh())
        ttk.Button(bar, text="Previous", command=lambda: self.turn(-1)).pack(side="left", padx=2)
        ttk.Button(bar, text="Next", command=lambda: self.turn(1)).pack(side="left", padx=2)
        ttk.Label(bar, textvariable=self.page_note).pack(side="left", padx=8)
        ttk.Button(bar, text="Import overlay…", command=self.import_overlay).pack(side="right")
        ttk.Button(bar, text="Export overlay…", command=self.export_overlay).pack(side="right", padx=4)
        self.grid_panel = ttk.Frame(self, padding=6)
        self.grid_panel.pack(fill="both", expand=True)
        for column in range(4):
            self.grid_panel.columnconfigure(column, weight=1, uniform="cards")
        for row in range(4):
            self.grid_panel.rowconfigure(row, weight=1, uniform="cards")
        ttk.Label(self, textvariable=self.summary, wraplength=940, padding=8).pack(fill="x")
        batch = ttk.Frame(self, padding=8)
        batch.pack(fill="x")
        ttk.Combobox(batch, textvariable=self.classification, values=("", *sorted(CLASSIFICATIONS)),
                     width=19, state="readonly").pack(side="left")
        for label, var in (("Add tags", self.tags), ("Group", self.group), ("Collection", self.collection)):
            ttk.Label(batch, text=label).pack(side="left", padx=(8,3))
            ttk.Entry(batch, textvariable=var, width=12).pack(side="left")
        ttk.Button(batch, text="Apply to selection", command=self.apply_batch).pack(side="left", padx=7)
        animations = ttk.Frame(self, padding=8)
        animations.pack(fill="x")
        self.animation = ttk.Combobox(animations, state="readonly", width=25)
        self.animation.pack(side="left")
        ttk.Button(animations, text="Preview", command=self.preview).pack(side="left", padx=4)
        ttk.Label(animations, text="Animation name").pack(side="left")
        ttk.Entry(animations, textvariable=self.animation_name, width=16).pack(side="left", padx=4)
        ttk.Combobox(animations, values=ANIMATION_TYPES, textvariable=self.animation_type, state="readonly",
                     width=14).pack(side="left")
        ttk.Button(animations, text="Label directional set", command=self.label_animation).pack(side="left", padx=4)
        ttk.Button(animations, text="Open in Explore", command=self.open_in_explore).pack(side="right")
        tooltips(self)

    def open_in_explore(self):
        if self.focus_asset is not None:
            self.app.reveal_related_asset(self.focus_asset)
            self.close()

    def close(self):
        self.destroy()

    def reset_page(self):
        self.page = 0
        self.refresh()

    def turn(self, step):
        self.page = max(0, min(self.page+step, max(0,(len(self.filtered)-1)//PAGE)))
        self.refresh()

    def refresh(self):
        self.generation += 1
        generation=self.generation
        self.filtered = []
        for asset, record in sorted(self.records.items(), key=lambda item: natural_key(item[0].key)):
            annotation = self.app.preferences.annotation(asset)
            if not matches(record, annotation, self.scope.get(), self.search.get()):
                continue
            self.filtered.append(asset)
        self.page = min(self.page,max(0,(len(self.filtered)-1)//PAGE))
        self.visible = self.filtered[self.page*PAGE:(self.page+1)*PAGE]
        self.page_note.set(f"Page {self.page+1} · {len(self.filtered):,} assets")
        self.tiles = {}
        self.focus_asset = None
        self.animation.configure(values=())
        self.animation.set("")
        for child in self.grid_panel.winfo_children():
            child.destroy()
        pending=[]
        size=int(self.thumb_size.get())
        for index, asset in enumerate(self.visible):
            record = self.records[asset]
            name = self.app.preferences.annotation(asset).get("name") or record["semantics"].get("display_name") or asset.key
            card = ttk.Frame(self.grid_panel, padding=3)
            card.grid(row=index//4,column=index%4,sticky="nsew",padx=4,pady=3)
            preview_note = "Preview unavailable"
            if record["kind"] == "sound":
                playable = any(suffix == ".wav" for _, _, suffix in media_options(record))
                preview_note = "Packaged WAV available" if playable else "Audio resource"
            label = ttk.Label(card, anchor="center", text=preview_note)
            label.pack(expand=True)
            checkbox = ttk.Checkbutton(card, text=name, command=lambda a=asset: self.toggle(a))
            checkbox.pack()
            checkbox.bind("<FocusIn>", lambda event,a=asset: self.describe(a))
            checkbox.bind("<Right>", lambda event,i=index: self.navigate(i+1))
            checkbox.bind("<Left>", lambda event,i=index: self.navigate(i-1))
            checkbox.bind("<Down>", lambda event,i=index: self.navigate(i+4))
            checkbox.bind("<Up>", lambda event,i=index: self.navigate(i-4))
            label.bind("<Button-1>", lambda event,a=asset: self.toggle(a))
            self.tiles[asset]=(label,checkbox)
            options = [role for _,role,suffix in media_options(record) if suffix==".png" or DIRECTION.fullmatch(role)]
            if options:
                key=(asset,size)
                if key in self.photos:
                    label.configure(image=self.photos[key],text="")
                else:
                    label.configure(text="Loading preview…")
                    pending.append((asset,options[0]))
        self.update_checks()
        if pending:
            def load():
                results=[]
                for asset,role in pending:
                    try:
                        cache = self.app.preferences.path.parent / "thumbnails"
                        image=thumbnail_frame(self.library,asset,role,size,cache)
                        results.append((asset,image,None))
                    except (ValueError,OSError) as exc:
                        results.append((asset,None,exc))
                return results
            def complete(results):
                for asset,image,error in results:
                    label,_=self.tiles[asset]
                    if error:
                        label.configure(text="Preview unavailable")
                        self.app.report_error(f"Review thumbnail {asset.key}", error)
                    elif image is None:
                        label.configure(text="No visible pose")
                    else:
                        photo=self.photos[asset,size]=ImageTk.PhotoImage(image,master=self)
                        label.configure(image=photo,text="")
                while len(self.photos)>256:
                    self.photos.pop(next(iter(self.photos)))
            self.app.submit("Load classification thumbnails",load,complete,
                            lambda: self.winfo_exists() and self.generation==generation)

    def navigate(self,index):
        if 0<=index<len(self.visible):
            self.tiles[self.visible[index]][1].focus_set()
        return "break"

    def update_checks(self):
        for asset,(_,checkbox) in self.tiles.items():
            checkbox.state(["selected"] if asset in self.selected else ["!selected"])
        if self.visible:
            self.summary.set(f"{len(self.selected)} selected. Space toggles an asset; arrow keys move between tiles.")
        else:
            self.summary.set("No assets match the selected review filter.")

    def toggle(self, asset):
        self.selected.symmetric_difference_update({asset})
        self.update_checks()
        self.describe(asset)

    def describe(self, asset):
        self.focus_asset=asset
        record = self.records[asset]
        annotation = self.app.preferences.annotation(asset)
        role, _ = classification_status(record, annotation)
        detail = suggestion(record)
        if annotation.get("classification"):
            detail = f"Your classification: {role.replace('_', ' ')}. " + detail
        self.summary.set(f"{len(self.selected)} selected | {asset.key} | {detail}")
        self.options=[(label, role) for label,role,_ in media_options(self.records[asset]) if DIRECTION.fullmatch(role)]
        self.animation.configure(values=[label for label,_ in self.options])
        self.animation.set("")
        if self.options:
            self.animation.current(0)

    def apply_batch(self):
        updates=dict(self.app.preferences.data["annotations"])
        for asset in self.selected:
            annotation=dict(self.app.preferences.annotation(asset))
            if self.classification.get():
                annotation.update(classification=self.classification.get(), classification_status="user-confirmed")
            if self.group.get().strip():
                annotation["group"]=self.group.get().strip()
            for key,var in (("tags",self.tags),("collections",self.collection)):
                additions=[part.strip() for part in var.get().split(",") if part.strip()]
                if additions:
                    annotation[key]=list(dict.fromkeys([*annotation.get(key,[]),*additions]))
            updates[identity_key(asset)]=annotation
        self.app.preferences.save(dict(self.app.preferences.data,annotations=updates))
        self.selected.clear()
        self.refresh()
        self.app.refresh()

    def label_animation(self):
        index=self.animation.current()
        if index<0 or not self.animation_type.get():
            raise ValueError("Choose an animation and a classification")
        asset=self.focus_asset
        number=DIRECTION.fullmatch(self.options[index][1])[1]
        annotation=dict(self.app.preferences.annotation(asset))
        sets=dict(annotation.get("animations",{}))
        sets[number]={"name":self.animation_name.get().strip(),"type":self.animation_type.get(),"status":"user-confirmed"}
        self.app.preferences.annotate(asset,dict(annotation,animations=sets))
        self.summary.set(f"Saved {self.animation_type.get().lower()} label for animation {number} across directions.")

    def preview(self):
        index=self.animation.current()
        if index<0:
            return
        asset,role=self.focus_asset,self.options[index][1]
        def load():
            if role.endswith("_initialized"):
                from .workbench_sources import SourceLibrary
                identity = asset.game, asset.edition
                return costume_playback(SourceLibrary(self.catalogue, self.library, identity).preview_selection(asset, role))
            return costume_playback(load_scene(self.library.media_path(asset,role)))
        def complete(result):
            scene,timing=result
            popup=tk.Toplevel(self)
            popup.title(timing.label)
            label=ttk.Label(popup)
            label.pack(padx=12,pady=12)
            def draw(position):
                if not popup.winfo_exists():
                    return
                frame=scene.frame_at(position)
                scaled=fit_image(frame,(340,280)) or frame
                label.photo=ImageTk.PhotoImage(scaled,master=popup)
                label.configure(image=label.photo)
                if not timing.pose:
                    following,_=timing.advance(position+timing.tick,MODES[1])
                    self.after(timing.tick,lambda:draw(following))
            draw(0)
        self.app.submit("Preview classified animation",load,complete,lambda:self.winfo_exists())

    def export_overlay(self):
        path=filedialog.asksaveasfilename(parent=self,defaultextension=".json",filetypes=[("Semantic overlay","*.json")])
        if not path:
            return
        rows=[]
        extra={}
        for asset in self.records:
            annotation=self.app.preferences.annotation(asset)
            if not annotation:
                continue
            row=dict(game=asset.game,edition=asset.edition,key=asset.key,verification="unverified")
            for name,field in (("name","display_name"),("classification","classification"),
                               ("description","description"),("tags","tags")):
                if annotation.get(name):
                    row[field]=annotation[name]
            rows.append(row)
            extra[identity_key(asset)]={key:annotation[key] for key in
                ("collections","group","animations","classification_status") if key in annotation}
        write_project(path,{"schema":SCHEMA,"assets":rows,"workbench_annotations":extra})

    def import_overlay(self):
        path=filedialog.askopenfilename(parent=self,filetypes=[("Semantic overlay","*.json")])
        if not path:
            return
        document=json.loads(Path(path).read_bytes())
        parsed=parse_overlay(document)
        updates=dict(self.app.preferences.data["annotations"])
        for identity,row in parsed.items():
            asset=AssetId(*identity)
            if asset not in self.records:
                continue
            key=identity_key(asset)
            extension=document.get("workbench_annotations",{}).get(key,{})
            data={name:row[field] for name,field in (("name","display_name"),("classification","classification"),
                                                     ("description","description"),("tags","tags")) if field in row}
            data["classification_status"]=(extension.get("classification_status")
                                           or f"{row['verification']} overlay")
            for name in ("collections","group","animations"):
                if name in extension:
                    data[name]=extension[name]
            if row.get("character_group") and "group" not in data:
                data["group"]=row["character_group"]["name"]
            updates[key]=dict(updates.get(key,{}),**data)
        self.app.preferences.save(dict(self.app.preferences.data,annotations=updates))
        self.refresh()
        self.app.refresh()
