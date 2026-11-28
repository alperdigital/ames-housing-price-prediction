"""Export only complete, current-runtime cache records as a data-only checkpoint."""
import argparse
import gzip
import hashlib
import json
import os
import platform
import sys
from importlib.metadata import version
from pathlib import Path

import joblib
import numpy as np

HERE = Path(__file__).resolve().parent
V3 = HERE.parent
ROOT = V3.parent
sys.path.insert(0, str(V3))
from base_stage import search_file
from design import DATA_SHA, inner_splits, load_data, partitions
from checkpoint.finish_receipts import batch_key
from models_v3 import candidates
from recipe_cache import fit_fingerprint
from src.ames_data import INPUT_SCHEMA
from tabpfn_bridge import CHECKPOINT_SHA256, cpu_threads, runtime_signature


def save(work, destination):
    data = load_data(ROOT / 'data/train.csv')
    original = json.loads((HERE / 'manifest.json').read_text())
    runtime = runtime_signature()
    threads = cpu_threads()
    state = {'searches': {}, 'recipes': {}, 'foundation': {}}
    plan, completed = {}, {}
    search_splits = []
    for name, (train, evaluation, *_) in partitions(data).items():
        training = data.iloc[train]
        y = training.SalePrice
        X = training.drop(columns='SalePrice')
        splits = inner_splits(X)
        search = search_file(work, name, training)
        if search.is_file():
            result = joblib.load(search)
            if result['train_ids'] != training.Id.tolist():
                raise ValueError(f'Search IDs differ: {name}')
            trials = result['audit']['trials']
            if not all([r['trial'] for r in trials[f]] == list(range(20)) for f in ('ridge', 'xgboost', 'lightgbm', 'catboost')):
                raise ValueError(f'Incomplete search: {name}')
            result['oof'] = {k: np.asarray(v).tolist() for k, v in result['oof'].items()}
            state['searches'][search.stem] = result
            search_splits.append(name)
        for candidate, spec in candidates().items():
            settings = dict(name=candidate, spec=spec)
            sources = ['ames-v3/models_v3.py', 'src/ames_data.py']
            if spec.get('model') == 'tabpfn':
                sources += ['ames-v3/tabpfn_bridge.py', 'ames-v3/tabpfn_worker.py']
                settings.update(worker_runtime=runtime, checkpoint=CHECKPOINT_SHA256, threads=threads)
            digest = fit_fingerprint(X, y, splits, settings, sources, ['numpy', 'pandas', 'scikit-learn', 'catboost', 'scipy', 'joblib'])
            path = work / 'recipes' / (digest + '.joblib')
            if path.is_file():
                prices, seconds = joblib.load(path)
                values = np.asarray(prices)
                if values.shape != (len(training),) or not np.isfinite(values).all() or (values < 0).any():
                    raise ValueError(f'Invalid candidate cache: {candidate}/{name}')
                state['recipes'][digest] = {'prices': values.tolist(), 'seconds': seconds}
        batches = [(training.iloc[t], training.iloc[v]) for t, v in splits] + [(training, data.iloc[evaluation])]
        plan[name], completed[name] = [], []
        for i, (context, cohort) in enumerate(batches):
            digest = batch_key(context, cohort, runtime)
            plan[name].append([digest, len(context), len(cohort)])
            path = work / 'foundation-cache' / f'threads-{threads}' / (digest + '.npy')
            if path.is_file():
                prices = np.load(path, allow_pickle=False)
                profile = json.loads(path.with_suffix('.json').read_text())
                if prices.shape != (len(cohort),) or not np.isfinite(prices).all() or (prices < 0).any():
                    raise ValueError(f'Invalid foundation cache: {name}/{i}')
                if (profile['train_rows'], profile['eval_rows'], profile['threads']) != (len(context), len(cohort), threads):
                    raise ValueError(f'Foundation profile differs: {name}/{i}')
                state['foundation'][digest] = {'prices': prices.tolist(), 'dtype': str(prices.dtype), 'profile': profile}
                completed[name].append(f'inner-{i}' if i < 3 else 'evaluation')
    payload = gzip.compress(json.dumps(state, allow_nan=False).encode(), mtime=0)
    stage = 'cache_complete' if len(search_splits) == 12 and len(state['foundation']) == 48 else 'in_progress'
    manifest = dict(stage=stage, input_schema=INPUT_SCHEMA, source_csv_sha256=DATA_SHA,
                    payload_sha256=hashlib.sha256(payload).hexdigest(), search_splits=search_splits,
                    complete_trials=len(search_splits)*80, fixed_candidate_cache_entries=len(state['recipes']),
                    tabpfn_completed=len(state['foundation']), tabpfn_total=48, tabpfn_by_split=completed,
                    tabpfn_plan=plan, threads_per_tabpfn_job=threads, foundation_runtime=json.loads(runtime),
                    benchmark_environment={'python': platform.python_version(), 'machine': platform.machine(),
                        'packages': {p: version(p) for p in ('numpy','pandas','scikit-learn','xgboost','lightgbm','catboost','optuna','joblib','scipy')}},
                    development_query_checks=[{'Id': row['Id']} for row in original['development_query_checks']])
    destination.mkdir(parents=True, exist_ok=True)
    for filename, content in [('progress.json.gz', payload), ('manifest.json', (json.dumps(manifest, indent=2)+'\n').encode())]:
        tmp = destination / (filename + f'.{os.getpid()}.tmp')
        tmp.write_bytes(content)
        tmp.replace(destination / filename)
    print(f"Exported {manifest['complete_trials']} trials, {manifest['fixed_candidate_cache_entries']} recipes, {manifest['tabpfn_completed']} foundation batches")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--destination', type=Path, required=True)
    args = parser.parse_args()
    save(args.work.resolve(), args.destination.resolve())
