"""Layer groups for the Create panel: a parent/child structure over the flat layer list.

Pure functions on the ``layers`` dict (key -> ``Layer``) and the ``groups`` dict (id -> ``Group``);
nothing here touches Tk. Every function returns new dicts. A group can sit inside another group, hides
or locks everything inside it, and a layer's draw order stays its place in the ``layers`` dict.
"""

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Group:
    name: str
    parent: str | None = None
    visible: bool = True
    locked: bool = False
    collapsed: bool = False


def chain(groups, group_id):
    """``group_id`` and its ancestors, innermost first (stops at an unknown id or a cycle)."""
    seen = []
    while group_id is not None and group_id in groups and group_id not in seen:
        seen.append(group_id)
        group_id = groups[group_id].parent
    return seen


def is_visible(layer, groups):
    return layer.visible and all(groups[g].visible for g in chain(groups, layer.group))


def is_locked(layer, groups):
    return layer.locked or any(groups[g].locked for g in chain(groups, layer.group))


def members(layers, groups, group_id):
    """Layer keys inside ``group_id`` or any group below it, in draw order."""
    return [key for key, layer in layers.items() if group_id in chain(groups, layer.group)]


def descendants(groups, group_id):
    return [g for g in groups if g != group_id and group_id in chain(groups, g)]


def new_group_id(groups):
    used = [int(g[6:]) for g in groups if g.startswith("group-") and g[6:].isdigit()]
    return f"group-{max(used, default=0) + 1}"


def make_group(layers, groups, keys, name):
    """Put ``keys`` into a new group; returns ``(layers, groups, group_id)``.

    The new group sits in the keys' shared group when they all have the same one, else at the top."""
    keys = [key for key in keys if key in layers]
    if not keys:
        raise ValueError("Select at least one layer to group")
    shared = {layers[key].group for key in keys}
    group_id = new_group_id(groups)
    groups = dict(groups, **{group_id: Group(name.strip() or "Group", shared.pop() if len(shared) == 1 else None)})
    layers = {key: replace(layer, group=group_id) if key in keys else layer for key, layer in layers.items()}
    return layers, groups, group_id


def ungroup(layers, groups, group_id):
    """Dissolve a group: its layers and subgroups move up to its parent. Returns ``(layers, groups)``."""
    if group_id not in groups:
        raise ValueError("Unknown group")
    parent = groups[group_id].parent
    layers = {key: replace(layer, group=parent) if layer.group == group_id else layer
              for key, layer in layers.items()}
    groups = {g: replace(row, parent=parent) if row.parent == group_id else row
              for g, row in groups.items() if g != group_id}
    return layers, groups


def move_layers(layers, groups, keys, group_id):
    """Put ``keys`` into ``group_id`` (``None`` for the top level)."""
    if group_id is not None and group_id not in groups:
        raise ValueError("Unknown group")
    return {key: replace(layer, group=group_id) if key in keys else layer for key, layer in layers.items()}


def move_group(groups, group_id, parent):
    """Re-parent a group; refuses to put a group inside itself or its own descendants."""
    if parent is not None and (parent == group_id or parent in descendants(groups, group_id)):
        raise ValueError("A group cannot go inside itself")
    return dict(groups, **{group_id: replace(groups[group_id], parent=parent)})


def translate(layers, groups, group_id, dx, dy):
    """Shift every waypoint of every unlocked layer in the group (and its subgroups) by ``(dx, dy)``."""
    from .workbench_composition import Waypoint

    moved = set(members(layers, groups, group_id))
    result = {}
    for key, layer in layers.items():
        if key in moved and not is_locked(layer, groups):
            layer = replace(layer, points=[replace(p, position=(p.position[0] + dx, p.position[1] + dy))
                                           if isinstance(p, Waypoint) else p for p in layer.points])
        result[key] = layer
    return result


def tree(layers, groups):
    """Rows for a Treeview: ``(iid, parent_iid, text, open)``; groups first inside their parent.

    Layers keep their relative draw order inside each group."""
    rows = []
    children = {}
    for key, layer in layers.items():
        children.setdefault(layer.group if layer.group in groups else None, []).append(("layer", key))
    for group_id, group in groups.items():
        children.setdefault(group.parent if group.parent in groups else None, []).append(("group", group_id))

    def count(group_id):
        return len(members(layers, groups, group_id))

    def walk(parent):
        entries = children.get(parent, [])
        for kind, key in sorted(entries, key=lambda item: item[0] != "group"):
            if kind == "group":
                group = groups[key]
                state = "" if group.visible else " (hidden)"
                state += " (locked)" if group.locked else ""
                rows.append((key, parent or "", f"{group.name}  [{count(key)}]{state}", not group.collapsed))
                walk(key)
            else:
                layer = layers[key]
                rows.append((key, parent or "", layer.name if is_visible(layer, groups) else f"{layer.name} (hidden)",
                             False))

    walk(None)
    return rows


def validate(layers, groups):
    """``ValueError`` for a group structure a project file must not contain."""
    for group_id, group in groups.items():
        if not isinstance(group_id, str) or not group_id.startswith("group-") or not group_id[6:].isdigit():
            raise ValueError("Invalid group ID in project")
        if not isinstance(group.name, str) or not group.name.strip():
            raise ValueError("A group in the project has no name")
        if group.parent is not None and group.parent not in groups:
            raise ValueError("A group in the project has an unknown parent")
        walk, seen = group.parent, {group_id}
        while walk is not None:
            if walk in seen:
                raise ValueError("The project's groups form a loop")
            seen.add(walk)
            walk = groups[walk].parent
        for flag in (group.visible, group.locked, group.collapsed):
            if type(flag) is not bool:
                raise ValueError("Invalid group setting in project")
    for layer in layers.values():
        if layer.group is not None and layer.group not in groups:
            raise ValueError("A layer in the project refers to an unknown group")
