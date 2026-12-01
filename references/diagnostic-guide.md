# Diagnostic and review guide

## Read logs by cause

1. Find the first independent `!` error and its file/line; later errors may be cascades.
2. Resolve missing files/classes/packages/fonts using the supplied project and pinned environment.
3. Check unmatched braces, environment pairs, command spelling and math/text mode.
4. Run the documented bibliography processor and enough engine passes for citations and references to stabilize.
5. Review warnings separately: undefined references, overfull boxes, float placement, font substitution, and package conflicts have different causes.

## Preserve meaning

Treat numerical values, units, signs, equation operators, citation keys, labels, table cell values, and figure identity as invariants unless the task explicitly changes them. For each changed claim or value, cite the supplied source location. If no evidence supports a correction, preserve the source and flag it.

## Visual checks

Inspect pages containing equations, wide/long tables, floats, citations, and the bibliography. Check clipping, overlap, missing glyphs, wrong numbering, stale references, and template title/author/abstract requirements. Compare against supplied originals only where an original PDF/image is actually provided; report pixel or layout comparisons as observations, not as proof of scientific correctness.

## Evidence to retain

Keep the baseline and final command, engine/version, exit code, compiler log, source hash manifest, concise edit ledger, and final PDF when requested. State exactly which checks were not possible. Never claim successful compilation based only on static inspection.
