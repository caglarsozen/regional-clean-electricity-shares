# Regional clean-electricity shares

Reproducible analysis and verification code for regional clean-electricity shares, directional power flows and temporal netting in the United States, Denmark and New Zealand.

The question is whether every allowed assignment of measured energy to uses supports a specified source share. Netting opposite directions can preserve balance at every node while removing a feasible assignment. The threshold in these tests is 25%. This is a retrospective accounting study. No issued certificate, contemporaneous release or unobserved source label is treated as ground truth.

## Supplement S8 (R16)

[Download Supplement_S8_R16.zip](./Supplement_S8_R16.zip?raw=true) · [SHA-256 checksum](./Supplement_S8_R16.sha256) · [Prepare S1 from R5](./prepare_s8.py)

This exploratory extension checks which hourly accounts must be inspected, even if the reader knows how the summary was produced. In the primary 2025 US reconstruction, exact directional totals required checking 94 of 364 study files. Reporting net transfers and rounding cancellations up to 1,000 MWh required 192. The alternative reconciliation required 94 and 193. A neighbour rule attained both minima. If the same hours are stored in indivisible monthly files, all twelve are needed. These tests concern information and file access, not the accuracy of administrative certification.

S8 also checks exact directional volumes for Danish zones, the effects of the 2025 demand boundary and balance tolerance, 2020 exclusions, and the concentration of reporting savings. It reproduces Tables 12 and D.13. All outcomes were already known when designing these exploratory checks.

### Offline replay of S8 from this repository

Use a checkout or download the files from the same commit. Keep the original ZIPs for [R5](./Replication_R5.zip?raw=true), [S2](./Supplement_S2_R6.zip?raw=true), [S3](./Supplement_S3_R7.zip?raw=true), [S6](./Supplement_S6_R12.zip?raw=true), [S7](./Supplement_S7_R14.zip?raw=true) and S8 beside `prepare_s8.py`. Start in that directory, using a clean extraction directory for S8. The helper reconstructs the original standalone S1 from the 30 files in R5's `daily/` directory and verifies its SHA-256. If you already have the standalone S1 from the journal package, it verifies it in place. No data download or login is needed during replay.

~~~console
python prepare_s8.py
python -m zipfile -e Supplement_S8_R16.zip S8
python S8/rebuild.py .
~~~

Tested with CPython 3.13.3. Recompressing S1 requires compatible zlib output. The verified standalone S1 is an alternative. The default demonstration requires only the standard library. To check the 53,487 daily bounds and 775 additional flow calculations with a second solver, use `python S8/rebuild.py . --dinic` with NumPy and SciPy. The S8 README documents the inputs, units, assumptions and all eleven outputs. Keep the ZIPs unopened for these commands. The following sections describe separate upstream analyses.

## Supplement S7 (R14)

[Download Supplement_S7_R14.zip](./Supplement_S7_R14.zip?raw=true) · [SHA-256 checksum](./Supplement_S7_R14.sha256)

Which hourly files must a reader open to check all positive daily net claims? Under the specified release of cancellation ceilings, 94 of 364 dates required hourly inspection in the primary US replay. The neighbour rule matched the full network on every one of the 3,832 claims. Changing the reconciliation retained the count of 94 but replaced 12 dates. The experiment concerns access to constructed daily files. It does not measure an agency's decision accuracy or labour costs.

**Extract S7 into its own empty folder, separate from R5 and S2–S6.** The two folders have different scripts named `rebuild.py`. To reproduce Table 11 and the checks offline, use Python 3.13.3 with NumPy 2.5.5, SciPy 1.18.1 and pandas 2.3.3. Leave assertions enabled. Run the following from the S7 folder.

~~~console
python rebuild.py
python rawcheck.py --rerun
python localproof.py --rerun
~~~

See the enclosed README for the 15 reproducible outputs, solver checks, independent CSV parsing and exploratory comparisons. The optional 2024 comparison uses a separate GridEmissions input. For that comparison place the verified `EIA930_2024_Jan_Jun_elec.csv` in `processed/` beside `screening/` at the root of the extracted R5 and S2 files, even if a copy already exists under `daily/processed/`. After the above commands run `python rerun/historical.py PATH_TO_R5_AND_S2` from S7. Use the absolute path to the common parent of `processed/` and `screening/`.

Source of the four 2025 Form EIA-930 balance and interchange files is the [U.S. Energy Information Administration](https://www.eia.gov/electricity/gridmonitor/) (December 2026 release, retrieved 18 December 2026). See the [data definitions](https://www.eia.gov/electricity/930-content/about.html) and [reuse terms](https://www.eia.gov/about/copyrights_reuse.php). The accounts, comparison rules and interpretations are the authors' own.

## Supplement S6 (R12)

[Download Supplement_S6_R12.zip](./Supplement_S6_R12.zip?raw=true) · [SHA-256 checksum](./Supplement_S6_R12.sha256)

How few consecutive, balanced accounts preserve the hourly 25% classifications of both Danish zones? In 2021 the minimum was 284 accounts across 265 eligible dates. The regular grid used 309 and the adapted Ward hierarchy used 305. Choosing the smaller count on each date used 300. No 2020 date passed the locked data checks. A simpler adjacent merge rule matched the minimum on all 1,262 dates in an exploratory comparison. These are retrospective results about record counts. They do not measure agency decisions, costs or bytes.

Unpack [R5](./Replication_R5.zip?raw=true), [S4](./Supplement_S4_R8.zip?raw=true), [S5](./Supplement_S5_R10.zip?raw=true) and S6 together in a new directory. Use Python 3.13 with the R5 dependencies, assertions enabled and time-zone data for Europe/Copenhagen. From the parent of `daily/`, `earlier/`, `decision_study/`, `field_r10/` and `release12/`, run

~~~console
python release12/rebuild.py
~~~

This rebuilds Table 10 and the underlying comparisons offline. See `release12/README.md` for data versions, checks and interpretation. The 2020–2021 observations are from [Energinet, Energi Data Service](https://www.energidataservice.dk/) under [CC BY 4.0](https://www.energidataservice.dk/terms-and-conditions).

## Supplement S5 (R10)

[Download Supplement_S5_R10.zip](./Supplement_S5_R10.zip?raw=true) · [SHA-256 checksum](./Supplement_S5_R10.sha256)

How much does the order of review matter after both rules first clear all guaranteed claims? This comparison uses 2022 Danish settlement and exchange records and the 2023 records from S4. It reports results per date file and per claim, including a tie in the exploratory 2022 comparison at equal claim counts. The separate offline review tool has no institutional case data. Its checks cannot validate actual decisions, the origin of labels or whether a complete batch was available when a selection was made.

Extract [R5](./Replication_R5.zip?raw=true), [S4](./Supplement_S4_R8.zip?raw=true) and S5 together. From the parent of `daily/`, `earlier/`, `decision_study/` and `field_r10/`, run the following command with the R5 dependencies and Copenhagen time-zone data.

~~~console
python field_r10/run.py
~~~

This regenerates 14 outputs offline. See `field_r10/README.md` for the design and `field_r10/FIELD.md` for the scope of paired review. Source data from [Energinet, Energi Data Service](https://www.energidataservice.dk/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We compressed the responses, aligned hours, screened dates and calculated bounds, rankings and review outcomes. No provider endorsement is implied.

## Supplement S4 (R8)

[Download Supplement_S4_R8.zip](./Supplement_S4_R8.zip?raw=true) · [SHA-256 checksum](./Supplement_S4_R8.sha256)

Which date files should an auditor open first? This retrospective comparison uses Danish settlement and exchange records from 2023. The ranking rules use the same monthly number of date files. Hourly bounds determine whether a regional share is guaranteed within the model. The decisions are constructed for the study. They are not recorded certificate approvals or rulings by a registry.

Extract S4 and [Replication_R5.zip](./Replication_R5.zip?raw=true) into one folder so that `decision_study/`, `earlier/` and `daily/` are siblings. With Python 3.13 and Europe/Copenhagen time-zone data, run the following command from that folder.

~~~console
python decision_study/run.py
~~~

This single offline command rebuilds all eight outputs. S2 and S3 are optional for this step. See `decision_study/README.md` for the design, frozen inputs, later sensitivity analysis and decision definitions.

Data source: [Energinet, Energi Data Service](https://www.energidataservice.dk/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We compressed the two responses, matched hours and zones, screened dates and calculated the accounts and rankings. Energinet has not endorsed the analysis. All earlier archives are unchanged.

## Supplement S3 (R7)

[Download Supplement_S3_R7.zip](./Supplement_S3_R7.zip?raw=true) · [SHA-256 checksum](./Supplement_S3_R7.sha256)

S3 compares the Danish accounts with hourly technology and routing declarations for 2025. Extract S3 and [Replication_R5.zip](./Replication_R5.zip?raw=true) together so that `operator_study/`, `earlier/` and `daily/` are siblings. With the packages in `earlier/requirements.txt`, run the following offline from the parent folder.

~~~console
python operator_study/assess.py
python operator_study/bridge.py
python operator_study/verify.py
~~~

The daily shares are the authors' reconstructions. They do not establish that an operator issued an incorrect certificate or changed a decision. The transfer comparison concerns domestic Danish wind and solar. The two outcome counts have different denominators.

Source for the transformed hourly data and records: [Energinet, Energi Data Service](https://www.energidataservice.dk/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We joined, filtered and aggregated the series and computed bounds and daily estimates. See `operator_study/README.md` for dataset links, coverage, the optional raw-data check and limitations. S3 can be run independently of S2. The R5 and S2 archives are unchanged.

## Supplement S2 (R6)

[Download Supplement_S2_R6.zip](./Supplement_S2_R6.zip?raw=true) · [SHA-256 checksum](./Supplement_S2_R6.sha256)

S2 extends the R5 package below. Extract both archives into the same folder so that `screening/`, `earlier/` and `daily/` are siblings. From that folder, run

~~~console
python screening/compare.py
python screening/sensitivity.py
~~~

These offline checks use the Python standard library. The first reproduces the five screening rules on all 1,851 positive daily net claims in two separate study frames. The second compares the daily bounds at all positive integer percentage thresholds. The exercise is exploratory. The primary threshold remains 25%.

For a new optimization run, see `screening/README.md` inside S2 for dependency versions, the required US provider input and the `--recompute` option. The R5 archive remains unchanged.

## R5 replication package

[Download Replication_R5.zip](./Replication_R5.zip?raw=true) · [SHA-256 checksum](./Replication_R5.sha256)

The complete R5 package for *When Can Regional Clean-Electricity Shares Be Certified?* regenerates **Tables 1–9 and Figures 1–4**. Download the linked ZIP, extract it into a fresh directory and use Python 3.13 with the dependencies listed in `earlier/requirements.txt`. From the folder containing `rebuild.py`, run

~~~console
python rebuild.py
~~~

The command checks the included files and rebuilds the exhibits offline. The archive has two study folders.

- `earlier/` reproduces Tables 1–8 and the four figures from the [original release](https://github.com/caglarsozen/regional-clean-electricity-shares/tree/1972b8d0076a4cd6b380f51d33a8696dd1033cc6).
- `daily/` contains Supplement S1, the daily decisions, exclusions, verification code and the input files for Denmark in 2025. Its README provides commands for Table 9 and the separate provider-level checks.

The daily study counts apparent passes unsupported by the hourly accounts at a 25% threshold. The US comparison covers 61 targets and 9,699 eligible target-days. The Danish comparison covers two zones and 666 eligible zone-days. The rates among positive claims are 53/1,699 and 5/152, respectively. The earlier overlapping daily and six-hour examples do not enter those denominators. The figures describe the specified accounting tests. They cannot measure a global rate or an operator's actual reporting errors.

The 2025 Danish inputs are credited to [Energinet, Energi Data Service](https://www.energidataservice.dk/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The authors derived the daily accounts and results. No provider endorsement is implied. For R5, the 2024 US and the New Zealand source files remain with their providers. Both study folders give access instructions and version checks.

## Earlier analysis in the repository root

The root scripts below reproduce the earlier analysis independently. Use R5 for Tables 1–9 and Figures 1–4, then follow the S6 instructions for Table 10.

### Run the offline checks

Use Python 3.13 with the package versions in requirements.txt and the IANA time zone database. Run in a fresh checkout using an environment in which the dependencies are already available. Do not disable assertions. The following command verifies the compressed output files, restores them under results/, recreates the eight editable tables and four PDF plots and checks the plotted quantities, cases, thresholds, precision and labels. It makes no network requests. LaTeX is unnecessary.

~~~console
python replay.py
~~~

The numerical software was tested with Python 3.13.3. Each program runs in sequence with a 290-second timeout and one numerical thread. The script refuses to restore a different CSV on top of an existing result. To recheck results after a new calculation, use `python replay.py exhibits`. In a different computing environment, the last digits of floating-point quantities and graphics metadata may vary.

### What to check

- The original California and Danish panels comprise 70 regional days and 280 six-hour blocks nested in those days. Three daily and one shorter signed passes were unresolved hourly. The overlapping observations cannot estimate an error rate elsewhere. The results are sensitive to calendar boundaries and the list of designated sources.
- The later New Zealand application is separate. For wind and solar, signed netting excluded a feasible hourly endpoint on 268 of 362 island-days while leaving the 25% free-allocation decision unchanged. Under proportional sharing two shorter observations change on 31 May 2025. They cease to change under the exploratory label sensitivity.
- An hourly-supported pass has lower endpoint at or above 25%. A definite failure requires a strictly smaller upper endpoint. An open outcome is denoted by ?. The endpoint exclusion diagnostic uses one part in a million of share. It never modifies a decision threshold. Every comparison uses the same observations, source rule, denominator and clock within its scenario.
- Files are identified by their base names in the following descriptions. The archive under derived/ has one ZIP per CSV and a JSON manifest with SHA-256 digests of uncompressed bytes. The results are transformed outputs. To avoid republishing the terminal series, the period ledger and connection-level diagnostics are generated locally only.

| Files in results/ | Contents |
|---|---|
| original, blocks, hours | Original-code benchmark, main estimates and supporting hourly calculation. Keys are area, label and hours for blocks. D is load in MWh. Y, N and ? denote pass, fail and open. H uses hours, G pools directions separately, N nets signed exchanges. A suffix lo or hi gives an endpoint share. P uses mixing, B uses two cuts, C corrects the signed cut. |
| witnesses, crossings | Individual hour and cut evidence for the four unsupported passes, in MWh. |
| synthetic, thresholds | Integer grid of synthetic accounts and exploratory threshold sweep. |
| release, precision | Signed-only supply bounds, a global cap, pairwise caps and an exploratory upward-rounding check. The cap counts each opposing pair once. |
| replication, context_PJM, context_ERCO | Separate retrospective scenarios on the same archive and two earlier hourly topology comparisons. These are excluded from the original denominator. |
| nz_blocks, nz_stress | Both islands and source lists at five resolutions. Local start minus one means a day. Other starts are 00, 06, 12 and 18. J uses half-hour directions, H nets within an hour, G pools hourly directions, N nets across the block, G30 pools native directions. Energy is kWh. l and u are amounts, pl and pu are proportional-sharing amounts. +, - and ? denote pass, fail and open. WS means wind and solar. WSHG includes hydro and geothermal as well. |
| nz_summary, nz_stress_summary | Counts for each pair of resolutions under free allocation and mixing. The stress rule frees all labels at each point and period with a mismatch between injection and estimated production. |

### Recompute from provider files

The offline path above is a check on derived results. To rerun the physical-account reconstruction, first restore the supplied comparison records with `python replay.py restore`. Preserve the exact source paths and versions below. inputs.sha256 and nz/manifest.json pin the vintages. New downloads can differ even when the provider's name is unchanged. A changed input is a distinct replication.

### California and Denmark

1. Obtain the January–June 2024 table from [GridEmissions](https://github.com/jdechalendar/gridemissions) in the [processed archive](https://gridemissions.s3.us-east-2.amazonaws.com/processed.tar.gz). The archive exceeds 1 GB. Place only the matching file under processed/ as listed in inputs.sha256. The snapshot actually ends on 15 June. Apply [EIA definitions](https://www.eia.gov/electricity/930-content/about.html). The primary dates are UTC labels for weeks starting 8 January, 4 March, 8 April and 13 May. The target contains BANC, CISO, IID, LDWP and TIDC. Its designated sources are wind, solar and nuclear.
2. Obtain [settlement](https://api.energidataservice.dk/dataset/ProductionConsumptionSettlement?start=2024-04-08&end=2024-04-15) and [foreign exchange](https://api.energidataservice.dk/dataset/ForeignExchange?start=2024-04-08&end=2024-04-15) JSON from Energinet's Energi Data Service. Apply the same date queries for 8–15 January and 4–11 March 2024. The end date is exclusive in local time. Save 336 rows per dataset and window under the six paths in inputs.sha256. Wind and solar are designated. Keep external exchange directions separate, net only the delivered Great Belt transfer and hold the residual withdrawal fixed. The Danish transformed results credit Energinet under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Provider serialization, ordering or revisions may preclude a byte-exact replay.
3. Run the estimators. The separate scripts read the provider records again. The archived original-code benchmark and earlier context files are retained for comparison.

~~~console
python replay.py original
python replay.py independent
python replay.py exhibits
~~~

### New Zealand

[www.emi.ea.govt.nz provided by the Electricity Authority (New Zealand)](https://www.emi.ea.govt.nz/Wholesale/Datasets). See the [data definitions](https://www.emi.ea.govt.nz/Content/About_datasets.pdf) and [terms](https://www.emi.ea.govt.nz/LegalInformation). Attribution applies to the transformed results. The provider does not endorse this analysis. Use the explicit network stage below for 25 files totalling about 38 MB. The frozen URLs, hashes and retrieval dates are in nz/manifest.json. No individual terminal series or original provider files are distributed here.

~~~console
python replay.py nzfetch
python replay.py nz
python replay.py exhibits
~~~

The first six months of 2025 have 8,690 half hours in Pacific/Auckland. Injected and withdrawn quantities are recorded separately at Haywards and Benmore. Assign each delivered transfer using the receiving meter. Count Tiwai only in grid offtake. The target is grid offtake, excluding energy consumed behind that boundary. Match estimated plant labels at each connection and time up to the smaller of total plant output and metered injection. Unmatched injection can take either label. The two fixed label lists do not trace battery charge. The independent check reads the files using CSV strings, cross-checks fuel with technology codes, enumerates four cuts, solves for feasible signed label transfer, and compares a separate matrix solution for mixing. The local output audit/nz_verification.json records these checks.

### Scope and provenance

Original scripts were developed with AI assistance. Their tests verify accounting results conditional on the supplied data and definitions. Revisions, missing provider series and institutional interpretations require separate assessment. The code and data do not establish compliance with a procurement program. Raw files remain subject to provider terms. No third-party data licence is implied by the availability of this repository.
