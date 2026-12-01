# Diagnostic and review guide

## Read logs by cause

1. Run a noninteractive diagnostic pass only to collect the full log; it is not a successful build. Find each independent `!` error with its file/line; later messages may be cascades from the same cause.
2. Resolve missing files/classes/packages/fonts using the supplied project and pinned environment.
3. Check unmatched braces, environment pairs, command spelling and math/text mode.
4. Run the documented bibliography processor (BibTeX or Biber as configured) and repeat the engine until references and auxiliary files stabilize. Prefer the template's `latexmk` command when available.
5. Review warnings separately: undefined references, overfull boxes, float placement, font substitution, and package conflicts have different causes.

## Preserve meaning

Treat numerical values, units, signs, equation operators, citation keys, labels, table cell values, and figure identity as invariants unless the task explicitly changes them. For each changed claim or value, cite the supplied source location. If no evidence supports a correction, preserve the source and flag it.

## Visual checks

Inspect pages containing equations, wide/long tables, floats, citations, and the bibliography. Check clipping, overlap, missing glyphs, wrong numbering, stale references, and template title/author/abstract requirements. Compare against supplied originals only where an original PDF/image is actually provided; report pixel or layout comparisons as observations, not as proof of scientific correctness.

## Evidence to retain

Keep the baseline and final command, engine/version, exit code, compiler log, source hash manifest, concise edit ledger, and final PDF when requested. State exactly which checks were not possible. Never claim successful compilation based only on static inspection.

## Result handoff

Return editable source files and `/app/output/result.json`. Preserve all original `output_contract` keys and values from `/input/case.json`; add `case_id`, honest status, deliverable paths, source locations/hashes, change records, build evidence, unresolved items, and uncertainty. Put a run-specific build record at `/app/output/BUILD.md`; do not treat this resource-maintenance guide as evidence of a case build. Validate that JSON parses and required contract fields survive serialization. If compilation or rendering is unavailable, retain usable partial source and say exactly what remains unverified.

