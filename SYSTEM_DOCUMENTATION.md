# Mercato: Football Player Recommendation and Squad-Building System

## 1. Project idea and purpose

Mercato helps users discover football players, compare their abilities and assemble an eleven-player squad within a transfer budget. Its purpose is to combine player quality, position eligibility and financial constraints in one decision-support application.

The system brings together football attributes from a supplied FC27 ratings dataset and historical market-value estimates from Transfermarkt. A trained Random Forest estimates player ratings, while a separate optimization process selects a valid team. The interface presents the results through player cards, comparison charts and a formation-based football pitch.

The application has three main sections: **Recommendations**, **Compare players** and **Build your XI**.

## 2. Data and preprocessing

The supplied FC27 file contains **19,789 players**. After matching identities with the available Transfermarkt data and checking market values, the application uses **10,271 players**, including **1,080 goalkeepers**.

The main preparation steps are:

- Normalize names for matching, handling capitalization, accents and punctuation.
- Match identities using full birth dates, names and nationality. EA and Transfermarkt IDs belong to different systems and are not joined directly.
- Exclude uncertain matches and players without positive, usable market values. Women's records are excluded because the existing Transfermarkt pool does not cover them.
- Combine primary and secondary positions into one record per player and standardize position codes, such as CDM to DM and CAM to AM.
- Calculate age at the ratings snapshot date and validate numeric fields, unique IDs and attribute ranges.
- Prepare comparable goalkeeper attributes from detailed component ratings. The source goalkeeper headline columns have different meanings from outfield attributes, so they are not used directly as outfield skills.

The prepared data is stored in a local CSV. A matching audit records the inclusion or exclusion outcome for every source player, and a merge report summarizes the preparation results.

Ratings are labeled **12 September 2026** in the supplied file. Market values are dated **1 December 2024 to 11 September 2025**. These are historical estimates and should not be presented as current verified transfer prices. Clubs and positions come from the ratings file; budget calculations use Transfermarkt's market values.

## 3. What the AI model does

Mercato uses **Random Forest regression** to estimate FC27 overall ratings. Regression predicts a numerical value; here, the output is a rating on a 0–100 scale.

### Model inputs

| Attribute | What it represents |
| --- | --- |
| Pace | Speed-related ability |
| Shooting | Finishing and shooting ability |
| Passing | Passing and distribution ability |
| Dribbling | Ball control and dribbling ability |
| Defending | Defensive ability |
| Physical | Physical attributes such as strength and stamina |
| Goalkeeping | A composite of diving, handling, kicking, positioning and reflexes |

The training target is the player's existing **FC27 overall rating**. Names, IDs, age, club, nationality and market value are not prediction inputs. Age, club and nationality support user filtering; market value also limits squad spending.

### Training and rating calculation

There are **ten models**, covering GK, CB, LB, RB, DM, CM, AM, LW, RW and ST. Each is trained using players eligible for that position, including eligible secondary positions.

Each model contains **100 decision trees**. During training, the trees learn relationships between attributes and source overall ratings. A tree estimates a rating from the training examples that reach its final branch. The Random Forest averages the predictions from its trees:

**Estimated rating = sum of the 100 tree predictions ÷ 100**

Predictions are limited to 0–100 and displayed to two decimal places. These learned predictions are used consistently in recommendations, position-specific comparisons, squad cards, squad lists and exported squads.

### Evaluation and meaning

Player identities are split into **80% training and 20% testing** before position groups are formed. A player cannot enter both groups through different positions. After evaluation, the production models are fitted again using all eligible labeled players.

The recorded held-out mean absolute error ranges from approximately **0.72 to 1.09 rating points**, depending on position. This measures average prediction error, not a percentage of correctly classified players.

The models estimate the supplied game's overall ratings. They have not been trained to predict future match performance or transfer success. Secondary positions share the player's overall training target rather than having independently measured performance labels.

## 4. How the main features work

### Recommendations

The user selects a position and can filter players by age, price range, nationality and club. Mercato first removes players who do not meet those conditions or lack the selected position. It then estimates ratings for eligible players and displays the **top five**, or fewer when fewer qualify.

Players are ranked by their displayed AI rating, with lower market value breaking ties. Cards show identity information, market value, attributes and valuation date. A rating-per-million metric helps compare estimated ability relative to price.

### Compare players

Users can compare **up to four players** through matching cards and a grouped attribute chart. Each player has a consistent color across the cards and chart. A BEST marker identifies the highest attribute among the selected players, including ties.

**All positions** compares attributes and prices directly. Selecting a specific position restricts choices to eligible players and includes that position's Random Forest rating. Incompatible selections are removed when the comparison position changes.

### Build your XI

Users choose a formation, set a total transfer budget and select players manually or use auto-build. Squad filters for age, nationality and club are independent of recommendation filters.

The system supports **12 formations**: 4-3-3, 4-2-3-1, 4-4-2, 4-1-4-1, 4-4-1-1, 4-3-1-2, 4-1-2-1-2, 4-2-2-2, 3-4-3, 3-5-2, 3-4-2-1 and 5-3-2.

Each formation defines eleven position slots. Every selected player must be eligible for their assigned slot, appear only once and fit the available budget. Squad count, total value and remaining budget update after changes.

The Pitch view displays the team in formation; the List view displays the same squad as a table. Both use AI ratings. Users can replace players, remove players, clear the squad and export it as CSV. Shirt colors are illustrative.

## 5. Automatic squad selection

The **AI model estimates ratings**; the **optimizer selects the combination of players**. These are separate tasks.

| Strategy | Selection objective |
| --- | --- |
| Highest total rating | Maximize the combined AI ratings of the eleven players while respecting the budget. |
| Use as much budget as possible | Maximize total market value without exceeding the budget, then maximize ratings among squads with the same spending. |

Spending priority can select more expensive players with lower ratings. An exact match to the budget may not exist for the available players and constraints.

**Keep manual picks** protects players the user added manually or explicitly chose to keep. Auto-generated players remain replaceable on later builds. The user can release protected players or disable protection. Rebuilding with unchanged settings can return the same best team.

The optimizer enforces formation slots, position eligibility, unique players, protected picks and the budget. A fast assignment first checks feasibility. Rating-and-cost trade-offs and affordable upgrades create a strong reserve team before the time-limited integer optimization runs.

If the exact optimizer cannot return a usable result, the system can display the verified reserve squad. Such results are labeled as a fallback with optimality unproven. If no eligible team fits, the system reports the limitation, including a minimum required budget where available. Failed builds preserve the existing squad.

## 6. Overall workflow and technology

The workflow is: **prepare and match data → apply user filters → estimate ratings → rank or compare players → select a valid squad → display and export results**.

Streamlit provides the interface. pandas and NumPy handle data processing, scikit-learn provides the Random Forest models, SciPy handles assignment and integer optimization, and Altair creates comparison charts. Data is stored in CSV files and squad selections are held in session memory, without a database.

Mercato provides structured support for player selection. Its current decisions do not account for chemistry, injuries, wages, contract terms, transaction fees or real-world transfer availability. Its usefulness depends on the quality and dates of the supplied ratings, identity matches and market-value estimates.
