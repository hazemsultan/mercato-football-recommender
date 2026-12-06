"""CSV validation, Random Forest ratings, and constrained team optimization."""
from heapq import heappush, heapreplace
import numpy as np
import pandas as pd
from time import monotonic
from scipy.optimize import milp, Bounds, LinearConstraint, linear_sum_assignment
from scipy.sparse import coo_matrix

ATTRS = ['pace', 'shooting', 'passing', 'dribbling', 'defending', 'physical', 'goalkeeping']
POSITIONS = ('GK', 'CB', 'LB', 'RB', 'DM', 'CM', 'AM', 'LW', 'RW', 'ST')
FORMATIONS = {
    '4-3-3': ['GK', 'LB', 'CB', 'CB', 'RB', 'DM', 'CM', 'CM', 'LW', 'ST', 'RW'],
    '4-2-3-1': ['GK', 'LB', 'CB', 'CB', 'RB', 'DM', 'DM', 'LW', 'AM', 'RW', 'ST'],
    '4-4-2': ['GK', 'LB', 'CB', 'CB', 'RB', 'LW', 'CM', 'CM', 'RW', 'ST', 'ST'],
    '4-1-4-1': ['GK', 'LB', 'CB', 'CB', 'RB', 'DM', 'LW', 'CM', 'CM', 'RW', 'ST'],
    '4-4-1-1': ['GK', 'LB', 'CB', 'CB', 'RB', 'LW', 'CM', 'CM', 'RW', 'AM', 'ST'],
    '4-3-1-2': ['GK', 'LB', 'CB', 'CB', 'RB', 'CM', 'DM', 'CM', 'AM', 'ST', 'ST'],
    '4-1-2-1-2': ['GK', 'LB', 'CB', 'CB', 'RB', 'DM', 'CM', 'CM', 'AM', 'ST', 'ST'],
    '4-2-2-2': ['GK', 'LB', 'CB', 'CB', 'RB', 'DM', 'DM', 'AM', 'AM', 'ST', 'ST'],
    '3-4-3': ['GK', 'CB', 'CB', 'CB', 'LB', 'CM', 'CM', 'RB', 'LW', 'ST', 'RW'],
    '3-5-2': ['GK', 'CB', 'CB', 'CB', 'LB', 'CM', 'DM', 'CM', 'RB', 'ST', 'ST'],
    '3-4-2-1': ['GK', 'CB', 'CB', 'CB', 'LB', 'CM', 'CM', 'RB', 'AM', 'AM', 'ST'],
    '5-3-2': ['GK', 'LB', 'CB', 'CB', 'CB', 'RB', 'CM', 'DM', 'CM', 'ST', 'ST'],
}
REQUIRED = ['player_id', 'name', 'age', 'club', 'nationality', 'positions', 'market_value_eur'] + ATTRS
METADATA = ['transfermarkt_id', 'birth_date', 'valuation_date', 'ratings_date', 'age_as_of',
            'market_value_source', 'rating_source', 'attribute_method', 'match_method', 'name_similarity',
            'name_source',
            'ea_id', 'ea_name', 'ea_club', 'ea_overall', 'ea_league', 'ea_positions', 'edition',
            'valuation_age_days', 'transfermarkt_club']

def load_players(source):
    df = pd.read_csv(source, dtype={'player_id': str}, keep_default_na=False)
    missing = set(REQUIRED) - set(df.columns)
    if missing:
        raise ValueError('Missing CSV columns: ' + ', '.join(sorted(missing)))
    df = df[REQUIRED + [col for col in METADATA if col in df.columns]].copy()
    if df.empty:
        raise ValueError('CSV must contain at least one player.')
    if len(df) > 50000:
        raise ValueError('Please use at most 50,000 players for this local app.')
    for col in ['player_id', 'name', 'club', 'nationality', 'positions']:
        df[col] = df[col].astype(str).str.strip()
        if df[col].eq('').any():
            raise ValueError(f'{col} must not be empty.')
    if df.player_id.duplicated().any():
        raise ValueError('player_id must be unique: use the same ID for all positions of a player.')
    df['positions'] = df.positions.str.upper().str.replace(' ', '', regex=False)
    if not df.positions.map(lambda s: bool(s) and set(s.split('|')) <= set(POSITIONS)).all():
        raise ValueError('Positions must use supported codes separated by | (for example CM|AM).')
    for col in ['age', 'market_value_eur'] + ATTRS:
        df[col] = pd.to_numeric(df[col], errors='coerce')
        if not np.isfinite(df[col]).all():
            raise ValueError(f'{col} must contain finite numbers.')
    if not df.age.between(15, 55).all() or not (df.age % 1 == 0).all():
        raise ValueError('age must be a whole number from 15 to 55.')
    if not df.market_value_eur.between(0, 1_000_000_000).all() or not (df.market_value_eur % 1 == 0).all():
        raise ValueError('market_value_eur must be whole euros between 0 and 1 billion.')
    if not df[ATTRS].apply(lambda s: s.between(0, 100)).all().all():
        raise ValueError('Football attributes must be from 0 to 100.')
    df['market_value_eur'] = df.market_value_eur.astype('int64')
    return df.set_index('player_id', drop=False)

def eligible(row, position):
    return position in row.positions.split('|')

from functools import lru_cache

@lru_cache(maxsize=1)
def _default_model(model_stamp, report_stamp, data_stamp):
    from ml_model import load_model, load_players, ROOT
    return load_model(load_players(ROOT / 'data' / 'combined_players.csv'))

def score(df, position):
    from ml_model import MODEL_PATH, REPORT_PATH, ROOT, predict
    bundle = _default_model(MODEL_PATH.stat().st_mtime_ns, REPORT_PATH.stat().st_mtime_ns,
                            (ROOT / 'data' / 'combined_players.csv').stat().st_mtime_ns)
    return predict(bundle, df, position)

def slots(formation):
    return {f'{i+1:02d} {p}': p for i, p in enumerate(FORMATIONS[formation])}

def validate_team(df, slot_map, team, budget, complete=False):
    if complete and set(team) != set(slot_map):
        return False
    if len(set(team.values())) != len(team):
        return False
    if any(s not in slot_map or pid not in df.index or not eligible(df.loc[pid], slot_map[s]) for s, pid in team.items()):
        return False
    return sum(int(df.loc[p, 'market_value_eur']) for p in team.values()) <= budget

def optimize(df, slot_map, budget, locked=None, scorer=None, strategy='rating', min_rating=0):
    """Maximize ratings or spending; return only a verified valid XI."""
    if strategy not in ('rating', 'spend'):
        raise ValueError('Unknown squad build strategy.')
    locked = dict(locked or {})
    if not validate_team(df, slot_map, locked, budget):
        return None, 'Existing picks are invalid or exceed the budget.'
    scoring = scorer or score
    if min_rating:
        for slot, pid in locked.items():
            rating = float(np.round(scoring(df.loc[[pid]], slot_map[slot])[0], 2))
            if rating < min_rating:
                return None, (f'{df.at[pid, "name"]} is protected at {slot} with a rating of {rating:.2f}. '
                              f'Unprotect this player or lower the minimum AI rating ({min_rating:g}).')
    remaining = {s: p for s, p in slot_map.items() if s not in locked}
    if not remaining:
        return locked, 'The existing complete XI is valid.'
    pool = df[~df.index.isin(locked.values())]
    eligibility = pool.positions.str.split('|')
    role_pools = {pos: pool.index[eligibility.map(lambda values: pos in values)] for pos in set(remaining.values())}
    ratings_by_position = {}
    costs = pool.market_value_eur.to_dict()
    for pos, ids in role_pools.items():
        values = np.asarray(scoring(pool.loc[ids], pos)) if len(ids) else np.array([])
        if min_rating:
            allowed = np.round(values, 2) >= min_rating
            ids, values = ids[allowed], values[allowed]
            if not len(ids):
                return None, f'No eligible {pos} meets the minimum AI rating of {min_rating:g} with these filters.'
        # With k open slots, at most k-1 other players can be in use.
        # A candidate behind k equal-price, higher-rated alternatives in
        # this role can always be replaced without changing total spending.
        ranked = pd.DataFrame({'cost': pool.loc[ids, 'market_value_eur'], 'rating': values}, index=ids)
        ranked = ranked.sort_values(['cost', 'rating'], ascending=[True, False], kind='stable')
        k = len(remaining)
        ranked = ranked[ranked.groupby('cost', sort=False).cumcount() < k]
        if strategy == 'rating':
            # In price order, k equally good or better affordable substitutes
            # also suffice. Keep the running k best earlier ratings.
            best = []
            keep = []
            for rating in ranked.rating:
                useful = len(best) < k or rating > best[0]
                keep.append(useful)
                if len(best) < k:
                    heappush(best, rating)
                elif useful:
                    heapreplace(best, rating)
            ranked = ranked.loc[keep]
        role_pools[pos] = ranked.index
        ratings_by_position[pos] = ranked.rating.to_dict()
    pairs = [(s, pid, pos) for s, pos in remaining.items() for pid in role_pools[pos]]
    if not pairs or any(not any(t[0] == s for t in pairs) for s in remaining):
        return None, 'No eligible player is available for at least one remaining slot.'
    slot_ids = list(remaining)
    player_ids = list(dict.fromkeys(pid for _, pid, _ in pairs))
    sr = {s: i for i, s in enumerate(slot_ids)}
    pr = {p: len(sr)+i for i, p in enumerate(player_ids)}
    # A fast minimum-cost assignment provides a valid reserve XI before the timed solve.
    # Unlike picking the cheapest player independently per role, this enforces uniqueness.
    assignment_cost = np.full((len(slot_ids), len(player_ids)), np.inf)
    for s, pid, _ in pairs:
        assignment_cost[sr[s], pr[pid] - len(sr)] = costs[pid]
    try:
        assigned_rows, assigned_columns = linear_sum_assignment(assignment_cost)
    except ValueError:
        return None, 'Not enough distinct eligible players to fill every remaining slot.'
    if len(assigned_rows) != len(slot_ids):
        return None, 'Not enough distinct eligible players to fill every remaining slot.'
    fallback = {**locked, **{slot_ids[i]: player_ids[j] for i, j in zip(assigned_rows, assigned_columns)}}
    minimum_cost = sum(int(df.loc[pid, 'market_value_eur']) for pid in fallback.values())
    if not validate_team(df, slot_map, fallback, budget, complete=True):
        return None, f'No valid XI fits this budget and player pool. Minimum required budget: €{minimum_cost / 1e6:,.2f}m.'
    fallback_message = ('The exact optimizer did not finish with a usable squad. Showing a rating- and budget-guided fallback XI. '
                        'The highest rating or maximum spending is not proven.')
    # Score each role in one operation instead of rebuilding a DataFrame for every variable.
    def objective_key(picks):
        value = sum(int(costs[pid]) for s, pid in picks.items() if s not in locked)
        rating = round(sum(ratings_by_position[slot_map[s]][pid] for s, pid in picks.items() if s not in locked), 8)
        return (value, rating) if strategy == 'spend' else (rating, value)

    # Fast assignments trade off quality and cost; the cheapest XI is only a seed.
    rating_matrix = np.full_like(assignment_cost, np.inf)
    for s, pid, pos in pairs:
        rating_matrix[sr[s], pr[pid] - len(sr)] = -ratings_by_position[pos][pid]
    candidates = [fallback]
    for penalty in (0., .01, .03, .1, .3, 1., 3., 10., 30., 100., 1000.):
        utility = rating_matrix if penalty == 0 else rating_matrix + penalty * (assignment_cost / 1e6)
        ar, ac = linear_sum_assignment(utility)
        proposal = {**locked, **{slot_ids[i]: player_ids[j] for i, j in zip(ar, ac)}}
        if validate_team(df, slot_map, proposal, budget, complete=True):
            candidates.append(proposal)
    role_arrays = {pos: (np.array(list(ids), dtype=object),
                         np.array([costs[pid] for pid in ids], dtype=np.int64),
                         np.array([ratings_by_position[pos][pid] for pid in ids]))
                   for pos, ids in role_pools.items()}
    for seed in sorted(candidates, key=objective_key, reverse=True)[:4]:
        proposal = dict(seed)
        for _ in range(64):
            current_key = objective_key(proposal)
            best_key, best_change = current_key, None
            spent = sum(int(df.loc[pid, 'market_value_eur']) for pid in proposal.values())
            used = set(proposal.values())
            for s, pos in remaining.items():
                pid = proposal[s]
                ids, values, ratings = role_arrays[pos]
                affordable = (values <= budget - spent + costs[pid]) & ~np.isin(ids, list(used - {pid}))
                choices = np.flatnonzero(affordable)
                if not len(choices):
                    continue
                order = np.lexsort((ratings[choices], values[choices])) if strategy == 'spend' else np.lexsort((values[choices], ratings[choices]))
                new_pid = ids[choices[order[-1]]]
                replacement = dict(proposal, **{s: new_pid})
                key = objective_key(replacement)
                if key > best_key:
                    best_key, best_change = key, (s, new_pid)
            if best_change is None:
                break
            proposal[best_change[0]] = best_change[1]
        if objective_key(proposal) > objective_key(fallback):
            fallback = proposal
    assert validate_team(df, slot_map, fallback, budget, complete=True)
    n = len(pairs)
    rows = [sr[s] for s, _, _ in pairs] + [pr[p] for _, p, _ in pairs] + [len(sr)+len(pr)] * n
    columns = list(range(n)) * 3
    prices_eur = np.asarray([costs[p] for _, p, _ in pairs], dtype=float)
    data = np.r_[np.ones(2*n), prices_eur]
    a = coo_matrix((data, (rows, columns)), shape=(len(sr)+len(pr)+1, n)).tocsc()
    rating_objective = [-ratings_by_position[pos][pid] for _, pid, pos in pairs]
    left = budget - sum(int(df.loc[p, 'market_value_eur']) for p in locked.values())
    lower = np.r_[np.ones(len(sr)), np.zeros(len(pr)), -np.inf]
    upper = np.r_[np.ones(len(sr)), np.ones(len(pr)), left]

    def solve_for_rating(seed, target_cost, fixed_spend, seconds):
        # For any price penalty, independently choosing the best adjusted
        # rating per slot gives an upper bound (it even permits duplicates).
        # Drop an assignment only if forcing it cannot match the valid seed.
        scores = -np.asarray(rating_objective)
        prices = prices_eur / 1e6
        slot_index = np.asarray(rows[:n])
        seed_score = sum(ratings_by_position[pos][seed[s]] for s, pos in remaining.items())
        viable = np.ones(n, dtype=bool)
        penalties = [0., .0025, .005, .01, .02, .04, .08, .16, .32, .64, 1.28, 2.56, 5.12]
        if fixed_spend:
            penalties += [-v for v in penalties[1:]]
        for penalty in penalties:
            adjusted = scores - penalty * prices
            maxima = np.full(len(sr), -np.inf)
            np.maximum.at(maxima, slot_index, adjusted)
            bound = maxima.sum() + penalty * (target_cost / 1e6)
            viable &= bound + adjusted - maxima[slot_index] >= seed_score - 1e-7
        indices = np.flatnonzero(viable)
        lo, hi = lower.copy(), upper.copy()
        hi[-1] = target_cost
        if fixed_spend:
            lo[-1] = target_cost
        result = milp(-scores[indices], integrality=np.ones(len(indices)), bounds=Bounds(0, 1),
                      constraints=LinearConstraint(a[:, indices], lo, hi),
                      options={'time_limit': seconds, 'mip_rel_gap': 0})
        if result.x is not None and len(result.x) == len(indices):
            expanded = np.zeros(n)
            expanded[indices] = result.x
            result.x = expanded
        return result

    started = monotonic()
    result = None
    if strategy == 'rating':
        result = solve_for_rating(fallback, left, False, 20)
    elif objective_key(fallback)[0] < left:
        result = milp(-prices_eur, integrality=np.ones(len(pairs)), bounds=Bounds(0, 1),
                      constraints=LinearConstraint(a, lower, upper),
                      options={'time_limit': 15, 'mip_rel_gap': 0})
    team = fallback
    using_fallback = True
    if result is not None and result.x is not None:
        solved = {**locked, **{s: pid for (s, pid, _), x in zip(pairs, result.x) if x > .5}}
        if validate_team(df, slot_map, solved, budget, complete=True) and objective_key(solved) >= objective_key(fallback):
            team = solved
            using_fallback = False
    if strategy == 'spend':
        chosen_spend = sum(int(costs[pid]) for s, pid in team.items() if s not in locked)
        spend_proven = chosen_spend == left or (not using_fallback and result.status == 0)
        tie_proven = False
        remaining_time = 20 - (monotonic() - started)
        if remaining_time > .1:
            # Fix the first objective exactly; improve ratings only at the same spending.
            secondary = solve_for_rating(team, chosen_spend, True, remaining_time)
            if secondary.x is not None:
                candidate = {**locked, **{s: pid for (s, pid, _), x in zip(pairs, secondary.x) if x > .5}}
                if (validate_team(df, slot_map, candidate, budget, complete=True)
                        and sum(int(costs[pid]) for s, pid in candidate.items() if s not in locked) == chosen_spend):
                    def quality(picks):
                        return sum(ratings_by_position[slot_map[s]][pid] for s, pid in picks.items() if s not in locked)
                    if quality(candidate) >= quality(team) - 1e-8:
                        team = candidate
                        tie_proven = secondary.status == 0
        message = ('Maximum possible spending within this budget, pool and locked picks.' if spend_proven else
                   'Valid high-spending XI found; maximum spending is not proven.')
        if using_fallback:
            message += ' Used the fallback squad as the starting XI for the rating tie-break.'
        message += (' Highest total rating among squads at that spending.' if tie_proven else
                    ' The rating tie-break is not proven optimal.')
        return team, message
    if using_fallback:
        return fallback, fallback_message
    return team, ('Optimal XI for these scores, filters and locked picks.' if result.status == 0
                  else 'Valid XI found before the time limit; optimality is not proven.')
