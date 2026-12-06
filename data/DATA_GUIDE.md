# Combined FC27 player dataset

Mercato automatically loads `data/combined_players.csv`. The FC26 ratings source has been replaced with the user-supplied **EA SPORTS FC 27 Player Ratings/players.csv**, labeled `fc27` with snapshot date **12 September 2026**. This edition/date is taken from the supplied file; it has not been independently verified with EA.

## Sources and result

- Bundled ratings source: `data/source/fc27_players.csv`, 19,789 records (17,849 men's and 1,940 women's records).
- Existing Transfermarkt source: `5.7M+ Records -Most Comprehensive Football Dataset.zip`, with 92,671 profiles and 69,441 valuation records. The original ZIP remains in Downloads.
- Combined usable pool: **10,271 players**, including **1,080 goalkeepers**.
- Ratings, clubs, positions and nationalities come from FC27. Ages are calculated at its snapshot date.
- Player names use the FC27 common name, falling back to first + last name. IDs use Transfermarkt IDs with a `tm_` prefix; EA IDs remain in `ea_id`.

| Matching outcome | Records |
| --- | ---: |
| Included | 10,271 |
| Unmatched | 6,099 |
| Needs identity review | 923 |
| Missing or zero valuation | 556 |
| Outside Transfermarkt gender coverage | 1,940 |

Each source record has one outcome in `matching_audit.csv`. Included matches: 10,161 exact normalized names and birth dates; 110 similar names with matching birth dates and nationality. Conflicting identities and ambiguous matches are excluded. The current Transfermarkt source covers men's football, so women's records are not matched against that pool. No fictional market values are substituted.

## Identity matching

EA and Transfermarkt IDs are separate namespaces and are never joined directly. Matching requires the same full birth date. Name normalization handles accents, case, punctuation and trailing numeric profile IDs. Exact normalized name matches must have no nationality conflict. Similar names require at least 0.90 character/token-order similarity, matching nationality and sufficient separation from alternative candidates. Many-to-one identity conflicts are excluded. Similarity is a string score, not a probability of a correct match.

## Historical prices

The app's price column is **`market_value_eur` from Transfermarkt**. Included valuations range from **1 December 2024 to 11 September 2025**. All 10,271 are more than one year older than the new ratings snapshot. Updating the ratings does not update these prices, and they are not verified current transfer prices or actual fees. The former FC26 one-year valuation window has therefore been replaced by a rule retaining positive, valid, dated values on or before the ratings date. `valuation_date` and `valuation_age_days` expose their age. Wages and transaction fees remain excluded.

`club` comes from the newer ratings file; the older profile club is preserved as `transfermarkt_club`. `ea_club`, `ea_league`, `ea_positions`, `rating_source` and `edition` retain provenance. No FC26 attributes or target ratings are carried forward into the replacement dataset.

## Attributes and positions

Outfield headline attributes are preserved, with `physicality` renamed to `physical`. Primary position and all alternate positions are combined into one eligibility list, with duplicate mapped roles removed. Position mappings: CDM → DM; CAM → AM; LM/RM → LW/RW; LWB/RWB → LB/RB; CF → ST. These approximations support the existing formation slots.

For goalkeepers, the supplied six headline columns represent diving/handling/kicking/reflexes/speed/positioning. They must not be treated as outfield pace/shooting/etc. The app instead calculates their six outfield attributes using the existing component formulas below. `goalkeeping` is the mean of diving, handling, kicking, positioning and reflexes for every player. Missing required components are excluded; no invented zero ratings are substituted. All attributes use the 0–100 scale and are rounded to two decimals. `attribute_method` identifies derived goalkeeper rows.

| Attribute | Goalkeeper component formula |
|---|---|
| Pace | 50% acceleration + 50% sprint speed |
| Shooting | 45% finishing + 20% shot power + 20% long shots + 5% volleys + 10% penalties |
| Passing | 35% short passing + 25% vision + 20% long passing + 10% crossing + 5% curve + 5% free-kick accuracy |
| Dribbling | 35% skill dribbling + 30% ball control + 20% agility + 15% balance |
| Defending | 40% defensive awareness + 30% standing tackle + 15% sliding tackle + 15% interceptions |
| Physical | 45% strength + 30% stamina + 15% aggression + 10% jumping |


## Training target

`ea_overall` contains the supplied FC27 `overall_rating` and is the target for the ten retrained AI estimators. The seven attributes are the only prediction inputs. Source IDs, market values, names, dates, clubs and age are not model features. See [AI guide](../AI_GUIDE.md) for held-out metrics and limitations.

## Rebuild and checks

From the project directory in PowerShell:

```powershell
.\.venv\Scripts\python.exe combine_datasets.py
.\.venv\Scripts\python.exe train_model.py
.\.venv\Scripts\python.exe -m unittest -v
```

The first command uses the bundled FC27 source CSV and the Transfermarkt ZIP in Downloads. Optional arguments: `--ratings-csv "D:\source\players.csv"`, `--downloads "D:\datasets"`, `--output-dir "D:\prepared"`. `combine_fc27.py` implements the current preparation; `combine_datasets.py` retains the original matching helpers and delegates its command-line rebuild to FC27. Original FC26 inputs are no longer required for rebuild or runtime. Previous development backups are kept outside the submission project.

The merge report records counts, exclusions, role coverage, dates, stale-price counts and source SHA-256 hashes. Checks reconcile included identities, market values, overall ratings, clubs and attributes with the local source files, validate goalkeeper conversions and formation eligibility, and exercise the app and AI optimizer. Runtime needs no network, SQL database or API key.
