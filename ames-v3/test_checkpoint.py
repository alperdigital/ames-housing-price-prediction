"""Data-only resume snapshots must be portable and preserve existing local progress."""
import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import joblib
import numpy as np

from checkpoint.restore import restore


class CheckpointTests(unittest.TestCase):
    snapshot = Path(__file__).resolve().parent / 'checkpoint/linux'

    def test_linux_checkpoint_roundtrip_and_preservation(self):
        payload = (self.snapshot / 'progress.json.gz').read_bytes()
        manifest = json.loads((self.snapshot / 'manifest.json').read_text())
        self.assertEqual(hashlib.sha256(payload).hexdigest(), manifest['payload_sha256'])
        state = json.loads(gzip.decompress(payload))
        self.assertEqual(len(state['searches'])*80, manifest['complete_trials'])
        self.assertEqual(len(state['recipes']), manifest['fixed_candidate_cache_entries'])
        self.assertEqual(len(state['foundation']), manifest['tabpfn_completed'])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            restore(root, self.snapshot)
            for key, expected in state['searches'].items():
                path = root / 'searches' / (key + '.joblib')
                actual = joblib.load(path)
                self.assertEqual(actual['audit'], expected['audit'])
                for name, values in expected['oof'].items():
                    np.testing.assert_array_equal(actual['oof'][name], values)
            for key, expected in state['foundation'].items():
                path = root / 'foundation-cache' / f"threads-{manifest['threads_per_tabpfn_job']}" / (key + '.npy')
                np.testing.assert_array_equal(np.load(path, allow_pickle=False), expected['prices'])
            original = next((root/'searches').glob('*.joblib'))
            original.write_bytes(b'local cache sentinel')
            restore(root, self.snapshot)
            self.assertEqual(original.read_bytes(), b'local cache sentinel')

    def test_corrupt_checkpoint_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'manifest.json').write_bytes((self.snapshot/'manifest.json').read_bytes())
            (root/'progress.json.gz').write_bytes(b'corrupt')
            with self.assertRaisesRegex(ValueError, 'checksum'):
                restore(root/'work', root)
            self.assertFalse((root/'work').exists())
