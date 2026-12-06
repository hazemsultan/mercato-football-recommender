from pathlib import Path
import hashlib
import io
import base64
import pandas as pd
import streamlit as st
from engine import ATTRS, POSITIONS, FORMATIONS, load_players, slots, optimize
from pitch import render_pitch, interactive_pitch
from recommendation_cards import render_recommendations
from comparison_chart import attribute_chart
from ml_model import load_model, predict, MODEL_PATH, REPORT_PATH

st.set_page_config(page_title='Mercato | Football squad builder', page_icon='⚽', layout='wide')
logo_mark = base64.b64encode((Path(__file__).parent / 'assets' / 'mercato-mark.png').read_bytes()).decode('ascii')
st.html(f'''<style>
.mercato-brand {{display:flex; justify-content:center; align-items:center; gap:10px;
 margin:0 auto 1.25rem; padding:12px 0; max-width:100%; background:transparent; color:inherit;}}
.mercato-brand img {{width:78px; height:78px; object-fit:contain;
 background:transparent; border:0; border-radius:0;}}
.mercato-wordmark {{font-family:Arial,Helvetica,sans-serif; font-size:clamp(28px,4.8vw,44px);
 font-weight:900; letter-spacing:-1.3px; line-height:1; color:inherit;}}
@media(max-width:420px) {{.mercato-brand img {{width:58px; height:58px;}}}}
</style><div class="mercato-brand" role="img" aria-label="Mercato">
<img src="data:image/png;base64,{logo_mark}" alt=""><span class="mercato-wordmark">MERCATO</span></div>''')

combined_path = Path(__file__).parent / 'data' / 'combined_players.csv'

@st.cache_resource(show_spinner=False, max_entries=1)
def load_catalogue(path, stamp):
    raw = path.read_bytes()
    frame = load_players(io.BytesIO(raw))
    labels = {p.player_id: f'{p.name} · {p.positions} · €{p.market_value_eur / 1e6:,.2f}m · {p.player_id}'
              for p in frame.itertuples(index=False)}
    return frame, hashlib.sha256(raw).hexdigest(), labels

try:
    players, fingerprint, player_labels = load_catalogue(combined_path, combined_path.stat().st_mtime_ns)
except FileNotFoundError:
    st.error('The combined dataset is missing. Restore data/combined_players.csv to run the app.')
    st.stop()
except (ValueError, UnicodeError, pd.errors.ParserError) as exc:
    st.error(f'Could not load CSV: {exc}')
    st.stop()


if st.session_state.get('dataset') != fingerprint:
    st.session_state.dataset = fingerprint
    st.session_state.team = {}
    st.session_state.manual_picks = {}
    # Discard player-dependent widgets when replacing the dataset.
    for key in ['comparison', 'pick_player', 'recommend_price', 'recommend_nationalities', 'recommend_leagues', 'recommend_clubs', 'build_nationalities', 'build_leagues', 'build_clubs']:
        st.session_state.pop(key, None)

@st.cache_resource(show_spinner=False, max_entries=1)
def role_ratings(data_key, model_stamp, report_stamp, _players):
    model = load_model(_players)
    roles = _players.positions.str.split('|')
    ratings = {}
    for position in POSITIONS:
        pool = _players[roles.map(lambda values: position in values)]
        # Rank and optimize using the same two-decimal predictions shown on the cards.
        ratings[position] = pd.Series(predict(model, pool, position), index=pool.index).round(2)
    return ratings

try:
    ratings = role_ratings(fingerprint, MODEL_PATH.stat().st_mtime_ns if MODEL_PATH.exists() else 0,
                            REPORT_PATH.stat().st_mtime_ns if REPORT_PATH.exists() else 0, players)
except (ValueError, ImportError, OSError) as exc:
    st.error(f'Random Forest model unavailable: {exc}')
    st.info('Restore the bundled model or run: python train_model.py')
    st.stop()

def ai_score(frame, position):
    return ratings[position].loc[frame.index].to_numpy()

def filtered_players(section):
    pool = players
    has_price = section == 'recommend'
    has_league = 'ea_league' in players.columns
    columns = iter(st.columns(3 + int(has_price) + int(has_league)))
    age_column = next(columns)
    if has_price:
        price_column = next(columns)
    nation_column = next(columns)
    if has_league:
        league_column = next(columns)
        league_names = sorted(name for name in players.ea_league.dropna().unique() if name)
        leagues = league_column.multiselect('League', league_names, key=f'{section}_leagues')
        if leagues:
            pool = players[players.ea_league.isin(leagues)]
    club_column = next(columns)
    age = age_column.slider('Age range', 15, 55, (15, 55), key=f'{section}_age')
    nations = nation_column.multiselect('Nationalities', sorted(players.nationality.unique()), key=f'{section}_nationalities')
    club_options = sorted(pool.club.unique())
    club_key = f'{section}_clubs'
    selected_clubs = st.session_state.get(club_key, [])
    valid_clubs = [club for club in selected_clubs if club in club_options]
    if valid_clubs != selected_clubs:
        st.session_state[club_key] = valid_clubs
    clubs = club_column.multiselect('Clubs', club_options, key=club_key)
    filtered = pool[pool.age.between(*age)]
    if has_price:
        maximum_m = float(max(1, (int(players.market_value_eur.max()) + 999_999) // 1_000_000))
        price = price_column.slider('Price range', 0.0, maximum_m, (0.0, maximum_m),
                                    step=0.01, format='€%.2fm', key='recommend_price')
        filtered = filtered[filtered.market_value_eur.between(round(price[0] * 1e6), round(price[1] * 1e6))]
    if nations:
        filtered = filtered[filtered.nationality.isin(nations)]
    if clubs:
        filtered = filtered[filtered.club.isin(clubs)]
    st.caption(f'{len(filtered):,} of {len(players):,} players match this tab’s filters.')
    return filtered

def label(pid):
    return player_labels[pid]

def display_frame(df, position, scorer=ai_score):
    out = df[['name', 'age', 'club', 'nationality', 'positions', 'market_value_eur'] + ATTRS].copy()
    if position is not None:
        out.insert(0, 'ai_estimated_fc27_rating', scorer(df, position).round(2))
    for col in ['valuation_date', 'ratings_date', 'age_as_of', 'attribute_method', 'ea_league']:
        if col in df.columns:
            out[col] = df[col]
    if position is not None:
        out['value_score_per_€m'] = (out.ai_estimated_fc27_rating / (out.market_value_eur / 1e6).replace(0, float('nan'))).round(2)
        return out.sort_values(['ai_estimated_fc27_rating', 'market_value_eur'], ascending=[False, True])
    return out

recommend, compare, build = st.tabs(['Recommendations', 'Compare players', 'Build your XI'])

@st.fragment
def show_recommendations():
    recommendation_pool = filtered_players('recommend')
    position = st.selectbox('Recommend for position', list(POSITIONS))
    candidates = recommendation_pool[recommendation_pool.positions.map(lambda value: position in value.split('|')).astype(bool)]
    ranked = display_frame(candidates, position, ai_score).head(5)
    st.subheader(f'Top {len(ranked)} · {position}')
    st.caption(f'{len(candidates):,} eligible players match your filters. Ranked by Random Forest estimated FC27 rating; lower value breaks ties.')
    if ranked.empty:
        st.info('No players match this role and the current filters.')
    else:
        st.html(render_recommendations(ranked, position))

with recommend:
    show_recommendations()

with compare:
    st.subheader('Compare players')
    comparison_mode = st.selectbox('Compare for position', ['All positions'] + list(POSITIONS), key='comparison_position')
    comparison_position = None if comparison_mode == 'All positions' else comparison_mode
    comparison_pool = (players if comparison_position is None else
                       players[players.positions.map(lambda roles: comparison_position in roles.split('|')).astype(bool)])
    previous_comparison = st.session_state.get('comparison', [])
    retained_comparison = [pid for pid in previous_comparison if pid in comparison_pool.index]
    if retained_comparison != previous_comparison:
        st.session_state.comparison = retained_comparison
        st.info(f'Removed selected players who are not eligible for {comparison_position}.')
    st.caption(f'{len(comparison_pool):,} players available' + (f' for {comparison_position}.' if comparison_position else ' across all positions.'))
    comparison = st.multiselect('Compare up to four players', list(comparison_pool.index), format_func=label, max_selections=4, key='comparison')
    if comparison:
        # Preserve selection order so card and chart colors stay attached to the same player.
        compared = display_frame(players.loc[comparison], comparison_position).loc[comparison]
        st.caption('Each player has a matching color in the cards and chart. BEST marks the highest attribute among your selections, including ties. ' +
                   ('All positions: compare attributes and market values directly. Choose a position to include AI ratings.' if comparison_position is None else
                    'All selected players are eligible for this position. AI ratings use the selected position.'))
        st.html(render_recommendations(compared, comparison_position, comparison=True))
        st.subheader('Attributes side by side')
        st.altair_chart(attribute_chart(compared), width='stretch')
        with st.expander('View full comparison data', expanded=False):
            st.caption('IDs identify columns.' + (' Value score is AI rating per €1m; zero-cost values show blank.' if comparison_position is not None else ' All positions compares source attributes without a selected-position rating.'))
            st.dataframe(compared.T.astype(str), width='stretch')
    else:
        st.info('Choose up to four players to compare their market values and attributes. Select a specific position if you also want AI ratings.')

@st.fragment
def squad_builder():
    build_pool = filtered_players('build')
    formation = st.selectbox('Formation', list(FORMATIONS))
    if formation.startswith('3-'):
        st.caption('LB and RB fill the wide wing-back slots in formations with three centre-backs.')
    slot_map = slots(formation)
    if st.session_state.get('formation') != formation:
        st.session_state.formation = formation
        st.session_state.team = {}
        st.session_state.manual_picks = {}
    budget_m = st.number_input('Total transfer budget', min_value=0.0, max_value=11000.0, value=120.0, step=5.0, help='Enter your budget in millions of euros.')
    build_strategy = st.radio('Auto-build strategy', ['Highest total rating', 'Use as much budget as possible'],
                              horizontal=True, key='build_strategy')
    strategy = 'spend' if build_strategy == 'Use as much budget as possible' else 'rating'
    if strategy == 'spend':
        st.caption('Maximizes total market value without exceeding your budget, then uses ratings to break spending ties. This can select lower-rated, more expensive players. An exact budget match may not exist.')
    else:
        st.caption('Selects the highest combined AI rating within your budget. The XI can have money left over.')
    min_rating = st.slider('Minimum rating per player', 0, 100, 0, key='build_min_rating',
                           help='Applies to auto-build in each assigned position, including protected players. Set to 0 for any rating.')
    squad_scorer = ai_score
    squad_rating_label = 'AI estimated FC27 rating'
    squad_rating_column = 'ai_estimated_fc27_rating'
    st.caption('Ratings throughout the app use Random Forest estimated FC27 overall ratings.')
    budget = round(budget_m * 1_000_000)
    team = st.session_state.team
    manual_picks = {s: pid for s, pid in st.session_state.get('manual_picks', {}).items()
                    if s in slot_map and team.get(s) == pid}
    st.session_state.manual_picks = manual_picks
    spent = sum(int(players.loc[p, 'market_value_eur']) for p in team.values())
    a, b, c = st.columns(3)
    a.metric('Players', f'{len(team)} / 11')
    b.metric('Total value', f'€{spent / 1e6:,.2f}m')
    c.metric('Remaining budget', f'€{(budget - spent) / 1e6:,.2f}m')
    if spent > budget:
        st.error('Your budget is below the value of your current picks. Remove or replace players to return within budget.')
    elif len(team) == 11:
        st.success('Complete XI: formation filled, unique players, within budget.')
    st.caption('Changing formation clears the XI. Changing filters keeps existing picks. Team state lasts for this browser session; download your XI to save it.')
    rows = []
    for s, pos in slot_map.items():
        pid = team.get(s)
        rows.append({'slot': s, 'player_id': pid or '', 'name': players.loc[pid, 'name'] if pid else '— Empty —',
                     'market_value_eur': int(players.loc[pid, 'market_value_eur']) if pid else 0,
                     squad_rating_column: round(float(squad_scorer(players.loc[[pid]], pos)[0]), 2) if pid else None})
    team_table = pd.DataFrame(rows)
    if team:
        selected_ratings = team_table[squad_rating_column].dropna()
        st.caption(f'Total AI rating: {selected_ratings.sum():.2f} · Average AI rating: {selected_ratings.mean():.2f} · '
                   f'Lowest selected rating: {selected_ratings.min():.2f}')
    view = st.radio('Squad view', ['Pitch', 'List'], horizontal=True, key='squad_view')
    squad_panel, editor = st.columns([2.2, 1], gap='large')
    def slot_choices(slot):
        pos = slot_map[slot]
        current = team.get(slot)
        available = budget - spent + (int(players.at[current, 'market_value_eur']) if current else 0)
        choices = build_pool.loc[build_pool.index.isin(ratings[pos].index)
                                 & ~build_pool.index.isin(team.values())
                                 & (build_pool.market_value_eur <= available), ['market_value_eur']].copy()
        choices['rating'] = ai_score(choices, pos).round(2)
        return available, choices

    def add_pick(slot, pid):
        team[slot] = pid
        manual_picks[slot] = pid

    def remove_pick(slot):
        team.pop(slot, None)
        manual_picks.pop(slot, None)

    with editor:
        quick_editor = st.expander('Edit by slot', expanded=view == 'List')
    with quick_editor:
        slot = st.selectbox('Slot to fill or replace', list(slot_map), key='editor_slot')
        available_budget, choices = slot_choices(slot)
        choices = choices.sort_values(['rating', 'market_value_eur'], ascending=[False, True])
        st.caption(f'Available for this slot: €{available_budget / 1e6:,.2f}m')
        pick = st.selectbox('Eligible, affordable player', list(choices.index), format_func=label, index=None, key='pick_player')
        if choices.empty:
            st.info('No eligible player fits this slot and budget. Try adjusting your filters or budget.')
        if st.button('Add / replace player', disabled=pick is None, width='stretch', type='primary'):
            add_pick(slot, pick)
            st.rerun()
        if st.button('Remove from slot', disabled=slot not in team, width='stretch'):
            remove_pick(slot)
            st.rerun()
        if slot in team:
            protected = slot in manual_picks
            if st.button('Allow auto-build to replace this player' if protected else 'Keep this player when auto-building',
                         width='stretch', key='toggle_manual_pick'):
                if protected:
                    manual_picks.pop(slot, None)
                else:
                    manual_picks[slot] = team[slot]
                st.rerun()
    with editor:
        keep = st.checkbox('Keep manual picks when auto-building', value=True, key='keep_manual_picks')
        locked = dict(manual_picks) if keep else {}
        st.caption(f'{len(locked)} players protected · {11 - len(locked)} slots available for auto-build. '
                   'Auto-generated players can be replaced. Manually adding a player protects them.')
        if len(locked) == 11:
            st.caption('All players are protected. Uncheck Keep manual picks or allow a selected player to be replaced.')
        if st.button('Auto-build best valid XI', width='stretch'):
            # Locked players remain available even when hidden by filters.
            search_pool = players.loc[players.index.isin(set(build_pool.index) | set(locked.values()))]
            with st.spinner('Building your XI within the transfer budget…', show_time=True):
                result, message = optimize(search_pool, slot_map, budget, locked, scorer=ai_score,
                                           strategy=strategy, min_rating=min_rating)
            if result is None:
                st.session_state.pop('build_message', None)
                st.error(message)
            else:
                unchanged = result == team
                st.session_state.team = result
                st.session_state.manual_picks = locked
                st.session_state.build_message = build_strategy + '. ' + 'AI estimated ratings: ' + message
                if unchanged:
                    st.session_state.build_message += ' No lineup changes: the solver returned the same XI for these settings. Try changing the budget, filters or strategy to explore another team.'
                st.rerun()
        if st.button('Clear XI', width='stretch'):
            st.session_state.team = {}
            st.session_state.manual_picks = {}
            st.rerun()
        if st.session_state.get('build_message'):
            st.info('Last auto-build result: ' + st.session_state.build_message)
    with squad_panel:
        if view == 'Pitch':
            pitch_key = f'pitch_{formation}_{fingerprint}'

            def pitch_action():
                event = st.session_state[pitch_key].action
                target = event['slot']
                if target not in slot_map or event['player'] != (team.get(target) or ''):
                    return
                if event['action'] == 'remove':
                    remove_pick(target)
                elif event['action'] == 'edit':
                    st.session_state.editor_slot = target
                    st.session_state.open_pitch_slot = target

            interactive_pitch(render_pitch(players, team, formation, slot, scorer=squad_scorer,
                                            rating_label=squad_rating_label), pitch_key, pitch_action)
            st.caption('Click a shirt to add or replace a player. Click × to remove them.')
            target = st.session_state.pop('open_pitch_slot', None)
            if target in slot_map:
                current = team.get(target)

                @st.dialog(f'Replace {players.at[current, "name"]}' if current else f'Choose player · {target}')
                def choose_from_pitch():
                    available, candidates = slot_choices(target)
                    candidates = candidates.sort_values(['market_value_eur', 'rating'], ascending=False)
                    st.caption(f'{target} · Available budget €{available / 1e6:,.2f}m')
                    if candidates.empty:
                        st.info('No eligible player fits this slot. Adjust your budget or squad filters.')
                        return
                    choice = st.selectbox('Choose a replacement' if current else 'Choose a player',
                                          candidates.index.tolist(), format_func=label, index=None,
                                          key=f'pitch_pick_{target}_{current}')
                    if choice in candidates.index:
                        add_pick(target, choice)
                        st.rerun()

                choose_from_pitch()
        else:
            st.dataframe(team_table, hide_index=True, width='stretch')
        st.download_button('Download current XI (CSV)', team_table.to_csv(index=False).encode('utf-8'), 'my_xi.csv', 'text/csv')

with build:
    squad_builder()
