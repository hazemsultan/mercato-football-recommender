"""Prepare the supplied FC27 ratings CSV with dated local Transfermarkt prices."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import numpy as np
import pandas as pd
from combine_datasets import normalize, choose_match, attributes, positions, read_member, TM_ARCHIVE
from engine import load_players

ROOT = Path(__file__).parent
FC27_SOURCE = ROOT / 'data' / 'source' / 'fc27_players.csv'


def adapt_player(row):
    full = ' '.join(str(row[k]).strip() for k in ('first_name', 'last_name')).strip()
    primary = row['position'].strip()
    roles = ', '.join([primary] + row['alternate_positions'].split())
    adapted = dict(row, short_name=row['common_name'].strip() or full, long_name=full,
                   nationality_name=row['nationality'], player_positions=roles,
                   physic=row['physicality'], defending_marking_awareness=row['defending_awareness'])
    if primary == 'GK':
        # EA's six GK headline columns mean DIV/HAN/KIC/REF/SPD/POS, not outfield skills.
        for col in ('pace', 'shooting', 'passing', 'dribbling', 'defending', 'physic'):
            adapted[col] = np.nan
    return adapted


def build(downloads, output_dir, source=FC27_SOURCE):
    source, output_dir = Path(source), Path(output_dir)
    fc = pd.read_csv(source, keep_default_na=False, low_memory=False)
    required = {'player_id', 'common_name', 'first_name', 'last_name', 'overall_rating', 'position',
                'alternate_positions', 'club', 'league', 'nationality', 'gender', 'birthdate',
                'snapshot_date', 'edition', 'physicality', 'defending_awareness'}
    if not required <= set(fc):
        raise ValueError('Missing FC27 columns: ' + ', '.join(sorted(required - set(fc))))
    if set(fc.edition) != {'fc27'}:
        raise ValueError('Expected the supplied FC27 edition.')
    if fc.player_id.duplicated().any():
        raise ValueError('Duplicate EA player IDs need resolution.')
    fc['player_id'] = fc.player_id.astype(str)
    tm_path = Path(downloads) / TM_ARCHIVE
    tm, mv = read_member(tm_path, 'player_profiles.csv'), read_member(tm_path, 'player_latest_market_value.csv')
    for frame in (tm, mv):
        frame['player_id'] = frame.player_id.astype(str)
        if frame.player_id.duplicated().any():
            raise ValueError('Duplicate Transfermarkt source IDs need resolution.')
    mv['_date'] = pd.to_datetime(mv.date_unix, errors='coerce')
    values = mv.set_index('player_id').to_dict('index')
    by_dob = defaultdict(list)
    for row in tm.to_dict('records'):
        row['_names'] = {normalize(row['player_name']), normalize(row['name_in_home_country']),
                         normalize(row['player_slug'].replace('-', ' '))} - {''}
        row['_nations'] = {normalize(n) for n in re.split(r'\s{2,}|[,;|]', row['citizenship']) if n.strip()}
        by_dob[row['date_of_birth']].append(row)
    rows, audits = [], []
    for raw in fc.to_dict('records'):
        p = adapt_player(raw)
        audit = dict(ea_id=p['player_id'], ea_name=p['short_name'], birth_date=p['birthdate'],
                     transfermarkt_id='', match_method='', name_similarity=0., status='unmatched')
        audits.append(audit)
        # The existing Transfermarkt profile pool is men's football only.
        if p['gender'] != "Men's Football":
            audit['status'] = 'outside_transfermarkt_gender_coverage'
            continue
        match, method, similarity = choose_match(p, by_dob.get(p['birthdate'], []))
        audit.update(transfermarkt_id=match['player_id'] if match else '',
                     match_method=method, name_similarity=round(similarity, 4))
        if method not in {'same_dob_exact_name', 'same_dob_similar_name_nationality'}:
            audit['status'] = 'needs_review' if match else 'unmatched'
            continue
        v = values.get(match['player_id'], {})
        value = pd.to_numeric(v.get('value'), errors='coerce')
        reference = pd.to_datetime(p['snapshot_date'], errors='coerce')
        birthday = pd.to_datetime(p['birthdate'], errors='coerce')
        date = v.get('_date', pd.NaT)
        age = reference.year-birthday.year-((reference.month, reference.day) < (birthday.month, birthday.day)) if pd.notna(reference) and pd.notna(birthday) else -1
        pos = positions(p['player_positions'])
        rating = pd.to_numeric(p['overall_rating'], errors='coerce')
        attrs, method_attrs = attributes(p)
        reason = ''
        if pd.isna(value) or value <= 0:
            reason = 'missing_or_zero_market_value'
        elif not np.isfinite(value) or value % 1 or value > 1_000_000_000:
            reason = 'invalid_market_value'
        elif pd.isna(reference) or pd.isna(date) or date > reference:
            reason = 'invalid_or_future_valuation'
        elif not pos or not 15 <= age <= 55:
            reason = 'invalid_position_or_age'
        elif not p['club'].strip() or normalize(p['club']) in {'retired', 'without club', 'career break'} or match['date_of_death']:
            reason = 'inactive_or_without_club'
        elif pd.isna(rating) or not 0 <= rating <= 100:
            reason = 'invalid_overall_rating'
        elif attrs is None:
            reason = method_attrs
        if reason:
            audit['status'] = reason
            continue
        audit['status'] = 'included'
        rows.append(dict(player_id='tm_' + match['player_id'], name=p['short_name'], age=age,
                         club=p['club'], nationality=p['nationality'], positions=pos, market_value_eur=int(value),
                         **attrs, transfermarkt_id=match['player_id'], ea_id=p['player_id'],
                         birth_date=p['birthdate'], valuation_date=date.date().isoformat(),
                         valuation_age_days=(reference-date).days, ratings_date=p['snapshot_date'],
                         age_as_of=p['snapshot_date'], market_value_source='Transfermarkt estimate',
                         rating_source='User-supplied EA FC27 ratings CSV', edition='fc27',
                         attribute_method='GK component composites' if p['position'] == 'GK' else 'FC27 headline ratings',
                         match_method=method, name_similarity=round(similarity, 4), ea_name=p['long_name'],
                         ea_club=p['club'], ea_overall=int(rating), ea_league=p['league'],
                         ea_positions=p['player_positions'], transfermarkt_club=match['current_club_name'],
                         name_source='FC27 common name or first + last name'))
    combined = pd.DataFrame(rows)
    if combined.empty:
        raise ValueError('No reliable positive-valued FC27 matches found.')
    duplicate_ids = set(combined.loc[combined.player_id.duplicated(keep=False), 'transfermarkt_id'])
    combined = combined[~combined.transfermarkt_id.isin(duplicate_ids)]
    for audit in audits:
        if audit['status'] == 'included' and audit['transfermarkt_id'] in duplicate_ids:
            audit['status'] = 'ambiguous_multiple_ea_players'
    combined = combined.sort_values(['ea_overall', 'market_value_eur', 'player_id'], ascending=[False, False, True]).reset_index(drop=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    # Validate the complete schema before replacing any live data files.
    import io
    load_players(io.StringIO(combined.to_csv(index=False)))
    audit_frame = pd.DataFrame(audits)
    report = dict(ratings_edition='fc27', ea_source_rows=len(fc), transfermarkt_profile_rows=len(tm),
                  valuation_rows=len(mv), combined_players=len(combined), status_counts=dict(Counter(audit_frame.status)),
                  match_methods_included=combined.match_method.value_counts().to_dict(),
                  position_counts={role: int(combined.positions.str.split('|').map(lambda r: role in r).sum()) for role in set('|'.join(combined.positions).split('|'))},
                  ratings_dates=sorted(combined.ratings_date.unique()), valuation_date_min=combined.valuation_date.min(),
                  valuation_date_max=combined.valuation_date.max(), stale_valuation_rows=int((combined.valuation_age_days > 365).sum()),
                  valuation_policy='Retain positive dated historical estimates on/before ratings snapshot; no recency guarantee. The older Transfermarkt pool is not refreshed.',
                  goalkeeper_composite_rows=int((combined.attribute_method == 'GK component composites').sum()),
                  source_files={source.name: hashlib.sha256(source.read_bytes()).hexdigest(), tm_path.name: hashlib.sha256(tm_path.read_bytes()).hexdigest()})
    combined.to_csv(output_dir / 'combined_players.csv', index=False, encoding='utf-8')
    audit_frame.to_csv(output_dir / 'matching_audit.csv', index=False, encoding='utf-8')
    (output_dir / 'merge_report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
    return combined, audit_frame, report


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--downloads', type=Path, default=Path.home() / 'Downloads')
    parser.add_argument('--ratings-csv', type=Path, default=FC27_SOURCE)
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'data')
    args = parser.parse_args()
    build(args.downloads, args.output_dir, args.ratings_csv)
