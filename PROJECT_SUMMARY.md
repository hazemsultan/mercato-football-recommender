# Mercato — Project Summary

## Purpose

Mercato is a local football player recommendation and squad-building application. It helps users find players for a position, compare their attributes and market values, and build an eleven-player team within a transfer budget. It runs with Streamlit and local CSV files, without a database.

## Dataset preparation

- Combined the downloaded **EA SPORTS FC 27 Player Ratings** and **5.7M+ Records — Most Comprehensive Football Dataset** sources.
- Matched player identities using names, birth dates and, where required, nationality; excluded ambiguous matches and records without suitable valuations.
- Produced `data/combined_players.csv` with **10,271 players**, including **1,080 goalkeepers**.
- Standardized position codes, retained source IDs and dates, and documented goalkeeper attribute calculations.
- Saved a matching audit, merge report and data guide for traceability.

Ratings are dated **12 September 2026**. Included valuation dates range from **1 December 2024 to 11 September 2025**. Market values are historical estimates, not verified current transfer prices.

The FC26 ratings source was replaced with the user-supplied FC27 CSV. Clubs, positions and ages now follow its snapshot. All ten AI models were retrained. The older Transfermarkt prices were retained with their original valuation dates, including prices older than one year. The 1,940 women’s records are excluded because the existing valuation pool does not cover them.

## Main features

### Recommendations

- Shows the **top five eligible players** for the selected position, or fewer when fewer match.
- Filters by **age, price range, nationality, league and club** before ranking.
- Offers Random Forest estimated FC27 ratings from 0–100. Lower market value breaks tied scores.
- Displays ranked cards with market values, AI estimated ratings and attribute bars. The highest comparison attributes are marked BEST, including ties.

### Compare players

- Compares up to **four players** using matching cards, consistent player colors and a grouped attribute chart.
- **All positions** compares attributes and values directly, without AI estimated ratings.
- Selecting a position restricts choices to eligible players and adds AI estimated ratings. Secondary positions count.
- Keeps compatible selections when changing position and removes incompatible ones with a notice.
- Marks attribute leaders with **BEST**, including ties; retains an expandable full comparison table.

### Build your XI

- Supports manual selection, replacement, removal and clearing of players.
- Provides independent age, nationality, league and club filters.
- Enforces position eligibility, unique players and affordable selections.
- Shows squad count, total value and remaining budget after each change.
- Offers **Pitch** and **List** views, with numbered slots, illustrative shirts and a highlighted editing slot.
- Auto-build uses integer optimization to maximize total Random Forest estimated ratingss within the budget, optionally keeping existing picks. A 20-second limit applies, and results identify whether optimality was proven.
- Displays Random Forest estimated FC27 ratings consistently on the pitch, in the list and in CSV exports, using two decimals. The pitch picker lists the most expensive affordable players first and uses position rating to break price ties. The slot editor orders choices by position rating.
- Exports the current squad as CSV.

The **12 formations** are: 4-3-3, 4-2-3-1, 4-4-2, 4-1-4-1, 4-4-1-1, 4-3-1-2, 4-1-2-1-2, 4-2-2-2, 3-4-3, 3-5-2, 3-4-2-1 and 5-3-2. Each has a matching eleven-slot pitch layout. LB/RB eligibility is used for wide wing-back slots in formations with three centre-backs.

## Trained AI recommendations

Added ten position-specific random-forest models trained on the combined dataset's FC27 overall ratings. Recommendations and automatic squad building can use Random Forest estimated ratings. Filters, role eligibility, budget limits and duplicate prevention still apply. Training uses a shared 80/20 player split for evaluation, then refits the production models on all players. Held-out average errors are 0.72–1.09 rating points, compared with 4.03–5.42 for a mean-rating baseline. This measures game-rating reconstruction, not future performance or transfer success. Training files, fitted models, evaluation results and an `AI_GUIDE.md` are bundled. No chat assistant was added.


## Branding and interface changes

Created the **Mercato** football-and-transfer logo, centered it above navigation and updated the browser-tab name. Removed its rectangular background using a transparent emblem in `assets/mercato-mark.png` and rendered the wordmark as theme-aware text. Verified both light and dark appearances. The final edit prompt is bundled with the asset.

The interface has three tabs: Recommendations, Compare players and Build your XI. The Scoring & CSV guide tab was removed; model and data explanations remain in the project documentation. Removed upload controls, the fictional sample option, name search, the old maximum-value control, Touchline branding, the Dataset section and the full recommendation table. Simplified filter labels and documented source dates in the local data guide.

## Technology and project files

**Tools:** Python, Streamlit, pandas, NumPy, SciPy, Altair and scikit-learn.

| File | Responsibility |
| --- | --- |
| `app.py` | Interface, filters and session interactions |
| `engine.py` | CSV validation, scoring, formations and optimization |
| `pitch.py` | Formation layouts and pitch visuals |
| `recommendation_cards.py` | Recommendation and comparison cards |
| `comparison_chart.py` | Grouped comparison chart |
| `combine_datasets.py` | Dataset matching and merging |
| `data/DATA_GUIDE.md` | Data sources, preparation and limitations |
| `test_app.py`, `test_pitch.py`, `test_combined.py` | Automated checks |

The fictional CSV remains only as an internal test fixture. Updated project files, data and logo are packaged in `football-recommender.zip` beside the project folder.

## Running and verification

Open the project folder in VS Code. With the existing virtual environment, start the app in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open **http://localhost:8501**. For a fresh environment, install Python, create `.venv`, and install `requirements.txt`; see `README.md` for setup steps.

Checks cover rankings, price boundaries, independent filters, comparison modes, duplicate prevention, budget constraints, all 12 formations, pitch slots and safe display of CSV text. Browser checks verified the visuals and logo. Local environment setup and a stale-renderer issue affecting All positions comparison were also resolved.

Squads are stored in browser-session memory. Changing formation clears the XI; CSV export is not a reloadable save. The scoring model does not account for chemistry, injuries, wages, fees or real-world transfer availability. Shirt colors are illustrative.


## Auto-build strategies

Build your XI offers two independent strategies. **Highest total rating** remains the default and maximizes total Random Forest estimated ratings. **Use as much budget as possible** first maximizes total market value within the budget, then maximizes the selected ratings among squads with the same spending. Spending priority can select lower-rated expensive players. An exact budget match may not exist.

Both respect the formation, position eligibility, filters, unique players and locked picks. Switching strategy keeps the current team; use Auto-build to generate a new result. Only manually added or explicitly protected players are locked. Auto-generated players remain replaceable on later builds. Use the selected-slot button to keep or release a player, or turn off **Keep manual picks when auto-building** to replace everyone. Rebuilding with unchanged settings can return the same optimal team. The spending solve reserves part of the approximately 20-second total solver limit for the rating tie-break. Results state whether maximum spending and the rating tie-break were proven. If the solve times out, any returned squad is still validated; a failed solve preserves existing picks. Squad badges continue showing Random Forest estimated FC27 ratings.

## Solver timeout recovery

A minimum-cost assignment first checks whether a valid XI fits the budget, respecting eligibility, unique players and protected picks. That cheapest XI is only a starting point. Fast assignments at different cost/rating trade-offs and affordable player upgrades produce a stronger reserve team before the exact solve. Highest total rating prioritizes quality; Use as much budget as possible prioritizes spending with ratings as a tie-break.

If the timed exact optimizer returns no usable squad, the app displays the improved reserve and explicitly states that optimality is not proven. A worse solver incumbent cannot replace a better reserve. Infeasible budgets still report the minimum required budget. Simulated timeouts on the bundled full dataset with a €500m budget produced €500m spending in the spending strategy and €498m in the rating strategy; these are regression examples, not guarantees for other filters, formations or data.
