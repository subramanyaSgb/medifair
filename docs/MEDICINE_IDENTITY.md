# Local medicine identity groundwork (FR-20–36)

This is a standalone, deterministic parser and exact-key matcher, not a
production OCR interpretation, price rule, or clinical comparison. It expects
an already reviewed transcription of explicit printed fields. Environment
variables and reference files cannot enable it on the public app.

## Accepted representation

The first segment is the printed brand, including suffixes and punctuation.
Subsequent segments are semicolon-separated labelled fields. Use explicit
values only; a reminder on the package is not proof of the missing route,
form, release type, salt, strength, or pack. Fictional example:

```text
Demo Pill-X SR; ingredient=Fictional 1|Free base|12.50 mg; form=tablet; route=oral; release=sustained; pack=10 tablets
```

Repeat `ingredient=name|salt|strength` for every explicitly identified active
ingredient; dosage form (`form`), `route`, `release`, and `pack` each appear
once. Salt (or explicitly printed free form such as “Free base”) must be
present. No parser rule expands a brand suffix such as “SR” to a release type.
Exact matching ignores case, repeated spaces, component order, and decimal
trailing zeroes, but preserves component identity, punctuation and suffixes.
It does not convert strengths between unit systems, treat different salts as
equivalent, or map different release codes. An exact match is returned only if
exactly one complete candidate qualifies. Duplicate candidates cause
abstention, not silent deduplication or ranking.

This slice accepts a narrow set of discrete dosage forms and explicit numeric
strengths in mcg, mg, g, IU or units. Concentrations, multi-pack counts,
ambiguous units, fractions and unsupported forms abstain. The quantity helper
requires a separate observed and confirmed `pack` or `unit` billing basis
and a positive integer quantity; it does not infer whether an item was sold
loose or interpret a cut strip. It returns a count, never a price.

## Remaining gates

Real packaging and plain OCR lines are not automatically parsed into this
labelled representation. A reference integration would need verified source
coverage, validated entry and import mappings, and realistic evaluation of
uncertainty. This is not generic or therapeutic substitution; no public
recommendation, price finding, clinical decision, or legal price claim relies
on it.
