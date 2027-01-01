"""Verify the local dependency edits on synthetic source fragments only."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/python"))
from compat_soulsformats import apply, EDITS, PIN


class DependencyCompatibilityTests(unittest.TestCase):
    def fixture(self, root):
        checkout = root / "tools/SoulsFormatsNEXT"
        for relative, edits in EDITS.items():
            path = checkout / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(("\n".join(before for before, _ in edits) + "\n").encode())
        return checkout

    def test_exact_edits_are_idempotent(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            checkout = self.fixture(root)
            with patch("compat_soulsformats.subprocess.check_output", return_value=PIN):
                apply(root)
                first = {name:(checkout/name).read_bytes() for name in EDITS}
                apply(root)
                self.assertEqual(first, {name:(checkout/name).read_bytes() for name in EDITS})
                for name, edits in EDITS.items():
                    for _, after in edits:
                        self.assertIn(after.encode(), first[name])

    def test_wrong_revision_or_shape_refused_without_partial_changes(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            checkout = self.fixture(root)
            first = {name:(checkout/name).read_bytes() for name in EDITS}
            with patch("compat_soulsformats.subprocess.check_output", return_value="wrong"):
                with self.assertRaises(ValueError):
                    apply(root)
            self.assertEqual(first, {name:(checkout/name).read_bytes() for name in EDITS})
            last = list(EDITS)[-1]
            (checkout/last).write_text("incompatible", encoding="utf-8")
            with patch("compat_soulsformats.subprocess.check_output", return_value=PIN):
                with self.assertRaises(ValueError):
                    apply(root)
            self.assertEqual(first[list(EDITS)[0]], (checkout/list(EDITS)[0]).read_bytes())


if __name__ == "__main__":
    unittest.main()
