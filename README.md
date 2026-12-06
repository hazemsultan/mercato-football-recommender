# Mercato — football recommendations and team builder

For the project idea, AI model and system workflow, see [System Documentation](SYSTEM_DOCUMENTATION.md).

For a concise record of the completed work, see [Project Summary](PROJECT_SUMMARY.md).

A local Streamlit app with **no database**, using your combined FC27 and Transfermarkt CSV.

**Trained AI recommendations:** the app includes position-specific models trained on FC27 overall ratings. Random Forest is the only rating method throughout the app. See [AI setup, evaluation and limitations](AI_GUIDE.md). The model runs locally and needs no API key.

The centered Mercato header uses a transparent emblem at `assets/mercato-mark.png` and theme-aware wordmark text, so it blends into light and dark backgrounds. The edit prompt is recorded in `assets/mercato-mark-prompt.txt`.

The app includes **10,271 real named players** combined from your downloaded FC27 and Transfermarkt datasets. It loads that combined pool automatically. It uses historical FC27 ratings dated 12 September 2026 and dated Transfermarkt valuations, not current verified prices. See [the combined-data guide](data/DATA_GUIDE.md) for matching rules, exclusions, goalkeeper formulas and rebuild steps.

## Windows / VS Code setup

Install Python 3.11 or 3.12 from python.org, including the Python launcher, and VS Code with the Microsoft Python extension. Open this `football-recommender` folder in VS Code (File → Open Folder). In Terminal → New Terminal, using PowerShell, run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

If you installed Python 3.11, replace `py -3.12` with `py -3.11`. These commands use the environment directly; PowerShell activation and execution-policy changes are unnecessary. In VS Code, run “Python: Select Interpreter” and select `.venv\Scripts\python.exe`.

Open http://localhost:8501 if the browser does not open automatically. Stop the app with Ctrl+C in the terminal. Run the last command again to restart. Run commands from this folder; the sample path is resolved relative to `app.py`.

## Using the app

1. The app automatically loads `data/combined_players.csv`. The app requires this file and reports a missing-file error if it is absent.
2. In **Recommendations**, filter by age, price range, nationality, league and club, then select a position to see the top five eligible players (or fewer when fewer match). Select one or more leagues to narrow both the club menu and the rankings. Recommendations use Random Forest estimated FC27 ratings. Cards show market values and football attributes. **Compare players** compares up to four players using cards and a grouped attribute chart. Its position selector adds AI estimated ratings and limits choices to eligible players. BEST marks attribute leaders, including ties. Expand **View full comparison data** for source fields.
3. In **Build your XI**, filter by age, nationality, league and club, choose one of 12 formations and enter a total budget in **millions of euros**. **Clubs** lists the teams from the selected leagues. Clearing **League** restores all clubs. Changing leagues keeps selected clubs that still qualify. The squad’s total rating adds the two-decimal predictions shown on its player cards. **Highest total rating** optimizes that sum within the budget. Recommendation filters and squad filters are independent.
4. In **Pitch**, click an empty shirt to add a player or click a player’s shirt to choose a replacement. Selecting a name applies the change. The **×** on each occupied card removes that player immediately. The picker respects the squad filters, position, other picks and available budget, including the outgoing player’s value. **Edit by slot** is also available in both Pitch and List views.
5. Auto-build fills all slots using the selected strategy. Set **Minimum rating per player** to require a rating in each assigned position. A value of 0 allows any rating. Keep manual picks to build around players you selected. If a protected player falls below the minimum, the app identifies the player and keeps the existing team.
6. Download the XI as CSV. This is an export, not a reloadable squad save. Session selections reset when the browser session ends or reloads.

Filters constrain new picks and auto-build candidates. Existing picks remain visible and count toward the budget even if filters hide them. Changing formation clears selections. Reducing the budget below the current spend explicitly marks the team over budget; it does not silently discard players. Manual selections cannot duplicate a player or exceed the available replacement budget. A manual pick can leave no affordable way to complete the team; auto-build reports that condition.

Available formations: **4-3-3, 4-2-3-1, 4-4-2, 4-1-4-1, 4-4-1-1, 4-3-1-2, 4-1-2-1-2, 4-2-2-2, 3-4-3, 3-5-2, 3-4-2-1, 5-3-2**. Every formation has 11 slots and a matching pitch layout. In formations with three centre-backs, LB/RB-eligible players fill the wide wing-back slots. Changing formation clears the existing XI.

Recommendations also include a **Price range** slider, displayed in millions of euros, with inclusive minimum and maximum values. It defaults to the full dataset range and filters candidates before ranking the top five. This price range applies only to Recommendations; Build your XI uses its total transfer budget.

Comparison defaults to **All positions**, which offers every player and shows attributes and market values directly. Select a specific position to show only eligible players and add AI estimated ratings. Secondary positions count: a player with `ST|LW` appears for both ST and LW. Switching positions retains eligible selections and removes incompatible selections with a notice. Returning to All positions restores the full player list.

## CSV format

Required columns (the full dataset is in `data/combined_players.csv`):

```text
player_id,name,age,club,nationality,positions,market_value_eur,pace,shooting,passing,dribbling,defending,physical,goalkeeping
```

- One row per player, with a unique, stable `player_id`. The same person should never have two IDs.
- Positions: `GK`, `CB`, `LB`, `RB`, `DM`, `CM`, `AM`, `LW`, `RW`, `ST`. Separate multiple positions with `|`, e.g. `CM|AM`. No extra duplicate row for secondary positions.
- `market_value_eur`: whole euros from 0 to 1,000,000,000, with no currency symbols or thousands separators. For €7.5m, use `7500000`.
- Age: integer 15–55. Attributes: finite numbers from 0–100. These must already be comparable ratings, not raw counts like goals or tackles.
- Names, club and nationality must be nonempty. Maximum 50,000 players. Missing columns, duplicate IDs and invalid values receive validation errors. Recognized source/date fields are retained; other additional columns are ignored.

Source your own real-world data responsibly and record its source, currency and valuation date separately. To change the source data, replace the appropriate local CSV using the same schema. No SQL, account, API key or external data service is needed at runtime.

## Scoring and auto-build

All displayed ratings use the trained Random Forest for the selected eligible position. Age and market value are filters and budget constraints, not model inputs. Lower market value breaks rating ties. The value metric divides the AI rating by market value in millions of euros.

Auto-build uses SciPy mixed integer optimization with a variable for every eligible player/slot pair. Every slot must be filled, every player can appear at most once, and the total value cannot exceed the budget. It maximizes the sum of position scores. A 20-second time limit applies: a feasible result without proven optimality is labeled accordingly; infeasible or invalid results never replace the current team. “Optimal” is relative to the selected formation, pool, locked picks and this scoring model. It does not model chemistry, injuries, wages, fees, contracts or availability.

## Files and checks

- `app.py`: Streamlit interface.
- `pitch.py`: responsive pitch and locally drawn shirt cards; no external image downloads.
- `recommendation_cards.py`: ranked player cards with attribute bars and readable euro values.
- `comparison_chart.py`: grouped attribute chart with colors matching the comparison cards.
- `engine.py`: validation, scoring and optimizer.
- `requirements.txt`: Python dependencies.
- `sample_players.csv`: deterministic internal test fixture.
- `test_app.py`: validation, solver constraints, brute-force optimality comparison and Streamlit interaction checks.
- `test_pitch.py`: all formation slots, selected-player cards and safe rendering of CSV text.
- `data/combined_players.csv`: 10,271 matched players, selected automatically.
- `data/DATA_GUIDE.md`: source dates, matching rules, exclusions and attribute formulas.
- `data/matching_audit.csv`: the matching outcome for every FC27 player.
- `combine_datasets.py`: rebuild the combined CSV from the bundled FC27 source and the local Transfermarkt ZIP.
- `test_combined.py`: identity matching, source reconciliation and full-pool team building checks.

Run tests:

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

Official implementation references: [Streamlit session state](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state), [SciPy integer optimization](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.milp.html).


## Auto-build strategies

Build your XI offers two independent strategies. **Highest total rating** remains the default and maximizes total Random Forest estimated ratings. **Use as much budget as possible** first maximizes total market value within the budget, then maximizes the selected ratings among squads with the same spending. Spending priority can select lower-rated expensive players. An exact budget match may not exist.

Both respect the formation, position eligibility, filters, unique players and locked picks. Switching strategy keeps the current team; use Auto-build to generate a new result. Only manually added or explicitly protected players are locked. Auto-generated players remain replaceable on later builds. Use the selected-slot button to keep or release a player, or turn off **Keep manual picks when auto-building** to replace everyone. Rebuilding with unchanged settings can return the same optimal team. The spending solve reserves part of the approximately 20-second total solver limit for the rating tie-break. Results state whether maximum spending and the rating tie-break were proven. If the solve times out, any returned squad is still validated; a failed solve preserves existing picks. Squad badges continue showing Random Forest estimated FC27 ratings.

## Solver timeout recovery

A minimum-cost assignment first checks whether a valid XI fits the budget, respecting eligibility, unique players and protected picks. That cheapest XI is only a starting point. Fast assignments at different cost/rating trade-offs and affordable player upgrades produce a stronger reserve team before the exact solve. Highest total rating prioritizes quality; Use as much budget as possible prioritizes spending with ratings as a tie-break.

If the timed exact optimizer returns no usable squad, the app displays the improved reserve and explicitly states that optimality is not proven. A worse solver incumbent cannot replace a better reserve. Infeasible budgets still report the minimum required budget. Simulated timeouts on the bundled full dataset with a €500m budget produced €500m spending in the spending strategy and €498m in the rating strategy; these are regression examples, not guarantees for other filters, formations or data.
