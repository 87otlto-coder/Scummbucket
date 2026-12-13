"""Synthetic KAPL paks only: no Special Edition or DOS game data is used."""
import contextlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest

from scummbucket.cli import main
from scummbucket.kapl_pak import (ENTRY, HEADER, PakError, extract_entries, file_sha256, read_entry, read_pak,
                                  safe_relative_path, write_pak)
from scummbucket.pak_source import classic_report, extract_classic, pak_input, resolve_source, select_pair
from scummbucket.workbench_import import build_import
from tests.test_inspector import encoded, index, resource


def game_files():
    return encoded(index()), encoded(resource(multiple_states=True))


def se_files(extra=()):
    first, second = game_files()
    return [("ui/button.png", b"\x89PNG fake"), ("rooms/room1.dxt", b"r" * 50),
            ("classic/en/monkey2.000", first), ("classic/en/monkey2.001", second), *extra]


def patch(path, offset, fmt, *values):
    data = bytearray(Path(path).read_bytes())
    struct.pack_into(fmt, data, offset, *values)
    Path(path).write_bytes(bytes(data))


class KaplReaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.pak = write_pak(self.root / "monkey2.pak", se_files())

    def entry_offset(self, index):
        header = read_pak(self.pak).header
        return header.entries_start + index * ENTRY.size

    def test_round_trip_lists_and_reads_every_entry(self):
        pak = read_pak(self.pak)
        self.assertEqual([e.name for e in pak.entries], [name for name, _ in se_files()])
        for entry, (_, payload) in zip(pak.entries, se_files()):
            self.assertEqual(read_entry(pak, entry), payload)
            self.assertEqual(entry.size, entry.size_dup)
        self.assertEqual(pak.counts_by_top_level(), {"classic": 2, "rooms": 1, "ui": 1})

    def test_extraction_writes_a_new_folder_and_leaves_the_pak_unchanged(self):
        before = file_sha256(self.pak)
        pak = read_pak(self.pak)
        records = extract_entries(pak, pak.entries, self.root / "out")
        self.assertEqual(file_sha256(self.pak), before)
        self.assertEqual((self.root / "out" / "rooms" / "room1.dxt").read_bytes(), b"r" * 50)
        self.assertEqual(len(records), 4)
        with self.assertRaises(PakError) as caught:
            extract_entries(pak, pak.entries, self.root / "out")
        self.assertEqual(caught.exception.code, "OUTPUT_EXISTS")

    def refused(self, code):
        with self.assertRaises(PakError) as caught:
            read_pak(self.pak)
        self.assertEqual(caught.exception.code, code)

    def test_bad_magic_and_version_are_refused(self):
        patch(self.pak, 0, "4s", b"PAKL")
        self.refused("PAK_MAGIC")
        patch(self.pak, 0, "<4sf", b"KAPL", 2.0)
        self.refused("PAK_VERSION")

    def test_truncated_file_is_refused(self):
        self.pak.write_bytes(self.pak.read_bytes()[:-10])
        self.refused("PAK_REGION_OUT_OF_BOUNDS")
        self.pak.write_bytes(b"KAPL")
        self.refused("PAK_TRUNCATED")

    def test_entry_past_the_data_area_is_refused(self):
        patch(self.pak, self.entry_offset(1), "<I", 10_000)
        self.refused("PAK_ENTRY_OUT_OF_BOUNDS")

    def test_size_and_duplicate_size_must_agree(self):
        patch(self.pak, self.entry_offset(0) + 12, "<I", 3)
        self.refused("PAK_SIZE_MISMATCH")

    def test_overlapping_entries_are_refused(self):
        patch(self.pak, self.entry_offset(1), "<I", 2)
        self.refused("PAK_ENTRY_OVERLAP")

    def test_duplicate_names_are_refused(self):
        write_pak(self.pak, [("a/x", b"1"), ("a/x", b"2")])
        self.refused("PAK_DUPLICATE_NAME")

    def test_second_entry_field_is_not_used_for_names(self):
        # monkey2.pak stores values here that are not name offsets; names are read by position.
        patch(self.pak, self.entry_offset(0) + 4, "<I", 21507)
        patch(self.pak, self.entry_offset(1) + 4, "<I", 0)
        pak = read_pak(self.pak)
        self.assertEqual([entry.unknown for entry in pak.entries[:2]], [21507, 0])
        names = [entry.name for entry in pak.entries]
        self.assertEqual(pak.entries[1].name_offset, len(names[0].encode("utf-8")) + 1)
        self.assertEqual(pak.entries[0].name_offset, 0)

    def test_name_table_must_hold_one_name_per_entry(self):
        write_pak(self.pak, [("a/x", b"1"), ("a/y", b"2")])
        raw = bytearray(self.pak.read_bytes())
        names_start = struct.unpack_from("<I", raw, 16)[0]
        raw[names_start + 3] = ord("_")  # join the two names: one name too few
        self.pak.write_bytes(bytes(raw))
        self.refused("PAK_NAMES")

    def test_unsafe_names_are_refused_on_extraction(self):
        for name in ("../evil.txt", "a/../../evil", "/etc/passwd", "C:/Windows/x", "c:evil", "a\\..\\b", "a//b",
                     "./a"):
            with self.subTest(name=name):
                with self.assertRaises(PakError) as caught:
                    safe_relative_path(name)
                self.assertEqual(caught.exception.code, "PAK_UNSAFE_NAME")
        write_pak(self.pak, [("ok.txt", b"1"), ("../evil.txt", b"2")])
        pak = read_pak(self.pak)
        with self.assertRaises(PakError):
            extract_entries(pak, pak.entries, self.root / "out")
        self.assertFalse((self.root / "out").exists())
        self.assertFalse((self.root / "evil.txt").exists())

    def test_compressed_entries_stop_with_a_message(self):
        write_pak(self.pak, se_files(), compressed={"classic/en/monkey2.001"})
        pak = read_pak(self.pak)
        with self.assertRaisesRegex(PakError, "compressed") as caught:
            extract_entries(pak, pak.entries, self.root / "out")
        self.assertEqual(caught.exception.code, "PAK_COMPRESSED")
        self.assertFalse((self.root / "out").exists())
        self.assertEqual([p for p in self.root.iterdir() if p.name != "monkey2.pak"], [])


class ClassicSourceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.steam = self.root / "Monkey2"
        self.steam.mkdir()
        self.pak = write_pak(self.steam / "monkey2.pak", se_files())

    def test_classic_report_lists_languages_hashes_and_verification(self):
        report = classic_report(read_pak(self.pak))
        self.assertEqual(report["languages"], ["en"])
        self.assertEqual([row["file"] for row in report["classic_files"]], ["monkey2.000", "monkey2.001"])
        self.assertTrue(all(len(row["sha256"]) == 64 for row in report["classic_files"]))
        # Synthetic stand-ins are not the owner's verified DOS VGA files.
        self.assertEqual({row["matches_verified_dos_vga"] for row in report["classic_files"]}, {False})

    def test_probe_reports_xor_key_and_block_layout(self):
        report = classic_report(read_pak(self.pak))
        index_probe = report["classic_files"][0]["probe"]["plausible"]
        self.assertEqual([(p["xor_key"], p["layout"]) for p in index_probe], [("0x69", "v5")])
        self.assertEqual(index_probe[0]["first_blocks"][0]["tag"], "RNAM")
        # A v4-style index (little-endian size, 2-byte tag, not encrypted) under an MI1-like name.
        v4_index = struct.pack("<I", 6) + b"RN" + struct.pack("<I", 8) + b"0R\x00\x00"
        write_pak(self.pak, [("classic/en/000.LFL", v4_index), ("classic/en/monkey.001", b"\x01\x02")])
        rows = classic_report(read_pak(self.pak))["classic_files"]
        self.assertEqual(rows[0]["probe"]["plausible"][0]["layout"], "v4")
        self.assertEqual([b["tag"] for b in rows[0]["probe"]["plausible"][0]["first_blocks"]], ["RN", "0R"])
        self.assertFalse(rows[0]["matches_owner_mi1_floppy"])
        self.assertEqual(rows[1]["probe"]["plausible"], [])
        code = main(["pak-list", str(self.pak), "--output", str(self.root / "list.json")])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads((self.root / "list.json").read_text())["languages"], ["en"])

    def test_language_choice_is_never_guessed(self):
        first, second = game_files()
        write_pak(self.pak, [("classic/de/MONKEY2.000", first), ("classic/de/MONKEY2.001", second),
                             ("classic/fr/monkey2.000", first), ("classic/fr/monkey2.001", second)])
        pak = read_pak(self.pak)
        with self.assertRaises(PakError) as caught:
            select_pair(pak)
        self.assertEqual(caught.exception.code, "PAK_LANGUAGE_AMBIGUOUS")
        self.assertEqual(select_pair(pak, "fr")[0], "fr")

    def test_pak_without_mi2_classic_files_is_refused_with_what_it_holds(self):
        write_pak(self.pak, [("classic/en/monkey.000", b"x"), ("ui/a", b"y")])
        with self.assertRaisesRegex(PakError, "classic/en/monkey.000"):
            select_pair(read_pak(self.pak))

    def test_inputs_recognised_as_paks(self):
        self.assertEqual(pak_input(self.pak), self.pak)
        self.assertEqual(pak_input(self.steam), self.pak)
        loose = self.root / "dos"
        loose.mkdir()
        (loose / "MONKEY2.000").touch()
        (loose / "monkey2.pak").touch()
        self.assertIsNone(pak_input(loose))

    def test_extract_classic_refuses_an_existing_folder(self):
        (self.root / "existing").mkdir()
        with self.assertRaises(PakError) as caught:
            extract_classic(read_pak(self.pak), self.root / "existing")
        self.assertEqual(caught.exception.code, "OUTPUT_EXISTS")

    def test_resolve_caches_once_records_provenance_and_reuses(self):
        before = file_sha256(self.pak)
        cache = self.root / "local" / "pak-classic"
        folder, provenance = resolve_source(self.steam, cache)
        self.assertTrue(folder.is_relative_to(cache))
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["MONKEY2.000", "MONKEY2.001", "pak-source.json"])
        self.assertEqual(provenance["pak"], str(self.pak))
        self.assertEqual([row["entry"] for row in provenance["files"]],
                         ["classic/en/monkey2.000", "classic/en/monkey2.001"])
        self.assertEqual(file_sha256(self.pak), before)
        self.assertEqual(list(self.steam.iterdir()), [self.pak])
        again, second = resolve_source(self.pak, cache)
        self.assertEqual((again, second["reused"]), (folder, True))
        (folder / "MONKEY2.001").write_bytes(b"changed")
        with self.assertRaises(PakError) as caught:
            resolve_source(self.pak, cache)
        self.assertEqual(caught.exception.code, "PAK_CACHE_MISMATCH")
        self.assertEqual((folder / "MONKEY2.001").read_bytes(), b"changed")


class PakImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.steam = self.root / "Monkey2"
        self.steam.mkdir()
        self.pak = write_pak(self.steam / "monkey2.pak", se_files())
        self.loose = self.root / "dos"
        self.loose.mkdir()
        first, second = game_files()
        (self.loose / "MONKEY2.000").write_bytes(first)
        (self.loose / "MONKEY2.001").write_bytes(second)

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_inspect_reads_a_pak_like_the_loose_files(self):
        import os
        from unittest import mock

        with mock.patch.dict(os.environ, {"LOCALAPPDATA": str(self.root / "appdata")}):
            code, out, err = self.run_cli("inspect", str(self.pak), "--json")
            loose_code, loose_out, _ = self.run_cli("inspect", str(self.loose), "--json")
        self.assertEqual(code, loose_code, err)
        report, plain = json.loads(out), json.loads(loose_out)
        self.assertEqual(report["status"], "success", report["diagnostics"])
        self.assertEqual(report["resources"], plain["resources"])
        self.assertEqual([s["sha256"] for s in report["sources"]], [s["sha256"] for s in plain["sources"]])
        self.assertEqual(report["pak_source"]["pak"], str(self.pak))
        self.assertTrue(str(report["input"]).startswith(str(self.root / "appdata" / "ScummBucket" / "pak-classic")))

    def test_pak_list_and_pak_extract_commands(self):
        code, out, _ = self.run_cli("pak-list", str(self.steam))
        self.assertEqual(code, 0)
        self.assertIn("classic=2", out)
        self.assertIn("classic/en/monkey2.001", out)
        target = self.root / "extracted"
        code, out, err = self.run_cli("pak-extract", str(self.pak), "--output-dir", str(target))
        self.assertEqual(code, 0, err)
        self.assertEqual((target / "MONKEY2.001").read_bytes(), (self.loose / "MONKEY2.001").read_bytes())
        code, _, err = self.run_cli("pak-extract", str(self.pak), "--output-dir", str(target))
        self.assertEqual(code, 2)
        self.assertIn("OUTPUT_EXISTS", err)

    def test_workbench_import_takes_the_same_path_as_loose_files(self):
        # The tiny synthetic game has no costumes, so both imports stop at the same decoding step.
        failures = []
        for source, cache in ((self.loose, self.root / "a" / "game-libraries"),
                              (self.steam, self.root / "b" / "game-libraries")):
            steps = []
            with self.assertRaises(Exception) as caught:
                build_import(source, cache, steps.append)
            failures.append((type(caught.exception), str(caught.exception)))
            if source == self.steam:
                self.assertIn("Reading the classic game files from the Special Edition pak…", steps)
                cached = list((self.root / "b" / "pak-classic").iterdir())
                self.assertEqual(len(cached), 1)
        self.assertEqual(failures[0], failures[1])


if __name__ == "__main__":
    unittest.main()
