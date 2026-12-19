# Clickable cross-references: Markdown previewer reading

This page records a measurement, not a guarantee. It answers one question: do the
cross-reference links the delivery pass adds to the reader report and the working file
jump to their targets in a Markdown viewer, and not only in the PDF?

## What was tested

The shipped delivery steps were run unchanged. Step 6 builds the reader report from the
working file, step 8 anchors and links every ground truth (`GT-n`), success criterion
(`SCn`) and chain (`Cn`) mention, and step 9 renders the PDF. The extraction and the
checks come from `scripts/check-report-figures.py` (`extract_step_block`, `run_step`,
`xref_findings`, `xref_pdf_findings`), imported, not re-implemented. The input was one
real local analysis and the report built from it. Counts only appear here; none of its
text is quoted, because those files are the user's own and are not tracked.

SCn links exist only where a file defines `- SCn —` bullets. A file with no such
bullets gets no SCn anchors and no SCn links; the tokens stay plain.

## Renderers used

- `pandoc 3.11`, `-f gfm -t html`: every `href="#x"` must have exactly one `id="x"`.
- A second local renderer (markdown-it) was looked for and not available: there is no
  `node_modules/.bin` in the repository and `npx --no-install markdown-it` found no
  installed package. Nothing was installed.
- The GitHub markdown API rendering was deliberately not run. No text was sent to any
  external service. The previewer evidence here is local only.

## Results

| File | Anchors | Lines changed | Internal links | HTML hrefs | Unresolved | Fenced blocks identical | Second run identical |
|------|---------|---------------|----------------|------------|------------|-------------------------|----------------------|
| working file | 22 | 159 | 330 | 84 | 0 | yes | yes |
| report | 22 | 84 | 147 | 16 | 0 | yes | yes |

- The structured summary block at the end of the working file is byte-identical after
  the pass, and `strip_xrefs` (in `scripts/check-summary-block.py`) restores the
  original working file exactly.
- The report went through step 9 and produced a PDF (`%PDF-` header, exit 0). The PDF
  check found no problems: every internal Markdown link became a typst link to a label
  that exists exactly once, and the source compiled. The report has 147 internal links.
- The prototype's figures on the saved report were 22 anchors, 62 linked lines and 169
  PDF links. Anchors match. The line and link counts differ because this run built a
  fresh report from the working file, which is not the earlier saved report; the
  difference is reported here, not forced to agree.

## How previewers resolve the pattern

A target `<span id="x"></span>` plus a same-page link to `#x` is supported by GitHub, VS Code's
built-in preview and other CommonMark-plus-HTML previewers. GitHub rewrites each id to
`user-content-x` and resolves the `#x` fragment client-side. That rewrite is the unverified part: the
local rendering above does not model it, and the GitHub API rendering that would show
it was not run. A previewer that strips raw HTML shows the links but they do not jump.

## Automated recheck

FIG-GATE reruns the same reading on every push: controls X01 and X02 run the shipped
steps on five tracked fixtures under `tests/xref-v9/`, and the must-fail controls
X03 to X07 turn the gate red if a dangling href, a changed fence, a differing rerun, a
missing PDF label or a link to an undefined id gets through.

## Bounds

- Proven on five fixtures and one real sample, not on every live report.
- Assumption ids (`A-n`) and the SVG figures are not linked.
- Readers deliberately not changed: `first-principles/hooks/delivery-guard.py` (locked
  by CONF-PREREG3; reviewers under `FP_REVIEW=on` read the linked sections, which carry
  the same words), the four CONTRACT-06 harness functions and the preregistration-locked
  confidence scripts. A future live measurement that reads linked working files through
  them should pass the text through `strip_xrefs` first.

See also [the PDF recipe for Eisvogel](EISVOGEL-INTEGRATION.md).
