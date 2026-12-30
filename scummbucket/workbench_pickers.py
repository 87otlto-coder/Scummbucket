"""Explore's two boxes for an asset with named animations: which animation, and from which side (Tk view; the groups come from the catalogue).

They choose an entry of the long media list, so export, Create and the preview keep working from that list alone."""

from tkinter import ttk

from .layer_assets import repeats, short_label
from .role_facing import drawn_role


def groups(record, options):
    """``[(name, [(title, role)])]`` from ``metadata.bundle_groups``; what is left comes last. Empty for an asset without such groups."""
    stated = (record.get("metadata") or {}).get("bundle_groups")
    left, result = [(label, role, suffix) for label, role, suffix in options], []
    for row in stated if isinstance(stated, list) else ():
        if not isinstance(row, dict) or not isinstance(row.get("name"), str) or not isinstance(row.get("roles"), list):
            continue
        own = [item for item in left if drawn_role(item[1]) in row["roles"]]
        if own:
            cycle = all(repeats(record, role) for _, role, _ in own)
            result.append((row["name"] + ("  ↻" if cycle else ""),
                           [(short_label(record, label, role).removesuffix("  ↻") if cycle else short_label(record, label, role), role)
                            for label, role, _ in own]))
            left = [item for item in left if item not in own]
    if not result:
        return []
    if left:
        result.append(("Single pictures" if all(suffix == ".png" for _, _, suffix in left) else "Other",
                       [(label, role) for label, role, _ in left]))
    return result


class AnimationPickers:
    """The row above the preview. ``choose(role)`` is called when the user picks one."""

    def __init__(self, parent, choose, **pack):
        self.choose, self.pack, self.groups = choose, pack, []
        self.frame = ttk.Frame(parent, padding=(8, 0, 8, 6))
        ttk.Label(self.frame, text="Animation").pack(side="left")
        ttk.Button(self.frame, text="◀", width=3, style="Quiet.TButton", command=lambda: self.step(-1)).pack(side="left", padx=(6, 2))
        self.animation = ttk.Combobox(self.frame, state="readonly", width=24, height=20)
        self.animation.pack(side="left")
        ttk.Button(self.frame, text="▶", width=3, style="Quiet.TButton", command=lambda: self.step(1)).pack(side="left", padx=(2, 14))
        ttk.Label(self.frame, text="View").pack(side="left")
        self.view = ttk.Combobox(self.frame, state="readonly", width=26, height=20)
        self.view.pack(side="left", padx=(6, 0))
        self.animation.bind("<<ComboboxSelected>>", lambda _: self.pick_animation(self.animation.current()))
        self.view.bind("<<ComboboxSelected>>", lambda _: self.pick_view(self.view.current()))

    def load(self, record, options):
        """Show the row for an asset with named animations, and hide it for any other."""
        self.groups = groups(record, options) if record else []
        if self.groups:
            self.animation.configure(values=[name for name, _ in self.groups])
            self.frame.pack(**self.pack)
        else:
            self.frame.pack_forget()

    def show(self, role):
        """Follow the long list: point both boxes at ``role``."""
        for place, (_, rows) in enumerate(self.groups):
            roles = [value for _, value in rows]
            if role in roles:
                self.animation.current(place)
                self.view.configure(values=[title for title, _ in rows], state="readonly" if len(rows) > 1 else "disabled")
                self.view.set(rows[roles.index(role)][0])
                return

    def pick_animation(self, place):
        """Another animation from the same side, or its first view when it has no such side."""
        rows, title = self.groups[place][1], self.view.get()
        self.choose(next((role for name, role in rows if name == title), rows[0][1]))

    def pick_view(self, place):
        self.choose(self.groups[self.animation.current()][1][place][1])

    def step(self, direction):
        if self.groups:
            self.pick_animation((self.animation.current() + direction) % len(self.groups))
