## Answer

**The question:** How much storage do users actually get from a 14-drive, 8 TB RAID 6 array after one drive is a hot spare, two drives' worth goes to parity, and 7% of the data is reserved by the file system (§1)? The answer sets the usable capacity the users plan against.

**Recommendation:** Report the usable capacity as 74.43 TiB (about 74.4 TiB), and confirm the file-system reserve base before quoting it as a final figure (chain C2).

**Key findings:**

- The spare and parity drives remove 24 of the 112 TB raw, about 21% of capacity (chain C2).
- The decimal-to-binary unit conversion cuts a further 9.1% when the figure is stated in TiB (chain C2).

**Value and risks:** The figure gives users a checkable number from the stated configuration; it assumes no metadata or expansion overhead beyond the stated reserve, and quoting three significant figures overstates what those inputs support (chain C2).

**Band (from §6):** MEDIUM (chains C1, C2), held there because the parity width and the reserve base are both unverified against a vendor or file-system specification.

**Would change it:** A RAID 6 layout with a different parity width, or a reserve computed on a base other than post-parity data, would move the figure (chains C1, C2).

**Next steps:**

1. Read the array's RAID 6 layout specification to confirm the two-drive parity width (chain C1).
2. Read the file-system reserve specification to confirm the 7% base (chain C2).
3. Quote 74.43 TiB with its stated basis: decimal TB, binary TiB, post-parity, post-spare data, with the reserve applied (chain C2).

FINAL: 74.43 TiB
## 1. Problem Essence

**Core problem:** How many tebibytes of user-visible space remain from a 14 × 8 TB RAID 6 array after one drive is held as a hot spare, two drives' worth of capacity is given to parity, and 7% of the data capacity is reserved by the file system?

**Success criteria:**
- The answer is a single figure in TiB (2^40 bytes), stated to at least three significant figures.
- Each deduction (spare, parity, reserve) is applied to the quantity it governs, so a reader can recount the result from the stated inputs.
- The decimal-to-binary unit conversion is shown explicitly, so the figure can be checked against the TB definition the problem fixes (1 TB = 10^12 bytes).

## 2. Assumptions Table

| Assumption | Type | Treatment | Verdict | Verification |
|------------|------|-----------|---------|--------------|
| 1 TB = 10^12 bytes and 1 TiB = 2^40 bytes | convention | Challenged: unit prefixes are defined terms, so the problem fixes both | Accept — the problem states both definitions explicitly | Definitional; stated in the problem statement |
| One of the 14 drives is held as a hot spare and stores no data, so 13 drives are active | current constraint | Expiry recorded: holds while the spare is unused and not promoted into the array | Accept — stated directly in the problem statement | Problem statement (user-supplied) |
| RAID 6 consumes the capacity of exactly two active drives for parity | convention | Challenged: RAID 6 is a named scheme whose parity width is fixed by its definition, but vendors could differ in layout | Accept — the problem states the parity width; the scheme definition is conventional | unverified — flagged (no RAID vendor specification opened; see GT-3?) |
| The 7% reserve applies to data capacity after parity and spare are removed, not to raw capacity | untested belief | Challenged: the wording "of the data capacity" is read literally | Accept — literal reading of the problem wording; the alternative is ruled out in §5 | Problem wording; no file-system specification opened (see GT-4?) |
| Drives are exactly 8 TB each and the array has no other overhead (metadata, expansion reserve) | untested belief | Flagged: not stated in the problem | Challenge — taken as given by the problem; any other overhead would lower the result | unverified — flagged; the problem does not state it, so no source exists to check it |

## 3. Ground Truths

- **GT-1** Unit definitions: 1 terabyte = 10^12 bytes; 1 TiB = 2^40 = 1,099,511,627,776 bytes — source: the problem statement's own definitions (definitional); read-at-source: problem statement, unit clause.
- **GT-2** The array holds 14 drives of 8 terabytes each, one of which is a hot spare that stores no data, leaving 13 active drives — source: problem statement (user-supplied configuration); read-at-source: problem statement, array clause.
- **GT-3?** RAID 6 reserves the capacity of exactly two active drives for parity — cited to: the conventional RAID 6 definition; reported-by-delegate: not supplied by any delegate, carried from the standard scheme definition; cited source not opened by this analysis.
- **GT-4?** The file system reserves 7% of data capacity, read here as 7% of the post-parity, post-spare data capacity — unverified: the figure is the user's parameter and no file-system specification was opened to confirm how the reserve is computed.

**?-marked:** GT-3?, GT-4? (2 of 4).
**Read-at-source:** GT-1 — problem statement unit clause; GT-2 — problem statement array clause.

Phase 3 failure record: none written for GT-3? or GT-4? because no cited source was named that could be opened; the verification path for each is recorded in §6 and §4.

## 4. Derivation Chains

### Conclusion C1: 88 TB of data capacity remains after the spare and parity are removed

GT-2 (13 active drives) + GT-3? (two parity drives)
→ 11 drives carry data (13 minus 2 parity)
→ 11 × 8 TB = 88 TB of data capacity, in decimal bytes

**Pre-check:** head GT-2, GT-3? · ?-marked: GT-3? · lowest cited: none · Inputs ceiling: MEDIUM
**Confidence:** MEDIUM — the only outstanding input is GT-3?, the RAID 6 two-parity-drive width, which is unverified because no RAID vendor layout specification was opened. Verification: read the array's RAID 6 definition at source and confirm the parity width. The hops are arithmetic and follow; no Rival is live for this endpoint.

### Conclusion C2: 74.43 TiB is what users see

C1 (88 TB data capacity) + GT-4? (7% reserve) + GT-1 (unit definitions)
→ the 7% reserve removes 6.16 TB, leaving 81.84 TB
→ 81.84 × 10^12 bytes divided by 2^40 gives 74.433 TiB

**Pre-check:** head C1 (MEDIUM), GT-4?, GT-1 · ?-marked: GT-4? · lowest cited: MEDIUM · Inputs ceiling: MEDIUM
**Confidence:** MEDIUM — two downgrade causes. First, C1 is MEDIUM because of GT-3?; its verification is the RAID 6 read named in C1. Second, GT-4? is unverified: the reserve could be computed on raw or formatted capacity rather than post-parity data capacity. Verification: read the file-system reserve specification and confirm the 7% base. The unit conversion recomputes independently (81.84 / 1.0995116 = 74.433). The rival readings of the reserve base and of the spare are ruled out in §5.

## 5. Abandoned Reasoning

### Dead End: Treating the hot spare as an active drive

**What was tried:** Counting all 14 drives in the RAID 6 set, which gives 12 data drives and 96 TB of data capacity before the reserve.

**Why abandoned:** Contradicts GT-2, which states the spare stores no data and so is not part of the active set.

**What it ruled out:** A result near 81.2 TiB. Under this reading 12 × 8 TB = 96 TB, less 7% gives 89.28 TB, or 81.20 TiB, about 9.1% above the 74.43 TiB of C2, so this reading is excluded.

### Dead End: Applying the 7% reserve to raw capacity

**What was tried:** Taking 7% of 112 TB (raw) or of 96 TB (after spare only) as the reserve base.

**Why abandoned:** Contradicts the wording "of the data capacity" in the problem statement (GT-4?), which names data capacity as the base.

**What it ruled out:** Reserve bases of 112 TB or 96 TB. The alternative 96 TB base gives a different answer, so the base choice is carried as a stated assumption in §2 and as a verification item in C2.

## 6. Conclusion

**Recommended approach:** Report the usable capacity as 74.43 TiB (about 74.4 TiB), and confirm the file-system reserve base before quoting it as a final figure (chain C2).

**Key insight:** The largest deduction is the spare and parity drives, which remove 24 of 112 TB (about 21%), and the decimal-to-binary conversion adds a separate cut of about 9.1%, so the unit choice matters as much as the array layout (chain C2).

**Trade-offs acknowledged:** The figure assumes no metadata or expansion overhead beyond the stated reserve; any further overhead lowers it, and the 3-significant-figure precision overstates what the stated inputs can support (chain C2).

**Pre-check:** head C2 (MEDIUM), GT-4? · ?-marked: GT-4? · lowest cited: MEDIUM · Inputs ceiling: MEDIUM
**Confidence:** MEDIUM — the conclusion rests on C2, which is MEDIUM because of GT-4?, the file-system reserve base, and C1, which is MEDIUM because of GT-3?, the RAID 6 parity width (chains C1, C2). Verification for GT-3? is the RAID 6 layout read named in C1; verification for GT-4? is the reserve specification named in C2. No conclusion-level downgrade cause remains beyond these two inputs.

## Appendix — process output

Techniques not applied:
- theoretical-limit — not applicable — the question is an arithmetic deduction from stated configuration and unit definitions, with no convention-limited ceiling to derive
- inversion — not applicable — no conclusion here is too clean to need failure enumeration beyond the two `?`-marked inputs already carried in §2
- fishbone — not applicable — the assumption space is four named parameters, enumerable without category brainstorming
- five-whys — not applicable — no root-cause question is posed, and the unit definitions are taken directly from the problem statement

## Assumption audit (process output)

| Chain | Step | Step Text (brief) | Assumption surfaced? | Added to Table? |
|-------|------|-------------------|----------------------|-----------------|
| C1 | 1 | 13 active drives less 2 parity leaves 11 data drives | parity width of two drives (RAID 6) | yes (row 3 of §2, GT-3?) |
| C1 | 2 | 11 × 8 TB = 88 TB | none | n/a |
| C2 | 1 | 7% reserve removes 6.16 TB, leaving 81.84 TB | reserve base is post-parity data capacity | yes (row 4 of §2, GT-4?) |
| C2 | 2 | 81.84 × 10^12 / 2^40 = 74.433 TiB | unit definitions 1 TB = 10^12 and 1 TiB = 2^40 | yes (row 1 of §2, GT-1) |

## §6→§4 closure ledger (process output)

- "Recommended approach: report the usable capacity as 74.43 TiB" → chain C2 ✓
- "Key insight: the spare and parity drives remove 24 of 112 TB, and the decimal-to-binary conversion cuts about 9.1%" → chain C2 ✓
- "Trade-offs acknowledged: the figure assumes no metadata or expansion overhead" → chain C2 ✓
- "Pre-check" line in §6 → chains C1, C2 ✓
- "Confidence: MEDIUM" in §6 → chains C1, C2 ✓

## Self-audit scan (process output)

| Chain | Chain Head (brief) | Form conforming? | Rule applied | Dependency clean? | Band | Act attempted? | Edges fired |
|-------|---------------------|-------------------|---------------|--------------------|------|-----------------|-------------|
| C1 | GT-2 + GT-3? | yes | n/a | yes | MEDIUM | no | none |
| C2 | C1 + GT-4? + GT-1 | yes | n/a | yes (cites C1, which resolves to the chain above) | MEDIUM | no | none |

| §6 Span (brief) | Construct | Claim under R11? | R11 clause applied | Chain cited |
|-------------------|-----------|-------------------|----------------------|---------------|
| Recommended approach | bold lead-in | yes | a bold lead-in whose colon closes the bold span | C2 |
| Key insight | bold lead-in | yes | a bold lead-in whose colon closes the bold span | C2 |
| Trade-offs acknowledged | bold lead-in | yes | a bold lead-in whose colon closes the bold span | C2 |
| Pre-check line | bold lead-in | yes | a bold lead-in whose colon closes the bold span | C1, C2 |
| Confidence line | bold lead-in | yes | a bold lead-in whose colon closes the bold span | C1, C2 |

Scan complete: 2 chain rows, one per section-4 chain block in order; 5 section-6 rows, one per construct in order — 5 claims under R11, 0 excluded. 0 chains malformed, 0 claims untraced.

Disclosure: both chain rows show Act attempted? = no. No source was opened for GT-3? or GT-4?, which are load-bearing inputs. That is a Phase 3 verification gap, not a conforming result, and it is carried into the gate verdict for Criterion 3.

## Adversarial pass (process output)

**Recompute** — 14 − 1 spare = 13 active; 13 − 2 parity = 11 data drives; 11 × 8 = 88 TB; 88 × 0.93 = 81.84 TB; 81.84 × 10^12 / 1.099511627776 × 10^12 = 74.433 TiB. Each intermediate is smaller than its base, as the operations require.

**Sensitivity** — flip ground truth: GT-3? (the RAID 6 parity width). If parity were one drive, the result would be 12 × 8 = 96 TB, less 7% = 89.28 TB, or 81.20 TiB. GT-3? is `?`-marked, so verification is named in C1 and the confidence line carries a caveat. Weakest link: C1 on GT-3?; C2 on GT-4? (reserve base).

**Rival** — the 81.20 TiB reading that counts the spare as active. Ruled out by GT-2 and recorded in §5 as the first dead end.

**Premise** — the headline figure of 74.43 TiB has already been shown false by a discovered parity width or reserve base that differs from the one assumed.

**Causes** — generated from three viewpoints:
- Operator, who assumes the spare is in the array: the figure is about 9.1% too high (81.20 TiB).
- Vendor or implementer, whose RAID 6 layout uses a different parity width or reserves more than two drives: the figure moves by the full drive width.
- Reader or auditor, who reads the 7% reserve against raw capacity: the usable figure becomes 88 − 7.84 = 80.16 TB, about 72.9 TiB, a different base giving a different result.
- Reader or auditor, who reads TB as 1000^4 and TiB as 1024^4 but mixes the two: the figure is off by about 9.1%.
- File-system overhead (metadata, journal) not in the stated reserve: the figure is lower and the 3-significant-figure precision overstates it.

**Clusters** —
1. Parity width and array layout: bears on GT-3? and C1.
2. Reserve base: bears on GT-4? and C2.
3. Unit and overhead assumptions: bear on GT-1 and C2, and on the precision stated in §6.

**Disposition** —
1. Parity width: accepted risk, mitigated by stating the RAID 6 read as the verification step on C1 and the confidence line.
2. Reserve base: accepted risk, mitigated by naming the file-system specification read in C2 before the figure is quoted as final.
3. Unit and overhead: plan change: §6 states the basis (decimal TB, binary TiB, no extra overhead) so the figure is checkable.

**Falsification** — the conclusion is false if the array's RAID 6 layout uses a parity width other than two active drives, or if the file system computes its 7% reserve on a base other than post-parity data capacity.

## Self-Audit Gate (process output)

**Criterion 1: Identify Essence**
Quoted span: "How many tebibytes of user-visible space remain from a 14 × 8 TB RAID 6 array after one drive is held as a hot spare, two drives' worth of capacity is given to parity, and 7% of the data capacity is reserved by the file system?"
Band: **Rigorous**
Justification: The Essence Statement is a single sentence naming the question, and the success criteria are checkable against the conclusion (the TiB figure and the stated deductions).

**Criterion 2: Challenge Assumptions**
Quoted span: "| 1 TB = 10^12 bytes and 1 TiB = 2^40 bytes | convention | ... | Accept — the problem states both definitions explicitly |"
Band: **Rigorous**
Justification: Every row uses a four-type scheme label, verdicts lead with a token followed by an em-dash, and the `unverified — flagged` notation appears on the RAID and overhead rows; the Assumption Audit scan (process output) covers both chains step by step.

**Criterion 3: Establish Ground Truths**
Quoted span: "GT-3? RAID 6 reserves the capacity of exactly two active drives for parity … cited source not opened by this analysis." and "?-marked: GT-3?, GT-4? (2 of 4)."
Band: **Sound**
Justification: IDs are stable, the `?` enumeration matches the list, and GT-1 and GT-2 name read-at-source locations. The band is Sound rather than Rigorous because GT-3? and GT-4? feed load-bearing chains and no source was opened for either, so the Phase 3 verification step was not performed; the `?` suffixes and the §4 confidence caveats disclose this, which keeps the shortfall at Sound rather than Hand-wavy.

**Criterion 4: Reason Upward**
Quoted span: "→ the 7% reserve removes 6.16 TB, leaving 81.84 TB" (chain C2, section 4); and the self-audit scan rows for C1 and C2 read "Form conforming? yes" with "Dependency clean? yes".
Band: **Rigorous**
Justification: Each conclusion has one chain, each chain has an intermediate, all hops are arrow-led and single-inference, the Abandoned Reasoning section documents two dead ends with structural reasons, no analogy is used, and the arithmetic recomputes.

**Criterion 5: Validate**
Quoted span: "**Confidence:** MEDIUM — the only outstanding input is GT-3?, the RAID 6 two-parity-drive width, which is unverified because no RAID vendor layout specification was opened."
Band: **Rigorous**
Justification: Each MEDIUM line names its `?` input and the verification that would remove it, the rating matches the weakest chain, and the adversarial record carries all parts (Recompute, Sensitivity, Rival, Premise, Causes, Clusters, Disposition, Falsification).

**Criterion 6: Conclusion-to-Ground-Truth Traceability**
Quoted span: "**Key insight:** The largest deduction is the spare and parity drives, which remove 24 of 112 TB (about 21%) … (chain C2)."
Band: **Rigorous**
Justification: Every §6 claim traces to C1 or C2 (closure ledger, self-audit scan), and the Key insight names a non-obvious finding about which deduction dominates and how the unit choice compares, rather than restating the recommended approach.

**Gate result:** cleared · passes: 1 · Fix/Repeat fired: no

## Structured summary (process output)

```json
{
  "schema_version": 1,
  "run_mode": "full-composer",
  "assumptions": [
    {"id": "A-1", "type": "convention", "verdict": "Accept"},
    {"id": "A-2", "type": "current constraint", "verdict": "Accept"},
    {"id": "A-3", "type": "convention", "verdict": "Accept"},
    {"id": "A-4", "type": "untested belief", "verdict": "Accept"},
    {"id": "A-5", "type": "untested belief", "verdict": "Challenge"}
  ],
  "ground_truths": [
    {"id": "GT-1", "read_at_source": true},
    {"id": "GT-2", "read_at_source": true},
    {"id": "GT-3", "read_at_source": false},
    {"id": "GT-4", "read_at_source": false}
  ],
  "chains": [
    {"id": "C1", "confidence": "MEDIUM", "rests_on": ["GT-2", "GT-3?"]},
    {"id": "C2", "confidence": "MEDIUM", "rests_on": ["C1", "GT-4?", "GT-1"]}
  ],
  "dead_ends": [
    "Treating the hot spare as an active drive",
    "Applying the 7% reserve to raw capacity"
  ],
  "techniques": {
    "applied": [],
    "not_applied": [
      {"technique": "theoretical-limit", "phase": 4, "reason": "the question is an arithmetic deduction from stated configuration and unit definitions, with no convention-limited ceiling to derive"},
      {"technique": "inversion", "phase": 2, "reason": "no conclusion here is too clean to need failure enumeration beyond the two ?-marked inputs already carried in section 2"},
      {"technique": "fishbone", "phase": 2, "reason": "the assumption space is four named parameters, enumerable without category brainstorming"},
      {"technique": "five-whys", "phase": 3, "reason": "no root-cause question is posed, and the unit definitions are taken directly from the problem statement"}
    ]
  },
  "gate": {
    "passes": [
      {"bands": ["Rigorous", "Rigorous", "Sound", "Rigorous", "Rigorous", "Rigorous"], "gate_cleared": true, "hand_wavy_cap_cleared": true}
    ],
    "fix_repeat_fired": false,
    "cleared": true
  },
  "re_entry": {
    "fired": false,
    "edges": []
  },
  "conclusion": {
    "recommendation": "Report the usable capacity as 74.43 TiB (about 74.4 TiB), and confirm the file-system reserve base before quoting it as a final figure (chain C2).",
    "confidence": "MEDIUM",
    "rests_on": ["C2", "GT-4?"]
  }
}
```
