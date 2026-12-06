# Mercato trained recommendation model

Mercato now includes ten trained random-forest models, one for each supported position. Everything runs locally, with CSV files and no database or API key.

## Using it

- In **Recommendations**, the app uses Random Forest to rank the top five eligible players by estimated FC27 rating. Age, price, nationality and club filters still apply. 
- In **Build your XI**, choose Highest total rating or Use as much budget as possible. The rating strategy maximizes the sum of estimated ratings while enforcing the formation, budget, unique players and any locked picks.
- Squad pitch badges, list ratings, CSV export and manual player ordering use Random Forest estimated FC27 ratings throughout the application. Position-specific comparisons use the same Random Forest ratings. AI cards explicitly say **AI estimated rating**.
- Held-out evaluation results are documented below and in `models/training_report.json`.

## What the model learns

The training target is the existing `ea_overall` rating. Inputs are pace, shooting, passing, dribbling, defending, physical and goalkeeping. Each position's model trains only on eligible players. IDs, names, club, nationality, age and market value are not model inputs. Price and age remain user filters; price also constrains team building.

This is a supervised rating estimator used for ranking. It learns from source FC27 ratings using the seven football attributes. FC27 overall ratings are a proxy for game-rated ability, not evidence of successful transfers. A secondary position shares the player's overall rating, so this is not a separately labeled measure of performance in every role.

## Evaluation

The 10,271 player identities are split once into 80% training and 20% test sets with seed 42, before creating position subsets. A player cannot appear on both sides through a secondary position. Every role uses a random forest with 100 trees, maximum depth 14 and minimum leaf size 3. No hyperparameter search was performed on the test set.

| Position | Held-out MAE | Mean-rating baseline MAE |
| --- | ---: | ---: |
| GK | 0.74 | 5.42 |
| CB | 0.72 | 4.03 |
| LB | 0.93 | 4.34 |
| RB | 0.95 | 4.37 |
| DM | 1.09 | 4.55 |
| CM | 1.09 | 4.72 |
| AM | 1.05 | 4.94 |
| LW | 0.98 | 4.41 |
| RW | 1.00 | 4.56 |
| ST | 1.03 | 4.74 |

MAE is the average absolute error in FC27 rating points: lower is better. The baseline always predicts the mean rating of training players for that role. An average error around one point is good for reconstructing these ratings, but individual errors may be larger. Small differences between players should not be treated as decisive.

After evaluation, production models are refitted on all eligible labeled players. Live rankings therefore include players seen in production training; they are not fresh test results. The test measures same-snapshot rating reconstruction, not future-season generalization. Match performance, injury data, scout judgments, or transfer outcomes would be needed to train and evaluate a real-world success model. The model does not forecast market prices or establish that its rankings outperform expert scouting.

## Files and retraining

- `ml_model.py`: training, data compatibility checks and prediction.
- `train_model.py`: reproducible training command.
- `models/player_model.joblib`: bundled fitted models.
- `models/training_report.json`: metrics, evaluation split IDs, versions and data signature.
- `test_ml.py`: model, filtering and valid-squad integration checks.

From the project folder in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe train_model.py
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The bundled model is already trained. Retrain if the ratings, attributes, positions or player identities change, or if you change the scikit-learn version. The app stops with a recovery message when the model is unavailable or incompatible. Restore the bundled model or retrain it. Only load the locally generated/bundled model file; serialized Python models are not a safe format for untrusted uploads.

Implementation references: [scikit-learn random forests](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestRegressor.html) and [model evaluation](https://scikit-learn.org/stable/model_selection.html).


## Auto-build strategies

Build your XI offers two independent strategies. **Highest total rating** remains the default and maximizes total Random Forest estimated ratings. **Use as much budget as possible** first maximizes total market value within the budget, then maximizes the selected ratings among squads with the same spending. Spending priority can select lower-rated expensive players. An exact budget match may not exist.

Both respect the formation, position eligibility, filters, unique players and locked picks. Switching strategy keeps the current team; use Auto-build to generate a new result. Only manually added or explicitly protected players are locked. Auto-generated players remain replaceable on later builds. Use the selected-slot button to keep or release a player, or turn off **Keep manual picks when auto-building** to replace everyone. Rebuilding with unchanged settings can return the same optimal team. The spending solve reserves part of the approximately 20-second total solver limit for the rating tie-break. Results state whether maximum spending and the rating tie-break were proven. If the solve times out, any returned squad is still validated; a failed solve preserves existing picks. Squad badges continue showing Random Forest estimated FC27 ratings.

## Solver timeout recovery

A minimum-cost assignment first checks whether a valid XI fits the budget, respecting eligibility, unique players and protected picks. That cheapest XI is only a starting point. Fast assignments at different cost/rating trade-offs and affordable player upgrades produce a stronger reserve team before the exact solve. Highest total rating prioritizes quality; Use as much budget as possible prioritizes spending with ratings as a tie-break.

If the timed exact optimizer returns no usable squad, the app displays the improved reserve and explicitly states that optimality is not proven. A worse solver incumbent cannot replace a better reserve. Infeasible budgets still report the minimum required budget. Simulated timeouts on the bundled full dataset with a €500m budget produced €500m spending in the spending strategy and €498m in the rating strategy; these are regression examples, not guarantees for other filters, formations or data.
