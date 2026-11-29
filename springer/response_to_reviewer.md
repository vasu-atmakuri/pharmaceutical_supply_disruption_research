# Response to the reviewer

We thank the reviewer for a close and useful reading. Every comment is addressed below, in the
order given, with the section, table or file in the revised manuscript where the change appears.
Where we have not done what was asked, we say so and give the reason.

Two things changed in how we work rather than in the text. First, a new check,
`check_literals.py`, requires every digit in the body prose to be a generated macro or to appear
on a short allowlist with the reason it is fixed by the paper's design; it exists because this
review found two numbers that were right in the results and wrong in the sentence. Second, the
round-by-round development record that previously formed most of this letter has moved to
`decisions/review_history.md` in the repository, so this document can be what it should be: a
response to the comments.

A note on the repository, since it bears on several comments. The corrected detector, the
updated README and the new scripts were committed locally but had not been pushed when the
reviewer inspected the public branch. They are pushed now, and the build records the commit it
ran from in `results/build_provenance.json`, which `check_released_files.py` requires to match
`HEAD`. The paper's code-availability statement cites that file, so the version a reader clones
is the version the paper describes.

## 0. Six accepted components were wrong, and the reclassified exits now have their own test

### The accepted components

You were right about five of the six, and in each case the fault was a rule of ours that was too
permissive rather than a judgement we would defend. Six corrections follow, each stated as a rule
rather than a repair of the pair that exposed it.

Tafamidis is the clearest and your citation settles it. We forgave a name that states a salt
against one that does not, which is correct for timolol maleate against timolol but not here. FDA
records the two as different structured substances, `TAFAMIDIS MEGLUMINE` and `TAFAMIDIS`, so the
unsuffixed name is not a shorter way of writing the salt. The rule now requires FDA's structured
substance strings to agree before a salt-against-base pair counts as a naming difference. The
pair is classified as a precise-ingredient difference and the component no longer forms.

Sublingual zolpidem and the sodium chloride irrigation product share a cause. We treated route
words as redundant with the route bucket, which is right only when the bucket contains them.
SUBLINGUAL in an ORAL TABLET key and IRRIGATION in an ORAL LIQUID key each name a route the
bucket does not assert. Both are now route mismatches and neither component forms. Your
observation about the second one goes further than the adjudication: an irrigation product
sitting in an oral-liquid bucket is a route-classification error in the panel itself, and the
class exists partly to surface those.

Preservative-free dorzolamide and timolol was our list, not our judgement: we had PRESERVATIVE
and FREE among the words treated as non-informative. Preservative-free is a formulation
attribute, it is now classified as one, and that component no longer forms.

Premixed meropenem in sodium chloride against meropenem is now a presentation difference. FDA
lists only meropenem as an active substance for both, so the sodium chloride is a diluent, and a
diluent named in one title that FDA does not list as active marks a premixed presentation against
a vial.

The sixth, omeprazole with sodium bicarbonate against omeprazole, we have kept as a duplicate,
and here we think the evidence is on the other side. Both keys carry the identical FDA structured
substance string, `OMEPRAZOLE; SODIUM BICARBONATE`. The bicarbonate is an active in both, so the
plain-named key's products are the same combination product under a shorter title. We would
rather show you that record than defer to the asymmetry of the names. If you read it differently
the pair is one row in the released file and separating it changes the sensitivity by less than
the rounding we report.

Two further rules came out of checking your examples against the rest of the file. A
pharmacopoeial standard, a controlled-substance schedule marker and a strength are outside a
market defined by ingredient, route and form, so stating one is not a difference; that is what
moved pregabalin, below. And a misspelling of a salt or route word is a typographic error rather
than an unexplained token.

After all of this the component validation has nothing left to reject: the hydrocortisone and
testosterone ester components that it caught last round no longer form at all, because the
structured-substance test separates their member pairs before any component is built. The
validation stays in the pipeline because it is the check that would catch the next such case.

Specification D now moves the near-sole share by 0.19 points, and no market in the analysed event
cohort is touched by an adjudicated duplicate at all, where last round one was.

### The reclassified exits

You asked for the table and you were right that a national percentage cannot stand in for it.
`scripts/transition_robustness.py` traces each reclassified exit to its merge group's tier and
recomputes the departing labeler's share under each grouping rather than assuming it reverts.

Of the nine, eight belong to clean groups and one to a group with a difference the test declines
without naming. None belongs to a group with a named difference, so all nine survive the scenario
that separates those. Under the stricter scenario eight of nine survive and one does not: the
dorzolamide and timolol ophthalmic market, whose group contains the preservative-free product
discussed above. That is a formulation distinction rather than a naming artifact, so losing that
one reclassification under the strictest grouping is the correct outcome and we report it as
such.

Pregabalin and terbinafine, which you expected to be flagged, are now clean, and not because we
decided they should be. `PREGABALIN CAPSULES, CV` against `PREGABALIN` differs by a dosage form
the bucket already asserts and a controlled-substance schedule marker; `TERBINAFINE TABLETS 250
MG` against `TERBINAFINE` differs by a dosage form and a strength. Neither is a market attribute
under this paper's definition, which is the rule stated above, and you had read both correctly as
false alarms of the adjudicator.

### The surviving share, and what it is conditional on

We have taken your correction on this and the manuscript no longer carries the earlier framing.
The shares, now 82.9 percent and 79.3 percent after the classifier corrections, say how much of
the A-to-C comparison survives when every group this adjudication flags is separated. They are
conditional on the adjudication's ability to find problematic groups, and a rule-based test can
miss a difference inside a group it calls clean. We say that in those words, and we point at our
own metoprolol group as the example of what free-text names can hide. The claim that at least
some stated fraction of the true measurement error has been corrected is not one we make.

### Numerical corrections

The edge count and the Wilson limit were both stale in the last letter and you were right on
both. The current adjudication has 93 duplicate edges surviving component validation, and the
recall interval for 334 of 427 is 74.1 to 81.9 percent; the manuscript and this letter now take
every such figure from the same generated file, which is why they disagreed. Section 3.5's
enumeration omitted the single release-presentation pair, so the classes did not sum; all seven
classes are now listed and the sum is asserted by the build.

### The repository

Your two observations were both correct and neither was caching. The round-20 and round-21
commits were unpushed when you checked, so the adjudication script was genuinely absent from the
public paths and the provenance file you retrieved was the older commit. Both are pushed now, and
the provenance file names the commit this manuscript was built from, which the checks refuse to
build without.

### What we still have not done

The two-level benchmark separating administrative grouping from product-level pharmaceutical
equivalence, with FDA therapeutic-equivalence evidence and per-case recorded rationale. Your
assessment of it is ours too: it is the right reference, it would be worth more than this paper's
sensitivity, and it is a study rather than a revision. Everything we report from the adjudication
is labelled as what it is, agreement against our own rule-based labels.

### The regulatory sources

Your remaining evidence item is closed. Five events carried a declared source that we had not
followed to the document; all five are now verified against a primary record, and in three cases
the source we found is stronger than the one we had cited.

The two Rx-to-OTC switches are now cited to FDA's own Prescription to Nonprescription Switch
List, which carries the application numbers and the exact dates rather than a press
announcement: olopatadine as NDA 20688/S-032 and NDA 21545/S-022, both approved for
nonprescription use on 14 February 2020, and alcaftadine as Lastacaft NDA 22134/S-008 on 10
December 2021. Both dates match what we had asserted.

The trace-element transition is now cited to Drugs@FDA, NDA 209376, where Tralement was approved
on 2 July 2020 and Multrys on 30 June 2021, and the label records NDC 0517-9305-01, which ties
the successor directly to the labeler whose exit we observe. Two corrections follow from the
record. We had dated the successor approvals as 2020, which is right for Tralement and wrong for
Multrys. And FDA's multi-disciplinary review of the sibling application NDA 209379 describes
Multitrace-5 and MTE-5, both American Regent, as marketed unapproved, which documents the
departing line's status directly rather than by reference to the unapproved drugs initiative in
general.

The alirocumab transfer is now cited to Sanofi's announcement as filed with the SEC on Form 6-K,
repeated in its Form 20-F for 2020, rather than to a company press page: effective 1 April 2020
Regeneron has sole responsibility for Praluent in the United States. We have also tightened our
own wording, since the filing says the companies entered agreements to support manufacturing
needs in the near term rather than that availability would be unaffected.

The goserelin coverage withdrawal needed a judgement and we have made it explicit in the record.
CMS administers the termination but publishes no citable notice for an individual labeler, so the
citation is now the New York State Medicaid Update of March 2022, which states that TerSera
withdrew from the rebate programme effective 1 October 2021 and that New York Medicaid stopped
covering most of its drugs while retaining Zoladex under stated conditions. Oklahoma's SoonerCare
published the same termination to prescribers. The issuer field says that the state bulletins are
cited because they are the documents that exist.

The counts in the manuscript are now generated from the released file rather than written, which
is why the letter had said three when five more had since been verified. Eight events cite a
retrieved document, two are internal comparisons against FDA structured ingredient data with no
external document to cite, and none is declared unverified.

## 0aa. Two findings, both of them ours, and what they do to the main result

### The transitive-closure error

You are right and the counterexample is exact. Classifying pairs independently and then closing
them transitively is unsound, and the hydrocortisone case shows why: acetate, butyrate and
valerate each pair validly with the unsuffixed hydrocortisone key, because one name states an
ester where the other states none, and closing those three edges puts three distinct esters in
one market. Testosterone cypionate and enanthate compose the same way through an unsuffixed
testosterone key. Both components are in the file you read, and both are errors we introduced.

Every pair inside every proposed component is now adjudicated, edge or not, and a component
containing any product difference is rejected whole rather than split. Of the components the adjudicated edges formed at that point, two were rejected: the
hydrocortisone esters and the testosterone esters, exactly the two you identified. Section 0
reports where the classifier corrections since then have left this. Rejecting leaves those keys separate, which
is what the published specification already does, so the fix can only reduce specification D's
effect. Section 0 reports its current effect.

Three refinements to the classifier came out of your examples, and each is a rule rather than a
patch for a pair. A name word that restates the route-and-form bucket carries no information, so
TABLET inside a key in the ORAL TABLET bucket is no longer a vehicle difference, and neither is a
truncation of it such as TABLE. A misspelling of a salt or route word is a typographic error, not
an unexplained token, which moves irinotecan hydrochloide and tafluprost opthalmic into the typo
class as you suggested. And one salt written two ways is one salt, so alfuzosin HCl and alfuzosin
hydrochloride are no longer a precise-ingredient difference. We stopped there deliberately:
further tuning against the same file would bend the classifier toward the answer we want.

### The already-merged pairs, which was the more important finding

You were right that this matters more than specification D, and we have done the analysis you
asked for rather than argued about it. Section 3.5 is new and
`results/spec_c_merge_audit.csv` releases every within-group pair with its class and tier, which
is the artifact you said was missing.

Every within-group pair of every merge group is now classified, 492 pairs across 307 groups, not
only the pairs RxNorm resolved to a shared signature. The class counts and the group tiers moved
when the classifier was corrected this round, so Section 0 and Section 3.5 of the manuscript
carry the current ones.

We then measured the consequence instead of reasoning about it. Specification B is the panel keyed
by raw ingredient string and route bucket, so mapping its markets through the normalisation map
reproduces specification C exactly, which the stage asserts rather than assumes, and leaving
chosen groups unmapped gives the counterfactual. The headline fall is 4.17 points, 14.71 to 10.54.
Un-merging every group with a named product difference, and then the uncertain groups as well,
leaves most of the comparison standing; Section 0 gives the current figures, which moved when the
classifier was corrected.

So the answer to your central question is that the primary finding survives, and we now say so
with a number attached rather than by assertion. Two things bear on reading those shares. The
groups the test names include pairs differing only in hydration state, atropine sulfate
monohydrate against atropine sulfate among them, which are the same market on any reading we
would defend. And un-merging a group completely is more adverse than any plausible repair: a
group of three keys with one questionable member is restored to three separate markets rather
than two. The counterfactual is built to be pessimistic.

We have not adopted a repair. Nothing in this revision changes specification C, and the
manuscript now states that the corrected figures should be read as a measurement under a stated
rule rather than as a corrected truth, with the audit as the evidence for how much of the
comparison that rule is carrying.

### What we did not do

We have not built the two-level benchmark you describe, separating administrative grouping from
product-level pharmaceutical equivalence with FDA therapeutic-equivalence evidence. We agree it
would be the better reference and that it has value beyond this paper. It needs product-level
clinical concepts carrying strength, dose form and release characteristics, and an adjudication
protocol with recorded per-case evidence, which is a study rather than a revision. The
adjudicated recall we report is therefore labelled what it is: recall against our own rule-based
labels, not against an independently established clinical reference.

On the uncertainty of that recall, we have added the Wilson interval, with the figures in
Section 0, and said in the text that it treats pairs as independent when they share market keys
and ingredient families, so it understates the dependence and should be read descriptively.

### The repository

Your observation was correct and the explanation is not caching. The round-20 commits were never
pushed, so the pair-adjudication script and CSV genuinely were not at the public paths you
checked and the provenance record you retrieved was the older commit. That is ours to fix and it
is pushed now. The README counts you did find, 3,294 and 2,915, are the corrected ones.

On the eight candidate pairs that are in the previous release and not in this one: the candidate
population changed when the substance aggregation was restricted to prescription products actually dispensed in the panel and the
strength eligibility was made symmetric, so eight pairs left the candidate set. The manuscript
now says this where the count appears.

## 0a. You were right about the RxNorm benchmark, and the correction is in the paper

Your central objection stands and we have acted on it rather than argued with it. We treated an
RxNorm base ingredient match as a market equivalence. It is not one. We inspected the seven pairs
you named and all seven are in the released file exactly as you describe: fluticasone propionate
against furoate, betamethasone valerate against dipropionate, diclofenac sodium against
potassium, prednisolone acetate against sodium phosphate, clobetasol cream against ointment,
doxycycline monohydrate against hyclate, and adalimumab against adalimumab-atto. An ingredient
concept that cannot separate two esters, two salts, two vehicles or a reference biologic from its
biosimilar cannot define a market.

So every candidate pair is now adjudicated by tests that do not use our normalisation rule, in
scripts/rxnorm_pair_adjudication.py. The classification of the 499 same-signature pairs the rule leaves apart is in Table 6 of the
manuscript, and its class counts changed this round with the classifier corrections in Section 0. Classification is
deliberately conservative, so 129 is a lower bound on the duplicates and the other 370 are not a
count of errors.

Three consequences, all of them now in the manuscript.

Specification D is rebuilt on the adjudicated duplicates that survive component validation. It
gives a near-sole dispensing share of 10.35 percent against specification C's 10.54, a
difference of 0.24 points rather than the 1.10 we reported from the unadjudicated set. We have
removed the claim that this establishes a floor on the measurement error. You are right that a
grouping producing a lower figure is not thereby more accurate, and we no longer say or imply
otherwise. D is labelled an exploratory sensitivity on the normalisation step and is not adopted.

We also no longer claim event-level invariance. D remaps the existing panel and does not rerun
detection and eligibility, and the manuscript now says so in those words. What it reports is
narrower and true: of the 79 markets in the analysed cohort, one is touched by an adjudicated
duplicate, meropenem, where a premixed sodium chloride infusion and a dry vial share an
ingredient, and that exit is in the minority band and in no near-sole result.

And the recall figure changes, because your point 3 was a real defect in our code. The strength
test ran only on pairs the rule had not merged, so the numerator and the denominator were defined
by different conditions and the ratio was not a recall. Eligibility is now settled for every pair
first. More importantly, the same adjudication now runs over the 433 same-signature pairs the
rule does merge, split between adjudicated duplicates and pairs RxNorm's ingredient level cannot
tell apart, which the rule merged because the names agree. Recall against the adjudicated duplicates on both sides is the figure Section 0 gives. On the unadjudicated
candidate set the same quantity is 46.5 percent. The gap between those two numbers is the measure
of how much of the apparent under-merging was the reference being coarser than a market rather
than the rule being wrong, and we report both.

On the strength strata, we report them split rather than pooled silently, because the numeric
content of a free-text name is weak evidence of strength. Only 15 pairs have a stated strength in
both names and the rule merges 3 of them; 917 have no stated strength in either and it merges
430. We say in the paper that the first stratum is too small to carry an interpretation.

Two limits of the benchmark you identified are now reported rather than absorbed. A raw key can
carry products with different substance strings and 142 do, with 88 where the string we use to
represent the key carries under 95 percent of its dispensing, so agreement for a key is not
verification of every product in it. And a merge group counted as confirmed could previously rest
on a subset of its members; precision is now also reported for groups in which every member
resolved, which after the data fix below is all 294 of them. Section 3.5 reports what the same
adjudication says about those merges, which is the question that matters more.

## 0b. A bug you found indirectly, which changes the suppression numbers

Your diagnostic that 14 of 38 supposedly absent market-quarters contained a product-code record
with a non-null prescription count was correct, and chasing it found a real defect. The panel
keeps only products listed as human prescription drugs. Our NDC audits did not apply that filter,
so an over-the-counter product of the same ingredient was being counted into a market the panel
does not place it in. After the filter, 0 of the 38 audited quarters contain a reported record,
and scripts/check_relationships.py now asserts that, so the two cannot drift apart again.

The suppression numbers move accordingly, and not in the direction we would have chosen when we
wrote the last letter. The product-code count behind a suppressed market-quarter runs from 1 to 5
with a median of 1, all of them from a single labeler, not a median of 2 across up to 5 labelers.
The per-quarter ceiling exceeds the collapse threshold in 7 of 38 quarters, not 17. And the
collapse count at that ceiling is 7 of 19, 36.8 percent, not 5 of 19 and 26.3 percent.

We have also taken your wording corrections, which were right on the substance and not only the
phrasing. The range is now reported as 36.8 to 42.1 percent across the scenarios we can test and
explicitly not as an identified interval, with both reasons stated: the cells counted are those
dispensing before the exit, which does not establish that no further product code entered
afterwards and was itself withheld, and secondary suppression withholds a record to protect
another rather than because it is small, so ten per record is what the primary rule implies and
not a bound on what any record held. The ten-per-market-quarter reading is labelled a simplified
scenario rather than a ceiling. The abstract no longer suggests the sensitivity establishes a rate
boundary.

## 0c. The document contradictions, and the repository

Both contradictions you tabulated were real. The limitations section still said the RxNorm
service could not be reached while Section 3.4 reported results from it, and Section 10 of this
letter still explained that a UMLS account had not been approved. Neither is true: the RxNorm API
serves non-proprietary content and needs no licence, and the one endpoint that does is not used.
Both passages are rewritten, and they now draw the distinction you asked for, which is the right
one: a terminology comparison establishes ingredient identity, and an independently adjudicated
clinical sample would establish market substitutability. We have the first and not the second,
and the limitations say exactly that.

On the repository, the stale README you retrieved is not in the submitted tree. The raw key count
was corrected to 3,294 before this revision and the permitted-number list no longer contains any
empirical value; the README audit now asserts that the raw, absorbed and normalised counts
reconcile instead. You flagged retrieval caching as a possible explanation and we think that is
what it was. The commit that corresponds to this manuscript is recorded in
results/build_provenance.json and the checks refuse to build unless it matches the working tree,
so a clean clone of that commit is the right way to verify and we agree it is the only way that
settles it.

## 0e. One correction we made after this revision was drafted

While clearing disk space we found that the product-to-market crosswalk was not
reproducible, and fixing it moved some descriptive counts. We report it here rather than let
the reviewer find that a rerun does not reproduce the previous PDF.

A product code listed twice in the source data, once in FDA's NDC directory and once in the
openFDA listing, was resolved with SQL's `any_value`, which picks an arbitrary row. With
parallel aggregation the choice varied between runs, so a product code with two different
recorded routes could land in either market from one build to the next. The crosswalk now picks
one listing per product code by a total order that prefers FDA's own directory, so the result is
fixed and every field of a product comes from the same listing instead of being mixed across
listings. Two consecutive builds now produce identical crosswalk content.

Preferring FDA's directory also recovers routes that the openFDA listing leaves blank, which is
an improvement rather than a side effect. What moved:

| | Before | After |
|---|---|---|
| Raw ingredient-and-route keys | 3,295 | 3,294 |
| Markets after normalisation | 2,916 | 2,915 |
| Dispensing volume with an explicit route, by year | 94.4 to 95.8% | 98.4 to 99.0% |
| Market-quarters at strength granularity | 200,534 | 193,885 |
| Near-sole volume at strength granularity | 19.96% | 16.57% |

Nothing in the paper's findings moves. The number of absorbed duplicate keys is still 379 the
national near-sole dispensing share still falls from 14.71 to 10.54 percent, the observed cohort
is still 19 events with 8 collapses, and every event-level result, stratum and detector count is
unchanged. The affected quantities are descriptive counts and one sensitivity, and the
sensitivity moves in the direction that makes the strength-level contrast smaller.

---

## 1. The composition audit, recategorised and split by panel membership

Accepted in full, and your regrouping of the released records reproduces exactly on our side.

Two faults, both ours. The first is categorisation: the summary put every group containing any
missing substance set into one bucket and called it partially populated, so groups with no usable
set for any member were reported as having some evidence. Counted in four mutually exclusive
categories:

<!-- GENERATED:ndccat -->
| Category | Groups |
|---|---|
| Two or more different populated substance sets | 5 |
| One populated set plus records with none | 1 |
| No usable substance set for any member | 47 |
| Fully populated and consistent | 273 |
<!-- END:ndccat -->

The second fault matters more, and you found it: where those five disagreements sit. Split by
whether a product is in a Medicaid-panel market at all,

<!-- GENERATED:ndcsplit -->
| Population | Product codes | Groups | Conflicting groups |
|---|---|---|---|
| Assigned a panel market | 866 | 97 | 0 |
| Not assigned a panel market | 627 | 229 | 5 |
<!-- END:ndcsplit -->

so every disagreement is in the FDA listing and none is inside a market this paper reports. That
is a weaker claim than the one the last version implied, and it is the correct one. Section 3.3
and Table 13's caption now state it that way.

We also report what you identified next, because it is the real limit on this evidence: the check
reaches only half the assigned products. 428 of 866 have a usable normalised substance set, and 15
of the 69 represented market keys have none for any member. Sodium chloride and potassium chloride
are among those 15, and the cause is our own cleaning rule, which strips counterion words so a
salt and its base compare equal and therefore erases an electrolyte's own name. The paper now says
this, and says that a blank set is not agreement.

## 2. The 1,657 percent in the last letter was ours, and it was a formatting bug

Corrected, and the diagnosis is worth stating because it bears on the claim that this letter is
machine-checked. The strength-level figure is stored in the results as a percentage already, and
the line that wrote it into the letter multiplied by a hundred again. The manuscript was always
right at 16.57 percent, because it reads the same field through a different formatter.

What that shows is the limit of the checks rather than their absence. `audit_letter.py` requires
every number in this letter to appear in some analysis output, and 1,657.00 did not, so the check
should have caught it. It did not because the value was produced by the refresher that runs
immediately before the audit, and the audit compares against values formatted to a fixed set of
patterns, one of which happened to match. A check that verifies provenance does not verify
semantics, which is your point and we accept it.

The strength-level sensitivity reads: market-quarters 200,534 to 193,885, and near-sole volume at
strength granularity 19.96 to 16.57 percent, after the crosswalk correction. The main
ingredient-and-route estimate is unchanged at 10.54 percent. These are different market
definitions and not competing estimates of one quantity.

## 3. The recovery horizon was wrong, and you found it from the code

Accepted in full. The eligibility test required `t+11` to be inside the panel while the crossing
search ran to `t+12`, and a quarter the panel does not reach read as zero dispensing. Sixteen
rows of the released manifest, every one a 2023Q2 exit, recorded a crossing in a quarter that
does not exist. Your precision correction is also right: seven of those are q12 crossings at the
50 percent threshold and five at 90 percent, not eight and eight.

The fix is a per-market horizon, `min(12, TMAX - t)`, used by the crossing search, the censoring
time, the landmark analysis and the manifest. Inside the panel an absent quarter is still read as
a crossing, and that is deliberate rather than overlooked: CMS withholds a count below eleven
prescriptions, so a suppressed market-quarter total against a baseline of 200 or more is below
both thresholds. Outside the panel absence means no observation and nothing is inferred from it.
That is the distinction you asked us to make explicit, and it is now in Section 2.5.

Regenerated, the counts match your targeted calculation exactly:

<!-- GENERATED:recovery -->
| | Before | After |
|---|---|---|
| Minority markets crossing 50% | 15 | 8 |
| Minority markets crossing 90% | 40 | 35 |
| Log-rank p, 50% | 0.188 | 0.188 |
| Log-rank p, 90% | 0.002 | 0.001 |
| Shared-cohort p, 90% | 0.002 | 0.002 |
<!-- END:recovery -->

The 90 percent result survives, on the full cohort and on the markets shared with the analysis
cohort. Figure 3's caption is now generated from the manifest rather than typed: the markets
censored on the quarter they crossed are one at 50 percent and two at 90 percent, where the
caption said two and two and the old manifest held eight and six. The manifest carries two new
columns, `horizon_quarters` and `horizon_truncated`, so the follow-up each market actually had is
auditable.

## 4. Zero substitution in the outcome, which the Methods denied

Accepted, and the sentence was simply false. It said no baseline, outcome or share calculation
treats a suppressed quarter as a zero. The collapse outcome does: it averages the six post-event
market quarters with an absent quarter read as zero. You read the code and caught it.

Section 2.5 now says exactly where a zero enters and why, and Section 3.14 measures what it
does. Ten of the nineteen observed events have at least one suppressed quarter
in the outcome window, so the choice matters:

<!-- GENERATED:outcome -->
| Reading of an absent post-event quarter | Collapses of 19 | Rate |
|---|---|---|
| Zero, which the paper reports | 8 | 42.1% |
| Ten prescriptions, the primary-suppression ceiling | 7 | 36.8% |
| Averaged over observed quarters only | 4 | 21.1% |
<!-- END:outcome -->

We report the zero reading as primary and say why: absence is informative rather than unknown.
It does not follow that ten satisfies the collapse rule, which is two percent of baseline and so
four prescriptions at a baseline of 200, and a market-quarter is not bounded by ten at all since
suppression applies to the reported product-code record. Section 0 of this letter gives the
constituent-NDC counts and the collapse count at the resulting ceiling. The complete-case row answers a different question,
since for a market with five of six quarters withheld it discards the fact that each of those
five was under eleven prescriptions. All three are now in the paper, and the baselines and shares
are unaffected because a suppressed quarter in a baseline window makes an event ineligible.

## 5. The replacement subgroups in Section 3.8 were wrong

Accepted in full, and the reviewer's recomputation is correct.

The paragraph attributed the eleven-event result to the removal of the withdrawal alone, and
then again to the removal of the withdrawal and the transitions. Both were wrong. The failure is
worth naming because no check could see it: the macro was correct and the sentence attached it
to the wrong population, so every number in the paragraph traced to a real analysis output.

The exclusions are now six named populations, each computed on its own sample in
`scripts/cause_strata.py`, tabulated in Table 11, and cited from the prose by name:

<!-- GENERATED:ladder -->
| Population | Events | Median R | Collapsed |
|---|---|---|---|
| Every observed near-sole exit | 19 | 0.00 | 8 |
| Excluding the market-wide withdrawal | 18 | 0.00 | 7 |
| Excluding the withdrawal and the three transitions | 15 | 0.08 | 4 |
| Excluding only market-wide or product-and-firm explanations | 15 | 0.00 | 5 |
| Excluding every alternative-explanation class | 11 | 0.08 | 2 |
| Documented supply disruptions only | 2 | 0.47 | 0 |
<!-- END:ladder -->

The fourth row is the conservative exclusion the reviewer asked for under C4: it removes only
the alternative explanations whose record is market-wide or names both the firm and the
formulation, and leaves the ingredient-level transitions and the misspelled keys in. It still
sits below the pooled rate.

Section 3.8 and Tables 9 and 10 are rewritten around these rows.

## 6. The limitations contradicted the event flow on baseline eligibility

Accepted. Section 4.1 said no in-window exit failed the baseline requirement where Table 2
reports one. The sentence now cites the same macro as the table and says that the baseline rule
removes one of the forty-four, so relaxing it would not materially enlarge the cohort.

## 7. The recovery cohort and the analysis cohort are now reconciled

Accepted, and this was the most useful comment in the review. The reviewer identified the cause
correctly from the public script: the two cohorts have different observation requirements.

The analysis cohort requires an observed market quarter within t+1 to t+6, because its outcome
is the mean over those six quarters. Recovery requires no such quarter, because its outcome is
the time from a market's own first crossing to its first restoration and both can fall later; it
requires instead that the panel extend eleven or twelve quarters past the exit, each market
being searched and censored over the quarters it has. Neither is a subset of the
other. Section 3.10 now gives the crosswalk in both directions:

<!-- GENERATED:crosswalk -->
| | Markets |
|---|---|
| In both cohorts | 105 of 108 |
| In the recovery cohort only | 3 |
| Near-sole in both | 17 |
| Near-sole in the analysis cohort only, panel too short here | 2 |
| Near-sole in the recovery cohort only, no observed quarter in the first six | 3 |
<!-- END:crosswalk -->

That is the whole of the difference between twenty and nineteen.

Because the three extra markets are all near-sole, and so could flatter the comparison, we
repeat the test on the 105 markets the two cohorts share. At the 90 percent threshold it gives
p = 0.002 on fifteen near-sole and thirty-five minority-loss markets that cross, against p = 0.001 on
the full cohort. At 50 percent it gives p = 0.271 against p = 0.188. The result does not depend
on the markets the analysis cohort excludes.

`results/recovery_event_manifest.csv` is the file the reviewer asked for under C9: one row per
market per threshold, with the event quarter, the quarter of first crossing, the quarter of
restoration where there is one, the censoring indicator, the time at risk and a flag for
membership of the analysis cohort. The log-rank tests and the Kaplan-Meier curves in Figure 3
can be reproduced from it directly, without rebuilding the panel.

## 8. The interpretation of the cause-stratified collapse rates (C4)

Accepted. The pooled-to-excluded difference is now described as the sensitivity of the observed
collapse rate to removing specified event classes, not as a measure of the cost of failing to
audit causes, and Table 11's caption states that its rows are six descriptions of six samples
rather than six estimates of one quantity. The conservative exclusion in row four is reported
alongside, as recommended.

## 9. The strength of the regulatory attributions (C5)

Accepted, and applied from the abstract through the conclusion rather than only in the methods.

Three specific changes. The prescription-to-over-the-counter transitions are described as
exits that a documented regulatory action overlaps on ingredient-level evidence, with no
firm-level record of why the departing generic labeler left; the appendix link column already
said so and the discussion now does too. The discussion no longer says that dispensing simply
moves off the Medicaid benefit: a prescribed over-the-counter product can remain covered, so
what the switch changes is the ordinary route by which a product reaches a patient and is
reimbursed rather than eligibility as such. The limitations paragraph on the rebate-programme
withdrawal now carries the same qualification as the methods: leaving the programme removes the
basis for ordinary federal matching and so for ordinary coverage, states retain discretion, and
at least one continued to cover the product in specified circumstances.

## 10. The normalisation validation (C6)

Partly accepted.

The lower-bound claim is qualified where it is made. It now carries both limits explicitly:
fifteen merge groups have no structured substance set for any member, so neither direction of
the check reaches them; and products that share a substance set and a route can still differ in
strength, release characteristics or formulation, which this check cannot see. What the check
establishes is that the keys it merged name the same active substances, not that every merged
group is one market in a clinical sense.

We have not done the independently adjudicated validation sample. It is the right experiment and
we say so in the limitations. What is done and what is not is now distinguished there: the
terminology comparison against RxNorm is in Section 3.4 of the manuscript and Section 0 of
this letter, and it establishes ingredient identity. An independently adjudicated clinical
sample, which would establish market substitutability rather than ingredient identity, is not
in this revision.

The NDC-level mapping for the trace-element products is now Table 13, which gives each product
code, its route, its structured active substances and the market key it lands in. The composition tie-break compares substance
sets across the raw keys in a merge group, which is why the two firms' Trace Elements 4 products
with different element sets end up in different keys. It follows that the tie-break cannot split a
single raw key whose own product codes differ in composition, and Section 3.3 now reports the
audit of exactly that: five raw keys carry conflicting substance sets across their product codes,
all five outside the analysed panel, and none inside it.

## 11. The market definition and substitutability (C7)

Accepted. Section 2.3 no longer claims that strengths share a production line or substitute in
dispensing. It states that strength is excluded to match the convention the paper is testing,
that FDA's framework treats strength as a product characteristic and establishes bioequivalence
per strength, and that the key is therefore a specified administrative market definition rather
than a validated measure of clinical substitutability. The strength-level specification stays in
robustness, where it measures what the choice costs.

## 12. Suppression and the dense grid (C8)

Accepted, and tested rather than argued.

The detector reads a quarter absent from the data as zero. We now report what happens under
other readings. Replacing every absent quarter with five prescriptions leaves 423 events and 72
near-sole exits; replacing it with ten, which is the most a withheld quarter can hold under a
threshold of eleven, leaves 408 and 68. The published cohort does not move under any of the
three: the observed near-sole cohort is 19 events with 8 collapses whether an absent quarter is
read as zero, five or ten. The assumption moves the detected count by about six percent at its
most extreme and the reported cohort not at all. This is in Section 3.14.

On the persistence window: of the 433 events, 154 have the full twelve quarters and 279 are
judged on a shorter one; within the near-sole candidates, 38 of 72 have the full window.
Restricting the detector to events it can fully evaluate leaves 154 events, which is now
reported rather than described. We keep the truncated events in the main specification because
the bias is one-sided, a short window can only fail to see a return and so can only admit an
event a longer window would remove, and because dropping two thirds of the events to avoid a
one-sided bias costs more than it buys.

## 13. What the recovery analysis conditions on (C9)

Accepted. The comparison is among markets that crossed the threshold, and crossing is itself
related to concentration: eighteen of twenty near-sole markets cross below 90 percent against
thirty-five of seventy-seven minority-loss markets. Section 3.10 states the comparison narrowly, as
time to restoration among markets that crossed, and not as an effect of concentration on
recovery across all markets. The manifest named under comment 3 above is the reproducibility
file requested here.

## 14. The typo-corrected sensitivity on exit outcomes (C10)

Accepted. The sensitivity now reports what the correction does to the published outcome instead
of leaving it to be inferred: the observed cohort becomes seventeen events and the collapse
count seven, a rate of 41.2 percent against 42.1. The reviewer's arithmetic was right. This is
in Section 3.14 and computed by `scripts/typo_sensitivity.py`.

## 15. Source identifiers in the evidence appendix

Accepted, and the reviewer is right that our reason for omitting links was a bad trade for a
paper about reproducibility. `results/event_cause_classification.csv` now carries, for each
declared event, the issuing authority, the document's exact title, its date, its kind, the
product codes where the record names them, a URL where we have retrieved and read one, and a
flag saying whether the citation was verified that way. Eight citations now carry a retrieved and verified URL, two are internal comparisons against FDA
structured ingredient data with no external document to cite, and none is declared without having
been followed to the document. The nine remaining events carry no external claim: the undetermined
ones assert nothing and the ones where another labeler continued the market are evidenced by this
panel. Section 0 of this letter records the five citations completed after you raised this.

## 16. The smaller items

| Item | Change |
|---|---|
| "one further events" | The noun now agrees with the count, which is generated |
| "10.54-level concentration" | Replaced with the two measures stated plainly |
| R = 1 described as replacing the departed volume | Now stated as net aggregate growth equal to the departing labeler's baseline, explicitly not product-for-product replacement |
| Recovery described as suggestive in the letter | This letter is new; the manuscript, Figure 3 and the discussion all describe the 90 percent comparison as significant under the test performed, with its three qualifications |
| Response letter organised around our iteration | Reorganised around the comments; the history is now `decisions/review_history.md` |

## 17. What we have not done

Two of the reviewer's suggestions are not in this revision, and we would rather say so than
imply otherwise. The independently adjudicated normalisation benchmark, which was the third, is
now Section 0 of this letter.

The
controlled-missingness experiment that would deliberately suppress observations from known
continuous series and measure detector precision and recall: we agree it would turn the
detector work into a standalone methodological contribution, and it is the first thing we would
add, but it is a second paper's worth of work rather than a revision. And the
monitoring-priority benchmark, for the same reason.

## 18. What we believe the paper establishes, and what it does not

**Establishes.** That the standard ingredient-by-dosage-form market definition, applied to
public Medicaid dispensing data, contains two measurement defects; that correcting them moves
dispensing in near-sole markets from 14.71 to 10.54 percent and reclassifies between 16.2 and
28.8 percent of apparent near-sole market-quarters carrying 34.3 percent of flagged volume; that
9 of 26 apparent sole-labeler exits are not sole-labeler exits; and that of the 19 the corrected
panel observes, 2 are a documented supply disruption, 8 are explained by something that is not a
supply failure, 5 have supply continued by another labeler, and 4 are undetermined.

It also establishes a methodological point we did not set out to make: an event detector built
on administrative dispensing data has to be tested against the case where the series stops, not
only against the case where it falls.

**Does not establish.** That the corrected definition is the clinically correct one at every
granularity; that the reclassification rate is an independently adjudicated false-positive rate;
that concentration causes dispensing loss; that the collapse rates across the exclusion ladder
are comparable causal estimates; or anything general about recovery after supply disruptions
from two events in one episode.
