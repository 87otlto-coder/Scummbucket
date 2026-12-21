# Workbench plugins and bridge animation layers

Two small, opt-in hooks. With no `plugins` setting and no `bundle_` media, ScummBucket behaves exactly as before.

## Plugin loader (`workbench_plugins.py`)

`workbench.json` (in `%LOCALAPPDATA%\ScummBucket`) may contain `"plugins": ["C:\\path\\plugin.py"]`. At start each file is
imported and its `register(workbench)` is called. A plugin adds Tools-menu commands with
`workbench.plugin_commands.append((label, callable))`. A missing file, import error or exception in `register` is reported
through the normal error panel with the plugin's path and skipped. Remove the path from the list to remove the plugin; nothing else is left behind.

## `bundle_<name>` roles

An object asset may carry a media role starting `bundle_` that points at a standalone one-entity compiled scene ZIP. It then:

- appears as a layer option ("Bridge animation · name") and previews as a scene;
- loads through `SourceLibrary.selection` as the scene's frame `Sequence`, keeping per-frame timing, offsets and the loop
  point (before this, every non-costume role became a single still);
- carries the scene's provenance in the layer's origin; a package with no provenance, a costume sequence or more than one entity is refused.

The first user is the separate ScummBucketBridge repo (SpriteMine animation bundles), but nothing here names SpriteMine.

## Tested

`tests/test_bridge_plugin.py` (synthetic only): role listing, timing and loop wrap, two-entity refusal, loader no-op, good and
failing plugins, non-list setting. Not tested: the Tk Tools menu entry and the Create editor with a bridge layer; both need a manual check on the PC.

## Plugin overlays

A plugin may append `provider(catalogue_document, edition)` to `workbench.plugin_overlays`. While a library is prepared, each
provider may return a `scummbucket-semantic-overlay/1` document (or `None` for catalogues it does not own). The overlay uses the
existing semantic mechanism, so it can give display names, a classification and tags. It runs on the worker thread, so it must not
touch the UI; an exception in it fails that library's registration and is reported.
