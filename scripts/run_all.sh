#!/bin/bash
# One pipeline, in dependency order. Three ordering rules are enforced here rather
# than remembered:
#   1. figures are built AFTER every panel rebuild, which is what let Figure 1(b)
#      and Figure 2(b) lag the market panel;
#   2. the LaTeX macros and tables are emitted after every results file is written,
#      so no reported number is ever typed by hand;
#   3. the manuscript is compiled before the checks, and the checks run last.
set -e
cd "$(dirname "$0")"
# Every stage lives in this folder. Set PSDR_ROOT and RESEARCH_ROOT to run outside
# the analysis VM; they default to the VM's mount points.
W="$(pwd)"
# Interpreter. A repo-local .venv wins if present, because Homebrew python3 refuses
# pip installs under PEP 668 and may be missing packages the pipeline needs. Override
# with PY=/path/to/python.
if [ -z "$PY" ]; then
  if   [ -x "$(cd .. && pwd)/.venv/bin/python" ]; then PY="$(cd .. && pwd)/.venv/bin/python"
  else PY="python3"; fi
fi
export PY
echo "python: $PY"
export PSDR_ROOT="${PSDR_ROOT:-$(cd .. && pwd)}"
export RESEARCH_ROOT="${RESEARCH_ROOT:-$(cd ../.. && pwd)}"
# Where the per-year SDUD parquet parts live. Stage 0 builds them if absent.
# The panel parts: a fresh build in RESEARCH_ROOT if there is one, otherwise the parts
# committed under data/sdud_parts, which is what a clone has and what the published
# numbers were computed from.
if [ -z "$SDUD_PARTS" ]; then
  if ls "$RESEARCH_ROOT"/sdud_parts/*.parquet >/dev/null 2>&1; then
    SDUD_PARTS="$RESEARCH_ROOT/sdud_parts/*.parquet"
  else
    SDUD_PARTS="$PSDR_ROOT/data/sdud_parts/*.parquet"
  fi
fi
export SDUD_PARTS
echo "repo:  $PSDR_ROOT"
echo "data:  $RESEARCH_ROOT"
echo "parts: $SDUD_PARTS"
for f in build_sdud_parts rebuild_xw_route xwalk natpanel natpanel_route build_v2 validate_normalization national_impact \
         concentration_abc reclass_multi inference cause_strata recovery_censored deficit_entry \
         threespec transition sole_flow_manifest recall_matchlevel sensitivities \
         route_unknown_sensitivity exit_evidence_audit detector_variants typo_sensitivity release_split collect_numbers \
         build_figures emit_tex emit_appendix_tables emit_letter_numbers \
         build_provenance ensure_inputs data_inventory free_space \
         outcome_missing_sensitivity ndc_composition_audit ndc_suppression_audit \
         rxnorm_market_equivalence rxnorm_pair_adjudication rxnorm_closure_sensitivity \
         spec_c_merge_audit transition_robustness clinical_adjudication_results \
         transition_reconciliation combined_conservative_sensitivity \
         ndc_link_coverage coverage_window_sensitivity build_supplement build_final_paper emit_cover_letter; do
  [ -f "$W/$f.py" ] || { echo "missing stage: $W/$f.py"; exit 1; }
done
S="$PSDR_ROOT/springer"

echo "== inputs: extract from the kept archives if needed =="
"$PY" "$W/ensure_inputs.py" || exit 1
echo "== preflight: interpreter, packages, TeX =="
"$PY" "$W/check_environment.py" || exit 1

echo "== 0. SDUD year parts (skips what exists) ==" ; "$PY" $W/build_sdud_parts.py | tail -3
echo "== 1a. crosswalk with route =="      ; "$PY" $W/rebuild_xw_route.py    >/dev/null
echo "== 1b. form-only crosswalk =="       ; "$PY" $W/xwalk.py               | tail -1
echo "== 2a. form-based panel (spec A) ==" ; "$PY" $W/natpanel.py             >/dev/null
echo "== 2b. route-aware panel (spec B) ==" ; "$PY" $W/natpanel_route.py       >/dev/null
echo "== 3. normalised panel + events =="   ; "$PY" $W/build_v2.py               | head -3
echo "== 4. normalisation validation =="    ; "$PY" $W/validate_normalization.py | head -6
echo "== 5. national concentration =="      ; "$PY" $W/national_impact.py        >/dev/null
echo "== 6. A/B/C decomposition =="         ; "$PY" $W/concentration_abc.py      >/dev/null
echo "== 7. mapping rules =="               ; "$PY" $W/reclass_multi.py          | tail -5
echo "== 8. inference =="                   ; "$PY" $W/inference.py              | tail -4
echo "== 9. cause strata =="                ; "$PY" $W/cause_strata.py           >/dev/null
echo "==10. recovery =="                    ; "$PY" $W/recovery_censored.py      >/dev/null
echo "==11. deficits and entry =="          ; "$PY" $W/deficit_entry.py          >/dev/null
echo "==12. three specifications =="        ; "$PY" $W/threespec.py              >/dev/null
echo "==13. event transition =="            ; "$PY" $W/transition.py             | tail -3
echo "==13b. near-sole flow manifest ==" ; "$PY" $W/sole_flow_manifest.py | tail -6
echo "==13d. exit evidence audit ==" ; "$PY" $W/exit_evidence_audit.py | head -4
echo "==13c. unknown-route sensitivity ==" ; "$PY" $W/route_unknown_sensitivity.py | tail -4
echo "==13e. detector window variants ==" ; "$PY" $W/detector_variants.py | tail -5
echo "==13j. NDC-level suppression audit ==" ; "$PY" $W/ndc_suppression_audit.py | tail -4
# The external benchmark needs rxnav.nlm.nih.gov on its first run and nothing after it:
# results/rxnorm_cache.json is committed, so this reruns offline and reproduces exactly.
# Without the cache and without network it is skipped, and the manuscript builds without
# the macros it feeds, so a clone is never blocked on a third-party service.
echo "==13k. RxNorm market-equivalence benchmark =="
if "$PY" $W/rxnorm_market_equivalence.py | tail -6; then
  echo "==13l. RxNorm pair adjudication ==" ; "$PY" $W/rxnorm_pair_adjudication.py | tail -11
  echo "==13m. RxNorm closure sensitivity ==" ; "$PY" $W/rxnorm_closure_sensitivity.py | tail -5
  echo "==13n. specification C merge audit ==" ; "$PY" $W/spec_c_merge_audit.py | tail -8
  echo "==13o. reclassification robustness ==" ; "$PY" $W/transition_robustness.py | tail -7
  echo "==13q. event-level cohort reconciliation ==" ; "$PY" $W/transition_reconciliation.py | tail -8
  echo "==13r. combined conservative sensitivity ==" ; "$PY" $W/combined_conservative_sensitivity.py | tail -7
echo "==13s. NDC link coverage by year ==" ; "$PY" $W/ndc_link_coverage.py | tail -4
echo "==13t. coverage-window sensitivity ==" ; "$PY" $W/coverage_window_sensitivity.py | tail -9
fi
if [ -f "$PSDR_ROOT/results/clinical_adjudication_completed.csv" ]; then
  echo "==13p. clinical adjudication ==" ; "$PY" $W/clinical_adjudication_results.py | tail -12
else
  echo "   skipped: rxnav.nlm.nih.gov unreachable and no cached responses present"
fi
echo "==13i. NDC-level composition audit ==" ; "$PY" $W/ndc_composition_audit.py | tail -4
echo "==13h. outcome missing-data sensitivity ==" ; "$PY" $W/outcome_missing_sensitivity.py | tail -5
echo "==13f. typo-corrected sensitivity ==" ; "$PY" $W/typo_sensitivity.py | tail -2
echo "==13g. modified-release split ==" ; "$PY" $W/release_split.py | tail -4
echo "==14. recall match level =="          ; "$PY" $W/recall_matchlevel.py      | tail -4
echo "==15. sensitivities =="               ; "$PY" $W/sensitivities.py          >/dev/null
echo "==16. collected numbers =="           ; "$PY" $W/collect_numbers.py        >/dev/null
echo "==17. FIGURES (after the panel) =="   ; "$PY" $W/build_figures.py          | tail -4
echo "==18. LaTeX macros and tables =="     ; "$PY" $W/emit_tex.py               | head -1
echo "==18a. appendix tables ==" ; "$PY" $W/emit_appendix_tables.py | tail -1
echo "==18b. response-letter numbers =="     ; "$PY" $W/emit_letter_numbers.py   | tail -1
echo "==18c. supplement parts ==" ; "$PY" $W/build_supplement.py | tail -1
echo "==18d. the one paper with everything in it ==" ; "$PY" $W/build_final_paper.py | tail -1
echo "==18e. cover letter numbers ==" ; "$PY" $W/emit_cover_letter.py | tail -1

# The document build needs a TeX distribution and poppler. Both are large and the
# analysis needs neither, so their absence skips the compile and the two checks that
# read a PDF rather than failing the run. SKIP_DOC_BUILD=1 forces that path.
HAVE_TEX=0; HAVE_POPPLER=0
command -v pdflatex >/dev/null 2>&1 && command -v bibtex >/dev/null 2>&1 && HAVE_TEX=1
command -v pdftotext >/dev/null 2>&1 && command -v pdfinfo >/dev/null 2>&1 && HAVE_POPPLER=1
if [ -n "$SKIP_DOC_BUILD" ]; then HAVE_TEX=0; HAVE_POPPLER=0; fi

if [ "$HAVE_TEX" = 1 ] && [ "$HAVE_POPPLER" = 1 ]; then
echo "==19. compile the documents =="
cd "$S"
# Pin the date pdfTeX stamps into /CreationDate, /ModDate and the file /ID, so that
# rebuilding these sources reproduces the released PDFs byte for byte. springer/.latexmkrc
# sets the same value for latexmk builds; the two must agree, and
# check_document_reproducibility.py fails if they drift apart or if a PDF was built
# without the pin. See springer/.latexmkrc for why this matters.
export SOURCE_DATE_EPOCH=1735689600   # 2025-01-01T00:00:00Z
export FORCE_SOURCE_DATE=1
# manuscript_final is the paper, manuscript_A an alternative structure,
# manuscript the full-length version the long-form sections are drawn from, and the
# supplement reads manuscript_final.aux for its cross-references, so it is compiled last.
for DOC in manuscript manuscript_A manuscript_final \
           manuscript_with_supporting_analyses supplement; do
  rm -f $DOC.aux $DOC.bbl $DOC.blg
  pdflatex -interaction=nonstopmode $DOC.tex >/tmp/tex_$DOC.1.log 2>&1
  bibtex $DOC >/tmp/bib_$DOC.log 2>&1
  pdflatex -interaction=nonstopmode $DOC.tex >/tmp/tex_$DOC.2.log 2>&1
  pdflatex -interaction=nonstopmode $DOC.tex >/tmp/tex_$DOC.3.log 2>&1
  E=$(grep -c '^!' /tmp/tex_$DOC.3.log || true)
  U=$(grep -c 'undefined' /tmp/tex_$DOC.3.log || true)
  echo "   $DOC: LaTeX errors: $E, undefined references: $U, pages: $(pdfinfo $DOC.pdf | awk '/Pages/{print $2}')"
  if [ "$E" != "0" ]; then grep -A3 '^!' /tmp/tex_$DOC.3.log | head -20; exit 1; fi
  if [ "$U" != "0" ]; then grep "Reference \`" /tmp/tex_$DOC.3.log | head -10; exit 1; fi
done
cp /tmp/tex_manuscript.3.log /tmp/tex3.log
cd - >/dev/null
else
echo "==19. compile the documents == SKIPPED"
echo "   pdflatex or poppler is not on PATH, so the PDF is not rebuilt here. Every"
echo "   analysis result and every generated number above is still current; only the"
echo "   compiled document is stale. See SETUP.md."
fi

"$PY" $W/build_icim_paper.py | tail -1
echo "==19b. build provenance ==" ; "$PY" $W/build_provenance.py | tail -2
echo "==20. CHECKS (last, always) =="
"$PY" audit_numbers.py
if [ "$HAVE_TEX" = 1 ] && [ "$HAVE_POPPLER" = 1 ]; then "$PY" verify_manuscript.py
else echo "verify_manuscript.py SKIPPED (needs pdflatex and poppler: it inspects the rendered PDF)"; fi
if [ "$HAVE_POPPLER" = 1 ]; then "$PY" check_relationships.py
else echo "check_relationships.py SKIPPED (needs poppler: it reads the figure PDFs)"; fi
"$PY" audit_letter.py
"$PY" check_pipeline_closure.py
"$PY" check_stage_portability.py
"$PY" check_released_files.py
"$PY" check_literals.py
"$PY" check_readme.py
if [ "$HAVE_TEX" = 1 ]; then "$PY" check_icim_format.py
else echo "check_icim_format.py SKIPPED (no TeX here, so the submission PDF was not rebuilt by this run)"; fi
if [ "$HAVE_TEX" = 1 ]; then "$PY" check_document_reproducibility.py
else echo "check_document_reproducibility.py SKIPPED (no TeX here, so the documents in the tree were not rebuilt by this run)"; fi
"$PY" check_determinism.py

echo
if [ "$HAVE_TEX" = 1 ] && [ "$HAVE_POPPLER" = 1 ]; then
  echo "ALL STAGES AND CHECKS COMPLETE"
else
  echo "ANALYSIS COMPLETE; THE DOCUMENT BUILD WAS SKIPPED"
  echo "  Install poppler (brew install poppler) to enable check_relationships.py,"
  echo "  and a TeX distribution to compile the manuscript and run verify_manuscript.py."
fi

# Note: stages 1 to 6 rebuild the panels from the raw SDUD and FDA listings and take
# the bulk of the runtime. Running the whole file takes roughly 6 to 8 minutes on a
# warm machine; it must be run in a session that stays alive for its duration.
