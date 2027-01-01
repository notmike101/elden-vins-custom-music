from pathlib import Path
import csv
import os
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/python"))
from convert_local_audio import catalog, inventory_template, read_inventory
from workspace import REPO, workspace

class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.music = self.root / "music"
        self.music.mkdir()
        self.source = self.music / "synthetic.wav"
        self.source.write_bytes(b"synthetic placeholder; no real music")
        self.inventory = self.root / "inventory.csv"

    def write(self, rows=None):
        rows = rows or [(key, self.source.name) for key in catalog()]
        with self.inventory.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["cue_key", "local_file"])
            writer.writerows(rows)

    def test_public_catalog_has_exactly_284_unique_keys(self):
        items = catalog()
        self.assertEqual(284, len(items))
        self.assertIn("main-menu|1", items)
        self.assertIn("tree-sentinel--limgrave|1", items)

    def test_inventory_template_does_not_contain_music_assignments(self):
        inventory_template(self.inventory)
        with self.inventory.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(284, len(rows))
        self.assertTrue(all(not row["local_file"] and not row["track_label"] for row in rows))

    def test_same_local_source_can_cover_multiple_cues(self):
        self.write()
        groups = read_inventory(self.inventory, self.music)
        self.assertEqual(1, len(groups))
        self.assertEqual(284, len(groups[self.source]["cue_keys"]))

    def test_duplicate_cue_rejected(self):
        rows = [(key, self.source.name) for key in catalog()]
        self.write(rows + [rows[0]])
        with self.assertRaisesRegex(ValueError, "duplicate cue"):
            read_inventory(self.inventory, self.music)

    def test_missing_cues_rejected(self):
        self.write([("main-menu|1", self.source.name)])
        with self.assertRaisesRegex(ValueError, "Missing cues"):
            read_inventory(self.inventory, self.music)

    def test_outside_local_root_rejected(self):
        outside = self.root / "outside.wav"
        outside.write_bytes(b"outside placeholder")
        self.write([("main-menu|1", "../outside.wav")])
        with self.assertRaisesRegex(ValueError, "outside local music root"):
            read_inventory(self.inventory, self.music)

    def test_workspace_rejects_checkout_and_descendant(self):
        for target in (REPO, REPO / "work", REPO.parent):
            with self.assertRaisesRegex(ValueError, "outside the checkout"):
                workspace(target)

    def test_workspace_allows_separate_directory(self):
        self.assertEqual(self.root / "isolated", workspace(self.root / "isolated"))

if __name__ == "__main__":
    unittest.main()
