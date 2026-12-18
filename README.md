# Pharmaceutical supply disruption research

Measurement work on US drug markets using public federal data. No data use agreement, no
licensed data, no restricted access: every input is downloadable by anyone.

## Current paper

**One market, many names: entity resolution and measurement error in US Medicaid drug markets**

Vasu Atmakuri (Independent Researcher, Dallas TX; ORCID 0009-0007-5955-2466) and
Souseelya Kidambi.

A preprint of this paper was submitted to medRxiv on 17 December 2026 and is in screening,
under a CC BY-NC-ND 4.0 licence. The DOI and link will be added here once it posts.

The paper asks whether the standard way of counting drug suppliers measures what it is taken to
measure, and finds two errors that operate before any supplier is counted.

1. **The market key is wrong twice over.** Markets are conventionally defined by active
   ingredient and dosage form. Dosage form does not record route of administration, so the form
   string "solution" covers oral, topical, ophthalmic and otic products at once. The ingredient
   half is a free-text string that is not normalised, so one product occupies several keys.
   Correcting both, 379 of 3,294 route-aware keys turn out to be duplicates of another key,
   leaving 2,915 markets. The share of national Medicaid dispensing in markets where one
   labeler holds at least 95 percent falls from 14.71 to 10.54 percent, and 26.7 percent of
   apparent near-sole market-quarters are not near-sole once the market is defined properly.

2. **An observed exit is not a supply disruption.** Of the 19 near-sole-labeler exits the
   corrected panel observes, 2 are a documented supply disruption and those two are one recall
   episode. 8 are explained by something that is not a supply failure: a market-wide regulatory
   withdrawal, 3 prescription-to-over-the-counter and product-generation transitions, one
   firm's withdrawal from the Medicaid Drug Rebate Program with its product still marketed, one
   transfer of marketing rights, and 2 markets whose apparent sole supplier is a misspelled
   ingredient string. In 5 more a labeler absent before the exit supplies the market
   afterwards. 4 remain undetermined.

What survives both corrections is a conditional association: among detected exits, markets
whose departing labeler held at least 95 percent collapse below two percent of baseline
dispensing at 42.1 percent against 0.21 percent among matched risk-set controls.

But the collapse result is concentrated in the exits that are not supply failures. Of the 8
collapses among the 19 observed exits, none is one of the 2 documented supply disruptions. All 3
regulatory transitions collapse, as do the market-wide withdrawal and the rebate-programme
withdrawal. Excluding the 8 exits an outside record explains as something other than a supply
failure leaves 2 collapses in 11 events, or 18.2 percent against the pooled 42.1 percent. The
median replacement ratio tells the same story: 0.00 across all 19 observed exits, 0.47 in the
two documented disruptions.

The headline claim is therefore negative. These data do not support the statement that
sole-supplier markets fail to replace lost volume after a supply disruption, because in the
events where a supply disruption is actually documented, part of the volume was replaced.

## Data sources, all public

| source | coverage | notes |
|---|---|---|
| Medicaid State Drug Utilization Data (CMS) | 2016Q1-2026Q1 | national aggregate rows, ~12 GB of CSVs |
| FDA National Drug Code Directory | current | `product.txt`, used for route, form and labeler name |
| openFDA bulk NDC | current and discontinued | needed for products that have left the market |
| FDA structured active-ingredient data | current | `SUBSTANCENAME`, used to validate the key merges |

The per-year panel parts the pipeline reads are committed, under `data/sdud_parts`: 12 MB of
aggregated public data that stands in for 5 GB of raw CSVs for every purpose except rebuilding
them. The raw bulk files are not committed. `DATA.md` records what each input is, whether the
pipeline needs it, and how to restore it; `results/data_inventory.json` carries the size and
SHA-256 of every raw file as it stood when these results were computed.

## Repository layout

- `springer/` the manuscript (`manuscript.tex`), its generated tables and macros, and the
  response to the reviewer
- `scripts/` the full pipeline, one stage per file, driven by `run_all.sh`
- `results/` every analysis output, as JSON and CSV, including the per-event manifests
- `figures/` figures, as PDF for the manuscript and PNG for inspection
- `decisions/` research decision record, including candidates that were tested and rejected,
  and `review_history.md`, the round-by-round log of what internal review found and what changed
- `paper/` earlier drafts, kept for provenance

## Reproducing

See `SETUP.md` for the interpreter and package requirements and the expected data layout. Then:

```
PSDR_ROOT=$(pwd) RESEARCH_ROOT=$(dirname $(pwd)) bash scripts/run_all.sh
```

The run executes 49 analysis stages and then 12 checks, and ends with
`ALL STAGES AND CHECKS COMPLETE`. Stages 0 to 6 rebuild the panels from the raw SDUD and FDA
listings and take the bulk of the runtime; the whole run takes roughly 6 to 8 minutes on a warm
machine, and it has to run in a session that stays alive for its duration. The document build
compiles five PDFs. `springer/manuscript_final.pdf` is the paper, in Springer's journal class
and inside a sixteen-page ceiling. `springer/supplement.pdf` carries the long-form analyses it
refers to and resolves its cross-references out of the paper's `.aux`, so it is compiled last.
`springer/manuscript_with_supporting_analyses.pdf` is the two of them merged into one
self-contained document, for a venue or a preprint that wants a single file.
`springer/manuscript.pdf` is the full-length earlier version the long-form sections are
extracted from, and `springer/manuscript_A.pdf` is an alternative shorter structure; both are
kept because they build and are checked. `springer/icim2027_submission.pdf` is the paper in
Springer's CCIS class for ICIM 2027, generated from `manuscript_final.tex` by
`scripts/build_icim_paper.py` and held inside that venue's fifteen-page limit. Without a TeX distribution the document build is skipped and the run ends with
`ANALYSIS COMPLETE; THE DOCUMENT BUILD WAS SKIPPED`; every analysis number is still produced.

## Why the checks are part of the pipeline

Every number in the manuscript is a generated macro, not a typed figure, and the run refuses to
finish if any of them disagrees with the results it came from. The twelve checks assert, among
other things, that each number in the text traces to an analysis output, that the event flow
reconciles event by event, that every macro the manuscript cites is defined, that each stage
reads only files an earlier stage wrote, that no literal number sits in the prose where a
generated macro belongs, that two runs from the same inputs produce byte-identical outputs, and that the released PDFs
were compiled with a pinned date, so that rebuilding the sources reproduces them byte for byte
rather than differing in an embedded timestamp, and that the ICIM submission build meets that
venue's stated page band, first-page and no-header requirements. Several of these exist because a hand-typed number in an earlier draft
went stale when the cohort changed, which is the failure mode they are there to prevent.

## Detector specification

Events are detected on a dense calendar grid, with a quarter absent from the data read as zero
dispensing, and with a persistence requirement that the labeler not return to half its own
baseline between four and twelve quarters after the exit. Row-counted windows over the observed
quarters alone find 282 events; calendar windows find 292; the dense grid finds 500; the
persistence requirement removes 67 of those, leaving the 433 the paper uses.
`scripts/detector_variants.py` computes all four and refuses to write its output if the last
one disagrees with the panel's own recorded total.

## Licence and reuse

The code in this repository is released under the MIT Licence (see `LICENSE`). The released
result files are derived from public United States government data: Medicaid State Drug
Utilization Data, the FDA National Drug Code Directory, openFDA, the FDA drug shortage
database and DailyMed. Those sources carry their own terms and are not covered by this
licence.

The file most likely to be useful on its own is
`results/market_key_normalization_map.json`, which maps each raw route-aware market key to
its normalised market. Anyone measuring supplier counts or concentration from Medicaid
dispensing data can apply it directly instead of rebuilding the normalisation, and
`results/rxnorm_market_equivalence.csv` carries the group-by-group adjudications behind it.
