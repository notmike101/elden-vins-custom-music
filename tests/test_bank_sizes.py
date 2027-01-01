import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/python"))
import unittest
from bank_sizes import patch_bank_sizes


def fixture(*sources):
    return {'sections': [{'body': {'HIRC': {'objects': [
        {'body': {'MusicTrack': {'sources': [{'media_information': {'source_id': i, 'in_memory_media_size': size}}]}}}
        for i, size in sources]}}}]}


class BankSizeTests(unittest.TestCase):
    def test_patches_all_duplicate_references_and_not_unrelated(self):
        bank = fixture((99, 10), (99, 10), (12, 99))
        report = patch_bank_sizes(bank, [{'source_id':99, 'previous_bytes':10, 'bytes':20}])
        values = [o['body']['MusicTrack']['sources'][0]['media_information']['in_memory_media_size']
                  for o in bank['sections'][0]['body']['HIRC']['objects']]
        self.assertEqual(values, [20, 20, 99])
        self.assertEqual(report, {'sources':1, 'references':2})

    def test_rejects_absent_or_wrong_old_size(self):
        for bank in (fixture((98, 10)), fixture((99, 11))):
            with self.assertRaises(ValueError):
                patch_bank_sizes(bank, [{'source_id':99, 'previous_bytes':10, 'bytes':20}])

if __name__ == '__main__':
    unittest.main()
