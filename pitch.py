"""Formation layout, offline shirt artwork and direct pitch controls."""
from hashlib import sha256
from html import escape
from base64 import b64encode

from engine import slots, score


# Indices refer to the ordered, numbered slots in engine.FORMATIONS.
# Put the holding midfielder between the two central midfielders in 4-3-3.
FORMATION_ROWS = {
    '4-3-3': [[0], [1, 2, 3, 4], [6, 5, 7], [8, 9, 10]],
    '4-2-3-1': [[0], [1, 2, 3, 4], [5, 6], [7, 8, 9], [10]],
    '4-4-2': [[0], [1, 2, 3, 4], [5, 6, 7, 8], [9, 10]],
    '4-1-4-1': [[0], [1, 2, 3, 4], [5], [6, 7, 8, 9], [10]],
    '4-4-1-1': [[0], [1, 2, 3, 4], [5, 6, 7, 8], [9], [10]],
    '4-3-1-2': [[0], [1, 2, 3, 4], [5, 6, 7], [8], [9, 10]],
    '4-1-2-1-2': [[0], [1, 2, 3, 4], [5], [6, 7], [8], [9, 10]],
    '4-2-2-2': [[0], [1, 2, 3, 4], [5, 6], [7, 8], [9, 10]],
    '3-4-3': [[0], [1, 2, 3], [4, 5, 6, 7], [8, 9, 10]],
    '3-5-2': [[0], [1, 2, 3], [4, 5, 6, 7, 8], [9, 10]],
    '3-4-2-1': [[0], [1, 2, 3], [4, 5, 6, 7], [8, 9], [10]],
    '5-3-2': [[0], [1, 2, 3, 4, 5], [6, 7, 8], [9, 10]],
}

# Illustrative colors only; these are not official or current club kits.
CLUB_COLORS = {
    'real madrid': ('#f5f4ee', '#26355a'),
    'manchester city': ('#76c4e8', '#ffffff'),
    'liverpool': ('#d71938', '#ffffff'),
    'liverpool fc': ('#d71938', '#ffffff'),
    'arsenal': ('#e63242', '#ffffff'),
    'arsenal fc': ('#e63242', '#ffffff'),
    'chelsea': ('#2457cc', '#ffffff'),
    'chelsea fc': ('#2457cc', '#ffffff'),
    'manchester united': ('#d82c37', '#171c30'),
    'tottenham hotspur': ('#f5f4ee', '#17294a'),
    'fc barcelona': ('#293a91', '#dc3152'),
    'bayern munich': ('#dc2e45', '#ffffff'),
    'paris saint-germain': ('#173564', '#e34257'),
    'juventus': ('#f5f4ee', '#22283a'),
    'inter milan': ('#2c66cc', '#172238'),
    'ac milan': ('#d9384b', '#192333'),
}
PALETTES = [('#3f65db', '#dce8ff'), ('#c82748', '#fff1e7'),
            ('#ffcd55', '#273a58'), ('#e9eef7', '#3f517b'),
            ('#693db8', '#f5d07d'), ('#299b98', '#e8fff2'),
            ('#ed8c47', '#28334b'), ('#852d51', '#87d9f4')]


def club_colors(club, goalkeeper=False):
    if goalkeeper:
        return '#243347', '#b5f57a'
    key = str(club).casefold().strip()
    return CLUB_COLORS.get(key, PALETTES[int(sha256(key.encode()).hexdigest()[:8], 16) % len(PALETTES)])


def svg_image(svg, css_class):
    # st.html sanitizes inline SVG elements. An embedded SVG image keeps the
    # drawing intact, stays offline and cannot execute scripts in the page.
    data = b64encode(svg.encode('utf-8')).decode('ascii')
    return f'<img class="{css_class}" src="data:image/svg+xml;base64,{data}" alt="" aria-hidden="true">'


def shirt_svg(main, trim, initials, empty=False):
    """Draw a generic shirt, with no logos, sponsor marks or remote requests."""
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 104">
      <path d="M36 8 19 16 3 41 23 53 32 39 30 100 90 100 88 39 97 53 117 41 101 16 84 8 74 4H46Z"
            fill="{main}" stroke="{trim}" stroke-width="1.5" stroke-linejoin="round"/>
      <path d="m36 8 8 17 2 75H30l2-61-9 14L3 41l16-25Z" fill="{trim}" opacity=".15"/>
      <path d="m84 8-8 17-2 75h16l-2-61 9 14 20-12-16-25Z" fill="#000" opacity=".12"/>
      <path d="M46 4q14 20 28 0l5 4q-19 27-38 0Z" fill="{trim}"/>
      <path d="m7 35 19 11M94 46l19-11M33 95h54" stroke="{trim}" stroke-width="4" opacity=".8"/>
      <path d="M47 42h26v28H47Z" fill="{trim}" opacity=".15" rx="4"/>
      <text x="60" y="62" text-anchor="middle" fill="{trim}" font-size="{24 if empty else 13}"
            font-family="system-ui,sans-serif" font-weight="800">{escape(initials)}</text>
    </svg>'''
    return svg_image(svg, 'tl-shirt')


STYLE = '''<style>
.tl-xi {container-type:inline-size; max-width:850px; margin:auto; border-radius:20px;
 background:#260a36; color:#fff; overflow:hidden; font-family:system-ui,sans-serif;
 box-shadow:0 12px 32px #0b152522; border:1px solid #ffffff18;}
.tl-xi * {box-sizing:border-box;}
.tl-xi .tl-heading {display:flex; justify-content:space-between; align-items:center; gap:12px; padding:20px 24px 16px;}
.tl-xi .tl-eyebrow {font-size:10px; font-weight:800; letter-spacing:2.5px; color:#69ead6;}
.tl-xi .tl-title {font-size:24px; line-height:1.4; font-weight:800;}
.tl-xi .tl-formation {padding:8px 14px; background:#ffffff12; border:1px solid #ffffff30;
 border-radius:24px; font-size:14px; font-weight:700; white-space:nowrap;}
.tl-xi .tl-banner {margin:0 10%; height:25px; background:linear-gradient(100deg,#06dfcd,#6f70fa);
 color:#201338; border-radius:8px 8px 0 0; text-align:center; font-size:10px; font-weight:800;
 letter-spacing:2px; line-height:25px;}
.tl-xi .tl-field {position:relative; padding:18px 3% 24px; isolation:isolate;}
.tl-xi .tl-grass {position:absolute; inset:0; z-index:-2; clip-path:polygon(10% 0,90% 0,100% 36%,100% 100%,0 100%,0 36%);
 background:repeating-linear-gradient(0deg,#009c59 0px,#009c59 74px,#00a760 74px,#00a760 148px);}
.tl-xi .tl-lines {position:absolute; inset:0; width:100%; height:100%; z-index:-1; overflow:visible; pointer-events:none;}
.tl-xi .tl-lineup {display:flex; flex-direction:column; gap:18px;}
.tl-xi .tl-row {display:flex; justify-content:space-evenly; align-items:center; min-height:137px; gap:3px;}
.tl-xi .tl-card {position:relative; flex:0 1 118px; width:22%; min-width:0; max-width:23%; text-align:center;
 border-radius:8px; background:linear-gradient(180deg,#003c3633,#002c3a88); border:1px solid #ffffff35;
 box-shadow:0 3px 5px #003a3440; overflow:hidden;}
.tl-xi .tl-card.tl-selected {outline:3px solid #ffe36d; outline-offset:2px;}
.tl-xi button {font:inherit; cursor:pointer;}
.tl-xi .tl-edit {position:absolute; inset:0; z-index:2; width:100%; height:100%;
 border:0; background:transparent; border-radius:7px;}
.tl-xi .tl-edit:hover,.tl-xi button:focus-visible {outline:3px solid #ffe36d; outline-offset:-3px;}
.tl-xi .tl-remove {position:absolute; right:2px; top:2px; z-index:3; display:grid;
 place-items:center; width:26px; height:26px; padding:0; border:1px solid #ffffffaa;
 border-radius:50%; background:#251536; color:white; font:700 19px/1 Arial,sans-serif;}
.tl-xi .tl-remove:hover {background:#ac2541;}
.tl-xi .tl-kit {height:91px; position:relative; padding-top:4px;}
.tl-xi .tl-shirt {height:87px; width:100%; filter:drop-shadow(0 4px 2px #002e3555);}
.tl-xi .tl-role {position:absolute; z-index:1; left:4px; top:5px; background:#260a36; color:#fff;
 padding:2px 5px; font-size:9px; font-weight:800; border-radius:4px;}
.tl-xi .tl-rating {position:absolute; z-index:1; right:4px; bottom:3px; color:#142c2d; background:#9ff1cc;
 padding:2px 4px; font-size:9px; font-weight:800; border-radius:4px;}
.tl-xi .tl-name {display:block; background:#fff; color:#260a36; padding:5px 5px 2px;
 white-space:nowrap; overflow:hidden; text-overflow:ellipsis; font-weight:750; font-size:12px; line-height:1.35;}
.tl-xi .tl-value {display:block; background:#f1edf5; color:#493452; padding:3px 4px 4px; font-size:11px; line-height:1.3;}
.tl-xi .tl-selected .tl-name {background:#ffe36d;}
.tl-xi .tl-empty {border:1px dashed #ffffff90; background:#124f504d; box-shadow:none;}
.tl-xi .tl-empty .tl-shirt {opacity:.35; filter:none;}
.tl-xi .tl-empty .tl-name {background:#174e4bd9; color:#eaffef; font-weight:600;}
.tl-xi .tl-empty .tl-value {background:#134541db; color:#cdf0df;}
.tl-xi .tl-footer {display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px;
 padding:13px 20px; font-size:11px; color:#dfcfe7; background:#ffffff06;}
@container (max-width:480px) {
 .tl-xi .tl-heading {padding:15px 16px;} .tl-xi .tl-title {font-size:20px;}
 .tl-xi .tl-kit {height:77px;} .tl-xi .tl-shirt {height:73px;}
 .tl-xi .tl-name {font-size:10px;} .tl-xi .tl-value {font-size:10px;}
 .tl-xi .tl-rating {right:3px; font-size:8px;}
 .tl-xi .tl-role {font-size:8px; left:3px;}
 .tl-xi .tl-row {min-height:123px;} .tl-xi .tl-lineup {gap:15px;}
 .tl-xi .tl-footer {padding:12px; font-size:10px;}
}
</style>'''


FIELD_LINES = '<div class="tl-grass"></div>' + svg_image('''
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 670" preserveAspectRatio="none">
 <g fill="none" stroke="#e0fff0" stroke-width="2.5" opacity=".9">
  <path d="M94 14H706L786 210V650H14V210Z"/>
  <path d="M231 14 202 117H598L569 14M305 14 296 58H504L495 14"/>
  <path d="M318 117Q400 172 482 117"/>
  <path d="M14 478H786"/><ellipse cx="400" cy="478" rx="100" ry="65"/>
  <path d="M92 14Q90 33 78 35M708 14Q710 33 722 35M14 629Q36 629 36 650M764 650Q764 629 786 629"/>
  <path d="M340 14V2H460V14" stroke-width="4"/>
 </g><circle cx="400" cy="478" r="5" fill="#e0fff0"/>
 <circle cx="400" cy="89" r="3" fill="#e0fff0"/>
</svg>''', 'tl-lines')


def render_pitch(players, team, formation, selected_slot=None, *, scorer=score, rating_label='AI estimated FC27 rating'):
    """Render exactly one card per formation slot, including empty slots."""
    slot_map = slots(formation)
    ordered_slots = list(slot_map)
    rows = []
    for row in FORMATION_ROWS[formation]:
        cards = []
        for index in row:
            slot = ordered_slots[index]
            position = slot_map[slot]
            pid = team.get(slot)
            chosen = ' tl-selected' if slot == selected_slot else ''
            if pid is not None:
                player = players.loc[pid]
                name, club = str(player['name']), str(player['club'])
                rating = float(scorer(players.loc[[pid]], position)[0])
                value = f'€{player.market_value_eur / 1e6:,.2f}m'
                initials = ''.join(word[0] for word in club.split()[:3]).upper()
                shirt = shirt_svg(*club_colors(club, position == 'GK'), initials)
                title = escape(f'{slot} · {name} · {club} · {value} · {rating_label} {rating:.2f}/100', quote=True)
                badge = f'<span class="tl-rating" title="{escape(rating_label, quote=True)} out of 100">{rating:.2f}</span>'
                state = ''
                value_text = value
            else:
                name, title = 'Choose player', escape(f'{slot} · Empty slot', quote=True)
                shirt = shirt_svg('#ebfff4', '#ffffff', '+', empty=True)
                badge, state, value_text = '', ' tl-empty', f'Slot {index + 1:02d}'
            player_key = escape(str(pid or ''), quote=True)
            safe_name = escape(name, quote=True)
            edit_label = f'Replace {safe_name} at {slot}' if pid else f'Choose player for {slot}'
            remove = (f'<button type="button" class="tl-remove" data-action="remove" '
                      f'aria-label="Remove {safe_name} from {slot}" title="Remove {safe_name}">×</button>' if pid else '')
            cards.append(f'''<div class="tl-card{state}{chosen}" role="listitem" title="{title}" aria-label="{title}" data-slot="{slot}" data-player="{player_key}">
              <div class="tl-kit"><span class="tl-role">{position}</span>{badge}{shirt}</div>
              <span class="tl-name">{safe_name}</span><span class="tl-value">{value_text}</span>
              <button type="button" class="tl-edit" data-action="edit" aria-label="{edit_label}"></button>{remove}</div>''')
        rows.append('<div class="tl-row" role="list">' + ''.join(cards) + '</div>')
    return (STYLE + f'''<section class="tl-xi" aria-label="Your squad on the pitch">
      <div class="tl-heading"><div><div class="tl-eyebrow">MY SQUAD</div>
      <div class="tl-title">Your starting XI</div></div><div class="tl-formation">{escape(formation)}</div></div>
      <div class="tl-banner">MAKE EVERY POSITION COUNT</div><div class="tl-field">{FIELD_LINES}
      <div class="tl-lineup">{''.join(rows)}</div></div>
      <div class="tl-footer"><span>{len(team)} / 11 selected · Click a shirt to choose a player</span>
      <span>Card badge = {escape(rating_label)} / 100</span></div></section>''')


def interactive_pitch(markup, key, on_action):
    import streamlit as st

    component = st.components.v2.component(
        'mercato_pitch', html='<div class="pitch-root"></div>',
        js="""export default function({parentElement, data, setTriggerValue}) {
            const root = parentElement.querySelector('.pitch-root');
            root.innerHTML = data;
            root.onclick = (event) => {
                const button = event.target.closest('button[data-action]');
                if (!button) return;
                const card = button.closest('[data-slot]');
                setTriggerValue('action', {action: button.dataset.action,
                    slot: card.dataset.slot, player: card.dataset.player});
            };
        }""",
    )
    component(data=markup, key=key, on_action_change=on_action)
