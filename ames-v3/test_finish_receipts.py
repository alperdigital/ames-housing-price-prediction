"""Receipt fingerprints must resolve the current worker cache, not old machine keys."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from checkpoint.finish_receipts import batch_key
from design import load_data, partitions, inner_splits
from tabpfn_bridge import FoundationRegressor


class ReceiptCacheTests(unittest.TestCase):
    def test_batch_key_matches_bridge(self):
        root = Path(__file__).resolve().parents[1]
        data = load_data(root / 'data/train.csv')
        train, *_ = partitions(data)['r0f0']
        split = data.iloc[train]
        t, v = inner_splits(split)[0]
        context, evaluation = split.iloc[t], split.iloc[v]
        runtime = '["test", "x86_64", {}]'
        with tempfile.TemporaryDirectory() as td:
            def worker(args, **kwargs):
                np.save(Path(args[2]) / 'output.npy', np.ones(len(evaluation)))
            env = dict(AMES_TABPFN_PRED_CACHE=td, TABPFN_MODEL_CACHE_DIR=td,
                       AMES_TABPFN_THREADS='3')
            with patch.dict(os.environ, env), patch('tabpfn_bridge.runtime_signature', return_value=runtime), patch('tabpfn_bridge.subprocess.run', side_effect=worker) as run:
                model = FoundationRegressor(context, context.SalePrice)
                model.predict(evaluation)
                key = batch_key(context, evaluation, runtime)
                self.assertTrue((Path(td) / 'threads-3' / (key + '.npy')).is_file())
                model.predict(evaluation)
                self.assertEqual(run.call_count, 1)
                self.assertNotEqual(key, batch_key(context, evaluation, runtime + ' '))
                self.assertNotEqual(key, batch_key(context, evaluation.iloc[::-1], runtime))
