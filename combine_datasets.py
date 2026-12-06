"""Matching helpers and CLI for the current FC27 + Transfermarkt player pool.

No shared ID is assumed. Only same-birth-date candidates can be accepted.
The CLI uses the bundled FC27 CSV and the Transfermarkt ZIP in --downloads.
"""
import argparse
from difflib import SequenceMatcher
from pathlib import Path
import re
import unicodedata
import zipfile

import numpy as np
import pandas as pd

ROOT = Path(__file__).parent
TM_ARCHIVE = '5.7M+ Records -Most Comprehensive Football Dataset.zip'
POSITION_MAP = {'GK': 'GK', 'CB': 'CB', 'LB': 'LB', 'RB': 'RB', 'LWB': 'LB', 'RWB': 'RB',
                'CDM': 'DM', 'CM': 'CM', 'CAM': 'AM', 'LM': 'LW', 'RM': 'RW',
                'LW': 'LW', 'RW': 'RW', 'ST': 'ST', 'CF': 'ST'}
# Explicit component composites for missing GK headline attributes only.
GK_COMPOSITES = {
    'pace': {'movement_acceleration': .5, 'movement_sprint_speed': .5},
    'shooting': {'attacking_finishing': .45, 'power_shot_power': .20, 'power_long_shots': .20, 'attacking_volleys': .05, 'mentality_penalties': .10},
    'passing': {'attacking_short_passing': .35, 'mentality_vision': .25, 'skill_long_passing': .20, 'attacking_crossing': .10, 'skill_curve': .05, 'skill_fk_accuracy': .05},
    'dribbling': {'skill_dribbling': .35, 'skill_ball_control': .30, 'movement_agility': .20, 'movement_balance': .15},
    'defending': {'defending_marking_awareness': .40, 'defending_standing_tackle': .30, 'defending_sliding_tackle': .15, 'mentality_interceptions': .15},
    'physical': {'power_strength': .45, 'power_stamina': .30, 'mentality_aggression': .15, 'power_jumping': .10},
}

def normalize(value):
    text = re.sub(r'\s*\(\d+\)\s*$', '', str(value or ''))
    text = ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(c))
    return ' '.join(''.join(c if c.isalnum() else ' ' for c in text).split())

def positions(value):
    return '|'.join(dict.fromkeys(POSITION_MAP[p.strip()] for p in str(value).split(',') if p.strip() in POSITION_MAP))

def read_member(archive, basename):
    with zipfile.ZipFile(archive) as z:
        members = [s for s in z.namelist() if Path(s).name == basename]
        if len(members) != 1:
            raise ValueError(f'Expected exactly one {basename} inside {archive.name}')
        with z.open(members[0]) as stream:
            return pd.read_csv(stream, keep_default_na=False, low_memory=False)

def name_similarity(fc_names, tm_names):
    best = 0.0
    for a in fc_names:
        for b in tm_names:
            if a and b:
                best = max(best, SequenceMatcher(None, a, b).ratio(),
                           SequenceMatcher(None, ' '.join(sorted(a.split())), ' '.join(sorted(b.split()))).ratio())
    return best

def choose_match(player, candidates):
    """Return candidate, method, similarity; reject ambiguous identity evidence."""
    fc_names = {normalize(player.get('short_name')), normalize(player.get('long_name'))} - {''}
    nation = normalize(player.get('nationality_name'))
    scored = []
    for candidate in candidates:
        tm_names = candidate['_names']
        exact = bool(fc_names & tm_names)
        nation_match = nation in candidate['_nations']
        # Reject a known nationality conflict even for exact names; dual nationality is split.
        if candidate['_nations'] and not nation_match:
            continue
        similarity = 1.0 if exact else name_similarity(fc_names, tm_names)
        if exact:
            method = 'same_dob_exact_name'
        elif similarity >= .90 and nation_match:
            method = 'same_dob_similar_name_nationality'
        else:
            method = 'review_only'
        scored.append((exact, similarity, str(candidate['player_id']), method, candidate))
    if not scored:
        return None, 'no_name_and_nationality_candidate', 0.0
    scored.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
    best = scored[0]
    if best[3] == 'review_only':
        return best[4], 'review_only', best[1]
    if len(scored) > 1 and ((best[0] and scored[1][0]) or (not best[0] and best[1]-scored[1][1] < .10)):
        return best[4], 'ambiguous_candidates', best[1]
    return best[4], best[3], best[1]

def attributes(row):
    result = {}
    derived = False
    for target in ['pace', 'shooting', 'passing', 'dribbling', 'defending', 'physical']:
        source = 'physic' if target == 'physical' else target
        raw = pd.to_numeric(row[source], errors='coerce')
        if pd.isna(raw):
            if 'GK' not in row['player_positions']:
                return None, 'missing_outfield_attributes'
            parts = [(pd.to_numeric(row[k], errors='coerce'), w) for k, w in GK_COMPOSITES[target].items()]
            if any(pd.isna(v) for v, _ in parts):
                return None, 'missing_goalkeeper_components'
            raw = sum(v * w for v, w in parts)
            derived = True
        result[target] = round(float(raw), 2)
    gk = [pd.to_numeric(row['goalkeeping_' + k], errors='coerce') for k in ['diving', 'handling', 'kicking', 'positioning', 'reflexes']]
    if any(pd.isna(v) for v in gk):
        return None, 'missing_goalkeeping_components'
    result['goalkeeping'] = round(float(np.mean(gk)), 2)
    if any(not 0 <= v <= 100 for v in result.values()):
        return None, 'attributes_out_of_range'
    return result, 'GK component composites' if derived else 'EA headline ratings'

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--downloads', type=Path, default=Path.home() / 'Downloads')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'data')
    parser.add_argument('--ratings-csv', type=Path, default=ROOT / 'data' / 'source' / 'fc27_players.csv')
    args = parser.parse_args()
    from combine_fc27 import build as build_current
    build_current(args.downloads, args.output_dir, args.ratings_csv)
