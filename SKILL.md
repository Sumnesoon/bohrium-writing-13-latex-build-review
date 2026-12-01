---
name: latex-build-review
description: Use when a scientific writing task involves creating or editing LaTeX source, fitting a supplied journal or conference template, resolving compile errors, checking equations, tables, citations, or producing a reproducible PDF. Do not use for prose-only edits that do not touch LaTeX.
---

# LaTeX Build Review

Focus: reliable repair and handoff of a supplied scientific LaTeX project. Produce editable source, identify independent compiler causes beyond the first cascade, preserve scientific invariants, and leave an auditable build record. Never invent measurements, references, template requirements, package versions, or compiler results.

## Runtime locations

- Read the original case from `/input/case.json`, `task.md`, and all material paths named by the case. Treat these files as authoritative; do not infer content from filenames or subject labels.
- Work only in `/app/work` while inspecting and preparing changes. Put the final editable project and `result.json` in `/app/output`.
- Preserve every original `output_contract` field in `result.json`, add `case_id`, and include `status`, `sources`, `uncertainty`, and `change_records`. Keep the original contract values intact.
- Copy only the project files needed to build the result. Do not include caches, `.aux`, `.log`, `.out`, `.fls`, `.fdb_latexmk`, editor backups, or unrelated source material in the deliverable.

## Workflow

1. **Inventory before editing.** Read the real case, task, source manuscript and supplied template. Identify the main `.tex`, included files, bibliography databases, figures, local class/style files, build command and engine constraints. If multiple roots are plausible, do not guess: use `audit` without `--root`, inspect the candidates, then pass the selected root explicitly. Save the audit JSON under `/app/work/source-audit.json`; its `source_manifest` field contains the paths, byte sizes and SHA-256 hashes for discovered source files/assets. Add any files missed by static discovery (for example assets selected by macros) to the manifest and explain how they were identified.
2. **Translate the task into a checklist.** Capture requested edits, audience, language, venue/template, required sections, output files, and explicit invariants. Mark each as done, unresolved, or not applicable. Treat equations, data, units, citations, labels and claims as protected unless the task explicitly requests a change. When the task is writing, translation, or structural revision rather than debugging, deliver the requested manuscript work first; use the audit/build loop as verification, not as a substitute for the requested content.
3. **Establish a baseline.** Run the template's exact build command as supplied when possible. Save the command, engine and version, TeX distribution/version if available, working directory, exit code, and logs. If compilation cannot run, name the missing executable/package/font/file; never report an unrun build as successful.
4. **Diagnose all independent causes.** First run the helper's diagnostic mode, which uses noninteractive continuation only to collect log evidence; this pass is never treated as a valid build. Read the complete log and group messages into independent causes (missing local input/class/package/font, syntax/environment mismatch, bibliography/reference convergence, layout, and downstream cascade). Repair the earliest independent cause, then rerun diagnosis. Do not suppress warnings or treat `nonstopmode` output as success.
5. **Edit minimally and preserve provenance.** Keep the template's class and required structure. Do not rewrite scientific claims to make them sound stronger. Preserve numeric values, signs, units, equation structure/numbering, citation keys, labels, and figure/table meaning. For substantive edits, record file and line or stable section, before/after summary, reason, evidence source, and whether human confirmation is needed.
6. **Check internal consistency.** Resolve every `\\ref`/`\\eqref`/`\\autoref` and citation key against labels and bibliography data; check duplicate labels, missing graphics/includes, required template fields, equation references, table headers/units, and explicitly requested changes. If the task requests a figure, generate it only from supplied data/code or clearly identified sources; retain editable figure source and record its inputs. Compare against a supplied original when one exists, documenting what matches and any differences. A source-level scan is a warning aid, not proof of semantic correctness. Inspect generated PDF pages when the render tool is available, especially equations, tables, floats, margins, fonts, and references.
7. **Build to convergence.** Use the template's documented command and engine. Prefer `latexmk` when the project supplies/configures it; the helper respects `latexmkrc`. For direct engines, run the required BibTeX/Biber backend when indicated, then repeat the engine only until auxiliary files stabilize or the pass/time limit is reached. Never switch engines silently. Require a successful strict build exit code for `complete`; a diagnostic pass, existing PDF, or partial output does not count.
8. **Package and report.** Keep a clean, editable source tree. Create an actual per-case `/app/output/BUILD.md` recording engine/distribution version, template/class source and version, relevant local packages/fonts, exact commands, pass sequence, exit codes, log paths, convergence, PDF path/hash, and checks that were not possible. This execution record is separate from the bundled skill-maintenance guide. Create `/app/output/result.json` by copying every original `output_contract` key/value and adding `case_id`, truthful `status` (`complete`, `partial`, or `failed`), deliverable paths, `sources`/hashes, `change_records`, build evidence, unresolved issues, and uncertainty. Do not replace absent contract values with guesses. Warnings must be represented separately from fatal errors. Before returning, parse the JSON and confirm all original contract keys and values are preserved; if a contract value cannot be represented without alteration, report the conflict explicitly.

## Helper commands

Run the bundled Python 3 standard-library helper with absolute project paths when available:

```text
python /skills/weekly-skill/scripts/latex_audit.py audit /app/work/project [--root main.tex] --out /app/work/source-audit.json
python /skills/weekly-skill/scripts/latex_audit.py diagnose /app/work/project --root main.tex --engine latexmk --out /app/work/baseline-diagnostics.json
python /skills/weekly-skill/scripts/latex_audit.py build /app/output/project --root main.tex --engine latexmk --timeout 180 --out /app/output/build-report.json
```

`audit` identifies a unique nested `\\documentclass` root when possible, checks reachable `\\input`/`\\include` files, local graphics, bibliography keys, duplicate labels and unresolved references, and emits a source hash manifest. Ambiguous roots require `--root`. Copy the input tree to `/app/work/project` before running tools; do not modify `/input`. `diagnose` deliberately continues after TeX errors to collect evidence and is never a success gate. `build` uses strict error handling; direct engines require stable auxiliary files and a working bibliography backend. The helper writes per-pass logs beside the root and `build-report.json` in the project directory; `--out` additionally writes a report copy. If a helper returns `tool_error`, `unavailable`, or times out, capture that JSON and continue with a manual/log-based fallback where possible. Do not let a helper exception erase the partial deliverable or produce a false `complete` status.

## Failure handling

- Missing tool/package/font/class: report the exact dependency and a reproducible installation/source instruction if known; do not fetch arbitrary files or change the template silently.
- Cascading errors: identify the earliest independent failure, repair it, and rebuild before addressing later diagnostics.
- Unresolved reference/citation: inspect source key and bibliography; report absent source material rather than fabricate a key or entry.
- Layout defect: prefer semantic table/float/line-break fixes; do not shrink the whole document or crop a figure to hide overflow without explicit approval.
- Insufficient evidence or conflicting sources: keep the original conservative wording, mark the uncertainty, and leave an actionable human-confirmation item.
- Time or tool limit: save the best editable partial result, its build log/report, and a truthful `partial` or `failed` status.
- Helper crash or malformed report: retain the exact exception text in the work log, continue by reading source and compiler logs directly, and mark any missing check as unresolved. A script error is not permission to claim the case failed before saving usable source.

## Completion gate

Before reporting completion, confirm: task checklist covered; source invariants preserved or traceably changed; final `.tex` and needed companion files are editable; compile status is supported by an actual strict exit code and logs; requested files and original contract fields are present; per-case sources, changes, limits and uncertainty are explicit. Static checks and a successful build do not substitute for visual PDF inspection or source-based scientific review. Examples in the documentation are illustrative, not official case results.

