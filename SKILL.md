---
name: latex-build-review
description: Use when a scientific writing task involves creating or editing LaTeX source, fitting a supplied journal or conference template, resolving compile errors, checking equations, tables, citations, or producing a reproducible PDF. Do not use for prose-only edits that do not touch LaTeX.
---

# LaTeX Build Review

Turn the user's actual manuscript, task, and supplied template into editable LaTeX source with a verifiable build trail. Preserve scientific meaning and never invent missing measurements, references, template requirements, package versions, or compiler results.

## Runtime locations

- Read the original case from `/input/case.json`, `task.md`, and all material paths named by the case. Treat these files as authoritative; do not infer content from filenames or subject labels.
- Work only in `/app/work` while inspecting and preparing changes. Put the final editable project and `result.json` in `/app/output`.
- Preserve every original `output_contract` field in `result.json`, add `case_id`, and include `status`, `sources`, `uncertainty`, and `change_records`. Keep the original contract values intact.
- Copy only the project files needed to build the result. Do not include caches, `.aux`, `.log`, `.out`, `.fls`, `.fdb_latexmk`, editor backups, or unrelated source material in the deliverable.

## Workflow

1. **Inventory before editing.** Identify the root `.tex`, included files, bibliography databases, figures, class/style files, compiler and template constraints. If there are multiple plausible roots, inspect their `\\documentclass`, `\\begin{document}`, and `\\input`/`\\include` relationships. Record paths and SHA-256 hashes of original inputs in `/app/work/source_manifest.json`.
2. **Translate the task into a checklist.** Capture requested edits, audience, language, venue/template, required sections, output files, and explicit invariants. Mark each as done, unresolved, or not applicable. Treat equations, data, units, citations, labels and claims as protected unless the task explicitly requests a change.
3. **Establish a baseline.** Run the supplied compiler command and template as-is when possible. Save the complete command, engine/version, working directory, exit status, and log path. If compilation cannot run, state the exact missing executable, package, font, or file; never describe an unrun build as successful.
4. **Diagnose in dependency order.** Read the full log, not only the first error. Group diagnostics by root cause: missing input/class/package/font; syntax/environment mismatch; citation/reference pass not converged; layout warning; or downstream cascade. Fix the earliest independent cause, then rebuild. Avoid masking errors with `\\nonstopmode`, broad warning suppression, guessed package substitutions, or deleting required content.
5. **Edit minimally and preserve provenance.** Keep the template's class and required structure. Do not rewrite scientific claims to make them sound stronger. Preserve numeric values, signs, units, equation structure/numbering, citation keys, labels, and figure/table meaning. For substantive edits, record file and line or stable section, before/after summary, reason, evidence source, and whether human confirmation is needed.
6. **Check internal consistency.** Resolve every `\\ref`/`\\eqref`/`\\autoref` and citation key against labels and bibliography data; check duplicate labels, missing graphics/includes, required template fields, equation references, table headers/units, and explicitly requested changes. If the task requests a figure, generate it only from supplied data/code or clearly identified sources; retain editable figure source and record its inputs. Compare against a supplied original when one exists, documenting what matches and any differences. A source-level scan is a warning aid, not proof of semantic correctness. Inspect generated PDF pages when the render tool is available, especially equations, tables, floats, margins, fonts, and references.
7. **Build to convergence.** Prefer the template's documented build tool. For latexmk, preserve its configured engine and bibliography tool. Otherwise run the requested engine and bibliography processor in the documented order, repeating only until references and citations stabilize or the configured limit is reached. Do not silently switch engines. Save each command and result; include the final PDF only when it is actually generated and requested/useful.
8. **Package and report.** Keep a clean, editable directory tree. Include a concise `BUILD.md` with exact engine/version, template/class version or source, relevant package/font requirements, commands, pass sequence, and known limitations. Include `result.json` with contract fields, case id, status (`complete`, `partial`, or `failed`), deliverable paths, source manifest, concise change records, build evidence, unresolved issues, and uncertainty. A warning is not an error; do not claim a warning-free build unless the log supports it.

## Script use

The bundled `scripts/latex_audit.py` has no third-party Python dependencies:

```text
python /skills/weekly-skill/scripts/latex_audit.py audit PROJECT_ROOT [--root main.tex]
python /skills/weekly-skill/scripts/latex_audit.py build PROJECT_ROOT [--root main.tex] [--engine latexmk|xelatex|lualatex|pdflatex] [--timeout 180]
```

`audit` reports likely missing/duplicate labels, citations, bibliography keys, and referenced files; manually review dynamic macros and conditionals. `build` invokes the selected available engine and writes a machine-readable report to `PROJECT_ROOT/build-report.json`. It does not edit sources or install packages. For supplied templates, honor their build instructions instead of forcing an engine.

## Failure handling

- Missing tool/package/font/class: report the exact dependency and a reproducible installation/source instruction if known; do not fetch arbitrary files or change the template silently.
- Cascading errors: identify the earliest independent failure, repair it, and rebuild before addressing later diagnostics.
- Unresolved reference/citation: inspect source key and bibliography; report absent source material rather than fabricate a key or entry.
- Layout defect: prefer semantic table/float/line-break fixes; do not shrink the whole document or crop a figure to hide overflow without explicit approval.
- Insufficient evidence or conflicting sources: keep the original conservative wording, mark the uncertainty, and leave an actionable human-confirmation item.
- Time or tool limit: save the best editable partial result, its build log/report, and a truthful `partial` or `failed` status.

## Completion gate

Before reporting completion, confirm: task checklist covered; original factual values and citations preserved or traceably changed; final `.tex` is editable; compile status is supported by an actual exit code and log; requested files are present; result contract fields are preserved; unresolved issues and provenance are explicit. The example in `README.md` is illustrative only and is not an official case result.
