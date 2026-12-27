# One entry per game (`library_list.py`)

The game list shows each game (game and edition) once, whatever it was opened from: a folder, a ZIP, a Special Edition pak, a portable
package or the bridge.

- **Opening a game again** (Import game files…, Other games, Register portable catalogue…) replaces its entry.
- **At a start** older saved lists are tidied. Per game the first of these that opens stays: made from game files, used last, newest. An
  import from an earlier Workbench version is rebuilt only when it is the one that stays.
- **Set aside**: a replaced library leaves the list but is remembered in the settings (`bridge_replaced`, a name from when only bridge
  libraries were replaced). A scene opens only with the exact library it was made with, so opening a scene looks among the set-aside
  ones for the saved SHA-256 and uses that library without listing it. Its files are hash-checked when they are used, not all at once.
- **Deleted**: only when a game is loaded from its files, and only folders directly inside `game-libraries` beside the settings and the
  bridge's `catalogues` and `roms`. A library that a known scene uses stays. Known scenes are the open, recent and recoverable ones, and
  every `.scummscene` in the folders of the recent ones. Other scenes are not known; one of those can lose its library.
- **Never deleted**: game files, portable packages, exports made elsewhere. A start and registering a package delete nothing.
- **Native audio**: renders belong to the original files, not to one import of them. Whichever library stays uses the folder under
  `native-audio` with the most renders made from the same files (size and SHA-256), and new renders go there too. Rendering one sound
  keeps the others.

Tested: `tests/test_library_list.py`, `tests/test_bridge_link.py` and `tests/test_native_audio.py` (synthetic catalogues).
