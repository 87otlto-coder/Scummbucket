"""Short explanations for Workbench controls."""

import tkinter as tk
from tkinter import ttk


HELP = {
    "Layers": "Ctrl+D or an empty canvas click clears the selection. Ctrl+Shift+D duplicates the selected layer.",
    "Layer properties": "Edit the selected layer. Escape cancels a gesture or clears the selection.",
    "Save": "Save the editable scene recipe and its verified asset references (Ctrl+S).",
    "Save As…": "Save the editable scene under another name (Ctrl+Shift+S).",
    "Undo": "Undo the last model edit (Ctrl+Z). View and selection changes are excluded.",
    "Redo": "Redo the last undone edit (Ctrl+Y or Ctrl+Shift+Z).",
    "Fit": "Fit the entire rendered frame in the editor viewport (F).",
    "Reset view": "Fit the scene and clear the editor pan offset. Camera keyframes stay in place.",
    "100%": "Show one native scene pixel per canvas pixel.",
    "+": "Zoom in around the canvas center. Use the mouse wheel to zoom at the pointer.",
    "−": "Zoom out around the canvas center.",
    "Loop Inspector…": "Check animation, position, palette and camera continuity at the loop boundary.",
    "Use in Create": "Open this room in its own scene tab or add the current asset to a scene using its verified source library.",
    "Phase (ms)": "Offset sampling within the layer's animation while preserving its tick speed.",
    "Depth": "Draw smaller depth values first. Use the depth mask when scenery should obscure a layer.",
    "Viewport width": "Set the width of the authored camera frame in native pixels. Editor zoom is separate.",
    "Import or register…": "Import original game files, register a local library, or open a compiled scene.",
    "Room layers…": "Choose which reconstructed tracks to show, including palette and optional cast.",
    "Link room ZIP…": "Verify and remember a supplemental local compiled scene for this room.",
    "Set waypoint": "Add or replace a position and animation at the specified time.",
    "Patrol return": "Extend a route back to its starting point using the selected return animation.",
}


def tooltips(parent):
    for widget in parent.winfo_children():
        if isinstance(widget, (ttk.Button, ttk.Checkbutton, ttk.Label)):
            label = widget.cget("text")
            if label in HELP or isinstance(widget, (ttk.Button, ttk.Checkbutton)) and label:
                attach(widget, HELP.get(label, label))
        tooltips(widget)


def attach(widget, help_text):
    if getattr(widget, "_has_workbench_tip", False):
        return
    widget._has_workbench_tip = True
    state = {"after": None, "popup": None}

    def hide(event=None):
        if state["after"] is not None:
            widget.after_cancel(state["after"])
            state["after"] = None
        if state["popup"] is not None:
            state["popup"].destroy()
            state["popup"] = None

    def show():
        state["after"] = None
        popup = state["popup"] = tk.Toplevel(widget)
        popup.wm_overrideredirect(True)
        popup.wm_geometry(f"+{widget.winfo_rootx()}+{widget.winfo_rooty()+widget.winfo_height()+5}")
        tk.Label(popup, text=help_text, wraplength=320, justify="left",
                 background="#343239", foreground="#f3efe8", padx=8, pady=5).pack()

    def schedule(event):
        hide()
        state["after"] = widget.after(650, show)

    widget.bind("<Enter>", schedule, add="+")
    for event in ("<Leave>", "<ButtonPress>", "<Destroy>"):
        widget.bind(event, hide, add="+")
