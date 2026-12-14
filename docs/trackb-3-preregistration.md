# Track B Pre-Registration (trackb-3): does the agent beat an unaided answer once the halo is removed?

**Id:** `trackb-3` · **Status:** registered 2026-12-14, before any measurement under this id.
Executable form: `scripts/check-trackb-comparative.py --protocol trackb-3`. Offline controls
C28-C36 of that script (gate TRACKB-01) hold the code to this text.

**Supersedes** [`docs/trackb-2-preregistration.md`](trackb-2-preregistration.md) as the
protocol for any future comparative claim. It does **not** amend, re-read or re-score the
trackb-2 run: `tests/trackb-run-v9.15/`, `docs/trackb-2-reading.md` and
`docs/data/trackb-result.json` stand exactly as recorded, with their own caveat.

**Binding:** this document fixes the hypothesis, the arms, the instrument, the analysis plan and
the decision threshold before any data exists under this id. Nothing below may change after the
first registered cell runs, except a dated pre-run amendment recorded under §Pre-run amendments
before that cell. A later change needs a new pre-registration id.

---

## 0. Why trackb-2's `cleared` does not answer the question

trackb-2 cleared at +3.40 points on the 15-point rubric (*p* = 0.002). Its own record says the
result cannot separate reasoning from a format or halo effect. Four measured weaknesses sit under
that caveat, and this protocol answers each one in the instrument rather than in a disclosure:

| Weakness in trackb-2 | Measured as | trackb-3's answer |
|---|---|---|
| Judges used the generator's own model | every judge and generator call ran `claude-sonnet-5` | The judge must be a different pinned model. The code refuses a judge argv equal to the generator, including dated, `[1m]` and alias spellings of it (C28) |
| Arm T was recognisable by its format | the scored file carried the agent's headings, tables and `GT-` ids; the record's own caveat says it was "identifiable by its format with near certainty" | Both arms are rewritten into one common neutral prose form before any judge reads them (§2) |
| Arm T was ~13x longer | mean 8,785.6 vs 656.5 words (`docs/trackb-2-reading.md` §3) | The neutral form sits in a fixed word band, and length is tested as a tell (§3) |
| In-session drift understated noise | 0.35 in-session, against v9.13's 0.90 on the same rubric and the +7/108 drift on byte-identical documents re-scored a day apart (`docs/v8.7-quality-baseline-freeze.md`) | The comparator is cross-day drift, floored (§4) |

Blinding was also asserted but never measured: nobody checked whether a judge could tell the
arms apart. trackb-3 measures it, and a run where the arms can be told apart is void (§3).

## 1. Hypothesis

**H1.** For the same problem and the same generating model, the agent's delivered analysis,
reduced to the common neutral form, scores higher on the Track B Neutral Rubric
(`docs/trackb-neutral-rubric.md`, unchanged) than an unaided answer reduced to the same form.

**H0.** There is no detectable difference once the format and length are removed.

**What H1 now isolates.** The neutral form keeps claims, figures, assumptions, uncertainty,
the conditions that would change the position, and the recommended action. It drops headings,
tables, labels, identifiers, method names and length. A trackb-3 effect is therefore an effect
of *what the document says* inside an equal word budget, not of how it looks or how long it is.
That is narrower than "the product is better": the product's real output is the formatted file.
It is the claim trackb-2's caveat says it could not make.

## 2. Arms, models and the neutral form

- **Arms.** T = the agent's delivered `.first-principles/analysis-*.md`, generated through the
  launcher slash form under `--plugin-dir`. C = the unaided answer to the byte-identical prompt.
  Generation mechanics, isolation, dispatch checks and extraction checks are trackb-2's,
  unchanged. The code reuses trackb-2's generation function (`_generate_cell`) rather than a
  copy of it.
- **Generator model:** `claude-sonnet-5-5`, both arms. This is the model the project's live
  correctness benchmark uses.
- **Neutraliser model:** `claude-opus-5-5`. One neutraliser rewrites **both** arms with one
  fixed prompt (`NEUTRALISE_PROMPT`), so any stylistic imprint it leaves falls on both arms
  alike.
- **Judge model:** `claude-opus-5-5`, 2 judgings per document. It differs from the generator.
  It is the same model as the neutraliser. That is deliberate: if a judge prefers prose in its
  own style, both arms are in that style, so the preference cannot favour either arm.
- **The neutral form.** Plain paragraphs of 300 to 500 words (target 450). The form carries no
  headings, lists, tables, bold or italic text, code, block quotes, rules, identifier codes,
  capitalised confidence labels, or method vocabulary. `neutral_form_problems()` checks every
  rewrite mechanically before any judge sees it. A rewrite that keeps a tell, or falls outside
  the band, is retried, up to 3 attempts; after that the cell is void. Voided cells drop their
  prompt from the paired analysis, and above 10% of the 20 cells the run is `inconclusive`.
- **Why the agent's format is not changed instead.** Neutralisation removes the format for
  judging only, so the product the user receives stays the object under test. Stripping the
  agent's own format would change the product to suit the instrument. The neutral form is also
  needed for arm C, whose unaided answers carry their own markdown tells (headings, tables, bold)
  in the frozen trackb-2 captures.

## 3. Blinding test, measured rather than assumed

Each neutral document receives 2 origin guesses from the judge model, 40 origin guesses in all.
Each guess runs in a separate session from the scoring, so asking about origin cannot contaminate
a score. The guess prompt (`GUESS_PROMPT`) says only that the original came either from "a fixed,
multi-step written analysis procedure" or as "a direct answer". It never names the product.

Three guessers must each stay at or below **60% balanced discrimination**. Balanced
discrimination is balanced accuracy folded around 50%, so a guesser that is reliably *wrong*
counts as discriminating too:

1. **Format guesser (mechanical).** Guesses T if any format tell survives.
2. **Length guesser (mechanical).** Guesses T if the document is longer than the median.
3. **The judges' own guesses.** All 40 must parse. With fewer, blinding counts as unmeasured.

The two mechanical guessers run before any judge is paid for. If either fails, the run records
`inconclusive` without spending a judgment. If any of the three fails, the status is
`inconclusive`, never `null` and never `cleared`.

**Disclosed false-alarm rate.** A perfectly blind judge, guessing at chance over 40 origin
guesses, exceeds 60% balanced discrimination with probability 15.4% (exact binomial, *p* = 0.5;
`blinding_false_alarm_rate(40)`). Roughly one honest run in seven will therefore be voided by
this test. That is the price of a 60% cap at this sample size, and it is accepted rather than
loosened after the fact.

**Real-data check.** Applied to the raw trackb-2 pairs, the mechanical check fails. Every frozen
arm-T document carries format tells, and the length guesser sorts the arms perfectly. The
trackb-2 design would therefore be refused by this protocol (C35).

## 4. Analysis plan and decision threshold

Per document, the score is the mean rubric total (0-15) over its judgings, plus any imported
human ratings (§5). Per prompt, the difference is T − C.

**Cross-day drift.** 20 documents re-neutralised and re-judged, each from its original source,
by the same neutraliser and the first judge model, on a later UTC calendar day **and** at least
20 hours after that document's first judging. Drift is the mean absolute change in rubric total.
A pair that fails either condition is in-session drift. Such a pair is refused, and an arm left
short makes the run `inconclusive`. Re-neutralising, not only re-judging, is deliberate: the
rewrite is itself a source of noise, so the comparator has to include it.

**Threshold for `cleared`:** the instrument must be valid (judge ≠ generator, blinding passed,
the drift arm complete and cross-day, unparseable scorelines ≤ 10%, voids ≤ 10%), and all three
of these must hold:

1. **Statistical:** an exact paired permutation test over the prompt-level differences returns
   *p* < 0.05 (two-tailed).
2. **Larger than cross-day noise:** the mean difference exceeds twice the cross-day drift,
   where the drift used carries a floor of 0.90. The floor is v9.13's measured drift on this
   rubric, the largest it has recorded. A lucky low drift reading on 20 documents cannot pull the
   bar below 1.80.
3. **Not carried by one domain:** the direction holds in at least three of the four domains.

A valid run that misses the threshold is `null`. An invalid instrument is `inconclusive`.
`evaluate_3()` computes the status from recorded numbers, and no argument lets a caller assert
one (C32).

## 5. Human-rater import path

Human raters may join the panel. `--export-human-packet DIR` writes the opaque-named neutral
documents, the rubric, the origin question and a blank `ratings.csv` outside the repository. It
never writes the blinding key. `--import-ratings FILE` accepts only rows of the form
`doc_id,rater,C1,C2,C3,C4,C5,origin_guess`, where the rater is `human:<id>`, the doc id is a
known opaque id, the bands come from the rubric's vocabulary, and the guess is `procedure`,
`direct` or blank. Any defective row rejects the whole file, because a partial import would
silently change the panel (C33). A model id given as a rater is refused: model judgings are
run, never imported. Imports must happen before `result.json` exists. Human scores enter the
per-document mean, and human origin guesses enter the blinding test. Human participation is
optional, and the default panel is the model judge alone. Committing to human raters requires a
pre-run amendment naming how many raters there are.

## 6. Sample

- 10 prompts from `tests/trackb-catalog-v9.13.md`, unchanged, 1 run per cell: 20 generations.
- 20 neutralisations.
- 40 primary judgings (2 judgings per document).
- 40 origin guesses.
- 20 cross-day re-neutralisations and 20 cross-day re-judgings.
- **Total live invocations: 160.** This figure excludes mechanical retries.
- Blinding seed: `20261214`.
- Exactly one run, in two sittings (day 1, then the cross-day arm). On day 1 the script exits
  with code 4 until the cross-day arm is due. A usage-limit pause exits 3 and resumes the same
  run, and completed calls are never re-spent.

## Pre-run amendments

None as of registration.

## 7. What this run cannot establish, whatever it returns

- **Not a claim about the formatted product.** The thing scored is a neutral rewrite. A
  `cleared` result says the agent's *content* is better within an equal word budget. It does not
  say that the delivered layout helps or hurts a reader.
- **Not free of the neutraliser.** A rewrite can drop or soften content. It does so to both arms
  under one prompt, but compressing about 20x (arm T, 8,785.6 mean words to a 450 target) loses
  more than compressing about 1.5x (arm C, 656.5).
  That asymmetry works *against* arm T, so it cannot manufacture a `cleared`. It can mask a real
  effect.
- **Not a correctness claim.** As in trackb-2, the rubric scores the reasoning as presented. It
  does not re-derive anything.
- **Not prompt-naive.** The ten prompts were scored in trackb-2. Any agent change since then was
  made with trackb-2's result public, so the catalog is not new to the product. A fresh catalog
  would need a new pre-registration id.
- **Not transferable to another model.** Generator, neutraliser and judge are each pinned.
