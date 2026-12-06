"""Responsive, offline recommendation cards for the five ranked players."""
from html import escape
import math

from engine import ATTRS


ATTRIBUTE_LABELS = {'pace': 'Pace', 'shooting': 'Shooting', 'passing': 'Passing',
                    'dribbling': 'Dribbling', 'defending': 'Defending',
                    'physical': 'Physical', 'goalkeeping': 'Goalkeeping'}
COMPARISON_COLORS = ['#69dfc2', '#89adff', '#f4b978', '#db9cf4']


STYLE = '''<style>
.tl-recs {font-family:system-ui,sans-serif; color:#eaf1fc; container-type:inline-size;}
.tl-recs * {box-sizing:border-box;}
.tl-recs .rec-grid {display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr)); gap:16px;}
.tl-recs .rec-card {min-width:0; padding:20px; background:linear-gradient(145deg,#192637,#111a28 75%);
 border:1px solid #344256; border-radius:18px; box-shadow:0 6px 20px #00000016;}
.tl-recs .rec-card.rec-first {border-color:#38dcb2; background:linear-gradient(145deg,#173b3c,#111d2a 70%);}
.tl-recs .rec-top {display:flex; justify-content:space-between; gap:6px; align-items:center; min-height:28px; margin-bottom:18px;}
.tl-recs .rec-rank {font-size:12px; font-weight:800; letter-spacing:1px; color:#adbfda;}
.tl-recs .rec-first .rec-rank {color:#7df3cf;}
.tl-recs .rec-tag {font-size:10px; font-weight:750; padding:5px 8px; border-radius:20px;
 color:#8bf1d2; background:#48e2b617; border:1px solid #48e2b63d; white-space:nowrap;}
.tl-recs .rec-name {font-size:20px; font-weight:800; line-height:1.2; min-height:48px; color:#fff; margin:0 0 7px; overflow-wrap:anywhere;}
.tl-recs .rec-club {font-size:12px; color:#b4c4da; line-height:1.5; min-height:36px; overflow-wrap:anywhere;}
.tl-recs .rec-meta {font-size:11px; color:#b8c9de; margin-top:6px; min-height:32px; line-height:1.5;}
.tl-recs .rec-position {display:inline-block; color:#a5c4ff; background:#8baaff16; padding:2px 6px; border-radius:4px; margin-right:5px;}
.tl-recs .rec-metrics {display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:8px;
 border-top:1px solid #ffffff12; border-bottom:1px solid #ffffff12; padding:15px 0; margin:13px 0 17px;}
.tl-recs .rec-score {font-size:26px; font-weight:850; color:#80f2d0; line-height:1.25;}
.tl-recs .rec-score small {font-size:11px; font-weight:500; color:#b8c9de;}
.tl-recs .rec-value {font-size:19px; font-weight:800; color:#fff; line-height:1.5; text-align:right; white-space:nowrap;}
.tl-recs .rec-label {font-size:9px; font-weight:700; text-transform:uppercase; letter-spacing:1px; color:#adbfda;}
.tl-recs .rec-price-label {text-align:right;}
.tl-recs .rec-attribute {margin-bottom:10px;}
.tl-recs .rec-attribute-head {display:flex; justify-content:space-between; align-items:baseline; gap:8px; font-size:11px; margin-bottom:4px; color:#c4d1e3;}
.tl-recs .rec-number {font-variant-numeric:tabular-nums; font-weight:700; color:#e7eefb;}
.tl-recs .rec-track {height:5px; border-radius:8px; overflow:hidden; background:#ffffff13;}
.tl-recs .rec-fill {height:100%; border-radius:8px; background:#728eae;}
.tl-recs .rec-important .rec-fill {background:linear-gradient(90deg,#36bba9,#7ce3c9);}
.tl-recs .rec-foot {border-top:1px solid #ffffff12; padding-top:11px; margin-top:15px; font-size:10px; color:#9eb2ce; line-height:1.6;}
.tl-recs.tl-compare .rec-card {border-top:3px solid var(--player-color);}
.tl-recs.tl-compare .rec-meta {min-height:52px;}
.tl-recs.tl-compare .rec-rank,.tl-recs.tl-compare .rec-score {color:var(--player-color);}
.tl-recs.tl-compare .rec-fill {background:var(--player-color);}
.tl-recs.tl-compare .rec-important .rec-number {color:var(--player-color);}
.tl-recs.tl-compare .rec-lead {color:#ffe095; font-size:9px; font-weight:700; margin-right:4px;}
.tl-recs .rec-ineligible {color:#ffd48b; font-size:10px;}
@container (max-width:520px) {.tl-recs .rec-grid {grid-template-columns:1fr;}
 .tl-recs .rec-name,.tl-recs .rec-club,.tl-recs .rec-meta {min-height:0;} .tl-recs .rec-attributes {display:grid;grid-template-columns:1fr 1fr;gap:0 18px;}}
</style>'''


def render_recommendations(ranked, position, *, comparison=False):
    """Escape user-supplied text; only validated numeric attributes enter CSS."""
    value_scores = ranked.get('value_score_per_€m', ranked.market_value_eur.iloc[:0]).dropna()
    best_value = value_scores.idxmax() if not value_scores.empty else None
    cards = []
    for rank, (pid, player) in enumerate(ranked.iterrows(), 1):
        bars = []
        for attr in ATTRS:
            value = float(player[attr])
            width = max(0, min(100, value)) if math.isfinite(value) else 0
            leading = comparison and len(ranked) > 1 and value == float(ranked[attr].max())
            lead = '<span class="rec-lead" title="Highest attribute rating among the selected players; ties included">BEST</span>' if leading else ''
            bars.append(f'''<div class="rec-attribute">
              <div class="rec-attribute-head"><span>{ATTRIBUTE_LABELS[attr]}</span><span class="rec-number">{lead}{value:.1f}</span></div>
              <div class="rec-track" role="meter" aria-label="{ATTRIBUTE_LABELS[attr]}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="{width}">
              <div class="rec-fill" style="width:{width}%"></div></div></div>''')
        tag = '<span class="rec-tag">Top rated</span>' if rank == 1 else ('<span class="rec-tag">Best score / €m</span>' if pid == best_value else '')
        if comparison:
            tag = '<span class="rec-tag">Top AI rating</span>' if position is not None and len(ranked) > 1 and player.ai_estimated_fc27_rating == ranked.ai_estimated_fc27_rating.max() else ''
        value_score = player.get('value_score_per_€m', float('nan'))
        ratio = (f'{value_score:.2f} score / €m' if math.isfinite(float(value_score)) else 'Score / €m unavailable') if position is not None else 'All positions · Direct attribute comparison'
        date = player.get('valuation_date', '')
        date_line = f'<br>Valuation date: {escape(str(date))}' if date and str(date) != 'nan' else ''
        positions = ''.join(f'<span class="rec-position">{escape(p)}</span>' for p in str(player.positions).split('|'))
        eligibility = '<br><span class="rec-ineligible">Not eligible for this role</span>' if comparison and position is not None and position not in str(player.positions).split('|') else ''
        role_metric = (f'<div><div class="rec-score">{player.ai_estimated_fc27_rating:.2f}<small> / 100</small></div>'
                       f'<div class="rec-label">{escape(position)} AI estimated rating</div></div>') if position is not None else ''
        card_style = f' style="--player-color:{COMPARISON_COLORS[rank - 1]}"' if comparison else ''
        card_class = ' rec-first' if rank == 1 and not comparison else ''
        ordinal = f'PLAYER {rank}' if comparison else f'#{rank:02d}'
        card_label = f'Player {rank}' if comparison else f'Rank {rank}'
        cards.append(f'''<article class="rec-card{card_class}"{card_style} aria-label="{card_label}: {escape(str(player['name']), quote=True)}">
          <div class="rec-top"><span class="rec-rank">{ordinal}</span>{tag}</div>
          <h3 class="rec-name">{escape(str(player['name']))}</h3>
          <div class="rec-club">{escape(str(player.club))}</div>
          <div class="rec-meta">{positions} · Age {int(player.age)}<br>{escape(str(player.nationality))}{eligibility}</div>
          <div class="rec-metrics">{role_metric}
          <div><div class="rec-value">€{player.market_value_eur / 1e6:,.2f}m</div><div class="rec-label rec-price-label">Market value</div></div></div>
          <div class="rec-attributes">{''.join(bars)}</div>
          <div class="rec-foot">{ratio}{date_line}</div></article>''')
    section_class = 'tl-recs tl-compare' if comparison else 'tl-recs'
    section_label = 'Selected player comparison' if comparison else 'Top player recommendations'
    return STYLE + f'<section class="{section_class}" aria-label="{section_label}"><div class="rec-grid">' + ''.join(cards) + '</div></section>'
