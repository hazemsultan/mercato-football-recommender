"""Grouped attribute chart with colors shared by the comparison cards."""
import altair as alt

from engine import ATTRS
from recommendation_cards import ATTRIBUTE_LABELS, COMPARISON_COLORS


def attribute_chart(compared):
    chart_data = compared[['name'] + ATTRS].copy()
    duplicate_names = chart_data['name'].duplicated(keep=False)
    labels = [f'{row["name"]} ({pid})' if duplicate_names.loc[pid] else str(row['name'])
              for pid, row in chart_data.iterrows()]
    chart_data['Player'] = labels
    long = chart_data.melt(id_vars='Player', value_vars=ATTRS, var_name='Attribute', value_name='Rating')
    long['Attribute'] = long.Attribute.map(ATTRIBUTE_LABELS)
    return (alt.Chart(long).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
            .encode(x=alt.X('Attribute:N', sort=list(ATTRIBUTE_LABELS.values()), title=None,
                            axis=alt.Axis(labelAngle=0)),
                    xOffset=alt.XOffset('Player:N', sort=labels),
                    y=alt.Y('Rating:Q', scale=alt.Scale(domain=[0, 100]), title='Rating (0–100)'),
                    color=alt.Color('Player:N', sort=labels,
                                    scale=alt.Scale(domain=labels, range=COMPARISON_COLORS[:len(labels)]),
                                    legend=alt.Legend(orient='bottom', title=None, labelLimit=300)),
                    tooltip=[alt.Tooltip('Player:N'), alt.Tooltip('Attribute:N'),
                             alt.Tooltip('Rating:Q', format='.1f')])
            .properties(height=320))
