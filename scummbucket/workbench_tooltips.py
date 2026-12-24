"""Short explanations for Workbench controls."""

import tkinter as tk
from tkinter import ttk


HELP = {
    "Scene components…": "Show or hide assembled room objects. The verified layout’s depth mask stays fixed.",
    "Retry preview": "Retry the original preview after a failure. The verified static room image remains available.",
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
    "Name": "Set the selected layer’s name in the timeline and layer list (F2).",
    "Scale (%)": "Resize this layer in the scene and exports. At 100%, it uses its native size. Plus and Minus adjust by five percentage points.",
    "Phase (ms)": "Offset the selected costume’s animation at its start while preserving its speed and position. Alt+Left/Right adjusts by 100 ms.",
    "Phase": "Choose a kind of move first, such as walking or punching. The animation box and the arrows then stay within it.",
    "Facing": "Set a supported direction at the playhead. R cycles through the available directions.",
    "Visible": "Show or hide this layer in the preview and exports (H). Its motion and timing are preserved.",
    "Locked": "Protect the layer from canvas selection and dragging (L). Use the layer list to select and unlock it.",
    "Use room depth mask": "Allow foreground scenery to cover the layer when the room has a depth mask (M).",
    "Face travel direction": "Choose an available direction from each motion segment. A manual facing at the playhead takes priority there.",
    "Walking": "Set a labelled walking selection at the playhead for this costume and direction.",
    "Idle": "Set a labelled idle selection at the playhead for this costume and direction.",
    "Add follow-up": "Add the animation the library recommends next, at the moment this one has played once.",
    "Up": "Move the selected layer backward among layers at the same depth (Ctrl+[).",
    "Down": "Move the selected layer forward among layers at the same depth (Ctrl+]).",
    "Remove": "Remove the selected layer from the scene (Delete). Undo restores it.",
    "Duration (ms)": "Set how long the scene plays, in milliseconds. Apply duration commits this change to the project.",
    "Apply duration": "Commit the new scene length in milliseconds, including for exports.",
    "Repeat": "Restart preview playback at its loop boundary. Check the boundary in Loop Inspector.",
    "Play": "Start playback at the current position. Press again to pause, or stop audio playback.",
    "Restart": "Return to the start of this preview or scene. In Create you can also press Home.",
    "− Frame": "Step back by one animation or preview tick.",
    "+ Frame": "Step forward by one animation or preview tick.",
    "Validate library": "Verify the registered catalogue and compare local media against the recorded hashes.",
    "Coverage": "View the registered catalogue’s resource and decoding counts.",
    "Review classifications…": "Review thumbnails and label multiple assets or directional animation sets.",
    "Has packaged media": "Limit the asset list to records with packaged previews or other media.",
    "Inspector": "Show the selected asset’s identity, classification and available source evidence.",
    "Edit annotation": "Edit local names, descriptions and tags for the selected asset.",
    "Favourite": "Toggle the asset’s favourite status in local settings.",
    "Source record…": "Inspect technical source metadata and copy the original catalogue record.",
    "Export media": "Copy the selected verified media or save the currently rendered preview. Sounds export as WAV, FLAC, OGG or MP3, with no scene needed.",
    "Frames per second": "Set the sampling rate for PNG and animated GIF exports from the active scene.",
    "PNG sequence…": "Write numbered frames and scene provenance using the authoritative renderer.",
    "Animated GIF…": "Render the active scene to an animated GIF at the requested frame rate.",
    "Compiled scene ZIP…": "Package the rendered scene recipe and verified track provenance for local reimport.",
    "Set camera at playhead": "Add or replace an authored camera keyframe at the current time.",
    "Reset camera": "Remove authored camera motion from the document.",
    "Close camera path": "Add a camera return to support a continuous loop.",
    "Loop path tools…": "Build or adjust a layer route for continuous or off-screen circulation.",
    "Shortcuts": "Open the Create keyboard and pointer reference.",
    "New": "Open a separate editable scene tab.",
    "Open…": "Open an editable project and verify each source library reference.",
    "Close": "Close the active document, prompting first if there are unsaved changes.",
    "Error details": "Open the diagnostic record and traceback for Workbench errors.",
    "Dismiss": "Hide the error banner. The diagnostic log remains available.",
    "Apply to selection": "Apply the entered classification, tags or grouping to all selected thumbnails.",
    "Label directional set": "Save a user-confirmed label for this animation across its available directions.",
    "Preview": "Play the selected animation so you can inspect the visible action before labelling it.",
    "Export overlay…": "Save local semantic annotations as an overlay file.",
    "Import overlay…": "Load semantic annotations from an overlay file into local preferences.",
    "Apply & inspect": "Commit the loop interval and check boundary state using the authoritative renderer.",
    "Preview seam": "Play a short excerpt spanning the loop boundary.",
    "Export PNG loop…": "Render the inspected loop range and the requested repetitions to PNG frames.",
    "Depth": "Draw smaller depth values first. Draw order controls ties. Alt+Up/Down adjusts this layer by one depth unit.",
    "Viewport width": "Set the width of the authored camera frame in native pixels. Editor zoom is separate.",
    "Import game files…": "Import your original DOS game folder or ZIP. Portable packages and compiled scenes are under Advanced.",
    "Room layers…": "Choose which reconstructed tracks to show, including palette and optional cast.",
    "Link room ZIP…": "Verify and remember a supplemental local compiled scene for this room.",
    "Set waypoint": "Add or replace a position and animation at the specified time.",
    "Patrol return": "Extend a route back to its starting point using the selected return animation.",
}


def tooltips(parent):
    for widget in parent.winfo_children():
        if isinstance(widget, (ttk.Button, ttk.Checkbutton, ttk.Label)):
            label = widget.cget("text")
            if label in HELP:
                attach(widget, HELP[label])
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
