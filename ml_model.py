"""Train and use position-specific FC27 rating estimators on local CSV data."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
from engine import ATTRS, POSITIONS, load_players

ROOT = Path(__file__).parent
MODEL_PATH = ROOT / 'models' / 'player_model.joblib'
REPORT_PATH = ROOT / 'models' / 'training_report.json'


def data_signature(players):
    columns = ['player_id', 'positions'] + ATTRS + ['ea_overall']
    if not set(columns) <= set(players.columns):
        raise ValueError('AI scoring requires the combined dataset with FC27 overall ratings.')
    canonical = players[columns].sort_index().to_csv(index=False)
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


def train(players, model_path=MODEL_PATH, report_path=REPORT_PATH):
    import joblib
    import sklearn
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.metrics import mean_absolute_error, r2_score
    from sklearn.model_selection import train_test_split

    target = pd.to_numeric(players.ea_overall, errors='raise')
    if not target.between(0, 100).all():
        raise ValueError('FC27 overall targets must be between 0 and 100.')
    # Split identities ONCE before role subsets: multi-position players cannot leak.
    train_ids, test_ids = train_test_split(players.index.to_numpy(), test_size=.2, random_state=42)
    models, metrics = {}, {}
    for role in POSITIONS:
        eligible_ids = players.index[players.positions.map(lambda p: role in p.split('|'))]
        fitting = eligible_ids.intersection(train_ids)
        testing = eligible_ids.intersection(test_ids)
        if len(fitting) < 30 or len(testing) < 10:
            raise ValueError(f'Not enough labeled players to train and evaluate {role}.')
        model = RandomForestRegressor(n_estimators=100, max_depth=14,
                                      min_samples_leaf=3, random_state=42, n_jobs=2)
        model.fit(players.loc[fitting, ATTRS], target.loc[fitting])
        predicted = model.predict(players.loc[testing, ATTRS])
        metrics[role] = {
            'train_players': len(fitting), 'test_players': len(testing),
            'mae': float(mean_absolute_error(target.loc[testing], predicted)),
            'r2': float(r2_score(target.loc[testing], predicted)),
            'mean_baseline_mae': float(mean_absolute_error(target.loc[testing],
                np.full(len(testing), target.loc[fitting].mean()))),
        }
        # Production estimators use all labeled data, after holdout evaluation.
        model.fit(players.loc[eligible_ids, ATTRS], target.loc[eligible_ids])
        models[role] = model
        print(f'{role}: holdout MAE {metrics[role]["mae"]:.2f}', flush=True)
    report = {
        'format_version': 2, 'model': 'RandomForestRegressor per eligible position',
        'target': 'FC27 overall rating (proxy for game-rated ability, not transfer success)',
        'features': ATTRS, 'players': len(players), 'sklearn_version': sklearn.__version__,
        'data_signature': data_signature(players), 'seed': 42,
        'split': '80/20 random player identity split, shared across all role models',
        'evaluation_train_ids': sorted(train_ids), 'evaluation_test_ids': sorted(test_ids),
        'roles': metrics,
        'limitations': 'Same-snapshot rating reconstruction, not future performance or transfer value prediction. '
                        'Secondary-position labels share the overall rating. Final models refit on all players; '
                        'live rankings are not held-out evaluation. No real-world success labels are available.',
    }
    Path(model_path).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({'models': models, 'report': report}, model_path, compress=3)
    Path(report_path).write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


def load_model(players, path=MODEL_PATH):
    # Only the bundled artifact is loaded; no user-supplied pickle uploads.
    import joblib
    import sklearn
    if not Path(path).exists():
        raise ValueError('Train the AI model first: python train_model.py')
    report = json.loads(REPORT_PATH.read_text(encoding='utf-8'))
    if report['sklearn_version'] != sklearn.__version__:
        raise ValueError('The installed scikit-learn version changed. Run python train_model.py again.')
    if report['data_signature'] != data_signature(players):
        raise ValueError('The player data changed. Run python train_model.py to retrain the AI model.')
    bundle = joblib.load(path)
    if bundle['report']['data_signature'] != report['data_signature']:
        raise ValueError('Model and training report do not match. Retrain the model.')
    return bundle


def predict(bundle, players, position):
    if players.empty:
        return np.array([], dtype=float)
    return np.clip(bundle['models'][position].predict(players[ATTRS]), 0, 100)
