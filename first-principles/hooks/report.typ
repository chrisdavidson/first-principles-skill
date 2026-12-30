// Page design for the PDF of a check or decide report. pdf.py compiles it with two files beside it:
// data.json (title, kind, date, confidence, figures) and lead.typ and body.typ, made by pandoc.
#let data = json("data.json")
#let navy = rgb("#1f3864")
#let slate = rgb("#4a5568")
#let hairline = rgb("#c9ced6")
#let band = rgb("#f2f4f7")
#let blue = rgb("#1558c0")

#set document(title: data.title, author: "First Principles")
#set page(
  paper: "us-letter",
  margin: (x: 0.95in, top: 0.95in, bottom: 0.9in),
  header: context if here().page() > 1 {
    set text(size: 8pt, fill: slate)
    block(width: 100%, inset: (bottom: 4pt), stroke: (bottom: 0.4pt + hairline), data.title)
  },
  footer: context {
    set text(size: 8pt, fill: slate)
    block(width: 100%, inset: (top: 5pt), stroke: (top: 0.4pt + hairline), grid(
      columns: (1fr, auto),
      data.date, [Page #counter(page).display() of #counter(page).final().first()],
    ))
  },
)
#set text(font: ("Noto Sans", "Liberation Sans"), size: 10pt, fill: rgb("#1a202c"), lang: "en", hyphenate: false)
#set par(leading: 0.65em, spacing: 1em)
#set list(indent: 0.4em, body-indent: 0.5em)
#set enum(indent: 0.4em, body-indent: 0.5em)

#show link: it => underline(offset: 1.5pt, text(fill: blue, it))
#show heading: it => block(above: 1.3em, below: 0.65em, sticky: true, text(size: 10.5pt, fill: navy, it.body))
#show heading.where(level: 1): it => block(
  width: 100%, above: 1.8em, below: 0.85em, sticky: true, inset: (bottom: 4pt), stroke: (bottom: 1pt + navy),
  text(size: 13.5pt, fill: navy, it.body),
)

#set table(
  inset: (x: 6pt, y: 5pt),
  stroke: (x: none, top: none, bottom: 0.4pt + hairline),
  fill: (_, y) => if y == 0 { navy } else if calc.even(y) { band },
)
#show table.cell: set text(size: 8.5pt)
#show table.cell: set par(leading: 0.5em)
#show table.cell.where(y: 0): set text(fill: white, weight: "bold")
#show figure.where(kind: table): set block(breakable: true)

#show raw: set text(font: ("DejaVu Sans Mono", "Liberation Mono"), size: 8.5pt)
#show raw.where(block: true): it => block(width: 100%, fill: band, inset: 8pt, it)
#show quote: it => block(inset: (left: 10pt, y: 2pt), stroke: (left: 2pt + hairline), text(fill: slate, it.body))

#block(below: 0.7em, text(size: 20pt, weight: "bold", fill: navy, data.title))
#block(below: 1.4em, {
  set text(size: 9pt, fill: slate)
  if data.title != data.kind [#data.kind · ]
  data.date
  if data.confidence != none {
    h(0.8em)
    box(
      fill: (High: rgb("#2f6b4a"), Medium: rgb("#a86a12"), Low: rgb("#a33a2c")).at(data.confidence),
      inset: (x: 6pt), outset: (y: 3.5pt), radius: 2pt,
      text(size: 8pt, weight: "bold", fill: white)[Confidence: #data.confidence],
    )
  }
})

// The answer, up to the report's first section, set apart so it is read first.
#block(width: 100%, fill: band, stroke: (left: 3pt + navy), inset: (x: 13pt, y: 12pt), {
  show heading: it => block(above: 0pt, below: 0.7em, sticky: true, text(size: 13.5pt, fill: navy, it.body))
  include "lead.typ"
})

#include "body.typ"

#if data.figures.len() > 0 {
  heading(level: 1)[Figures checked]
  [A script reworked the sums below. It checks the arithmetic, not whether the inputs or the advice are right.]
  table(
    columns: (1.5fr, 1.7fr, auto, auto),
    align: (left, left, right, left),
    table.header[Figure][Working][Result][Check],
    ..data.figures.flatten(),
  )
}
