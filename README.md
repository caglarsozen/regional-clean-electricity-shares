# Regional clean-electricity shares

Reproducible analysis and verification code for regional clean-electricity shares, directional power flows and temporal netting in California, Denmark and New Zealand.

The question is whether every allowed assignment of measured energy to uses supports a specified source share. Netting opposite directions can preserve balance at every node while removing a feasible assignment. The threshold in these tests is 25%. This is a retrospective accounting study. No issued certificate, contemporaneous release or unobserved source label is treated as ground truth.

## Run the offline checks

Use Python 3.13 with the package versions in requirements.txt and the IANA time zone database. Run in a fresh checkout using an environment in which the dependencies are already available. Do not disable assertions. The following command verifies the compressed output files, restores them under results/, recreates the eight editable tables and four PDF plots and checks the plotted quantities, cases, thresholds, precision and labels. It makes no network requests. LaTeX is unnecessary.

~~~console
python replay.py
~~~

The numerical software was tested with Python 3.13.3. Each program runs in sequence with a 290-second timeout and one numerical thread. The script refuses to restore a different CSV on top of an existing result. To recheck results after a new calculation, use `python replay.py exhibits`. In a different computing environment, the last digits of floating-point quantities and graphics metadata may vary.

## What to check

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

## Recompute from provider files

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

## Scope and provenance

Original scripts were developed with AI assistance. Their tests verify accounting results conditional on the supplied data and definitions. Revisions, missing provider series and institutional interpretations require separate assessment. The code and data do not establish compliance with a procurement program. Raw files remain subject to provider terms. No third-party data licence is implied by the availability of this repository.
