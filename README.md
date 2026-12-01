# LaTeX Build Review

An agent skill for taking a real scientific LaTeX project from task intake through conservative editing, compile diagnosis, consistency checks, and reproducible handoff.

## Install and call

Install this directory as a skill (the evaluator installs it at `/skills/weekly-skill`). Trigger it for a task that edits/builds LaTeX, adapts a supplied template, or diagnoses TeX errors. Give the agent the actual manuscript, task instructions, bibliography, figures, and template files. The skill reads `/input/case.json` and `task.md`, works in `/app/work`, and returns editable files and `result.json` under `/app/output`.

The audit/build helper uses Python 3 standard library only (no `pip` packages). Check the TeX engine separately; the helper never installs packages or substitutes a template's engine. Copy the supplied project to a writable work directory before running it; keep original inputs untouched. Example:

```sh
python scripts/latex_audit.py audit ./work/paper --root main.tex --out ./work/source-audit.json
python scripts/latex_audit.py diagnose ./work/paper --root main.tex --engine latexmk --out ./work/diagnostics.json
python scripts/latex_audit.py build ./output/paper --root main.tex --engine latexmk --out ./output/build-report.json
```

## Method

The workflow records source hashes, establishes a real baseline, groups the full compiler log by root cause, makes minimal edits, checks labels/citations/assets, and rebuilds with the declared engine until references converge. The helper's `source_manifest` field records discovered hashes; add macro-generated assets manually. `diagnose` is evidence collection only, never a successful-build gate. The skill writes a per-run `/app/output/BUILD.md`; the helper writes `build-report.json` in the project and copies it to `--out`. Source scans are advisory: conditional TeX, custom macros, and generated bibliography data still require human/log inspection.

## Scope and limits

Works best with a self-contained project and an installed TeX distribution. It does not promise that arbitrary templates compile in an unavailable environment, prove scientific validity, automatically repair every TeX package conflict, or replace visual inspection. Missing assets, fonts, publisher files, and uncertain scientific changes are reported rather than invented.

## Illustrative example (not an official case result)

Input: `paper.tex` includes `sections/method.tex`, `refs.bib`, and `figures/pipeline.pdf`; task asks to fix broken references and compile with the supplied template.

Call: inventory the project, run baseline, inspect all log diagnostics, reconcile undefined labels/citation keys against supplied sources, rebuild using the template command, and inspect the PDF.

Illustrative output (not an official case result):

```json
{
  "case_id": "example-case",
  "status": "partial",
  "deliverables": ["paper/main.tex"],
  "sources": [{"path": "paper/main.tex", "sha256": "<observed hash>"}],
  "change_records": [],
  "build": {"status": "unavailable", "error": "latexmk was not found on PATH"},
  "uncertainty": ["Compilation could not be verified in this environment"]
}
```

In a real run, preserve every key and value from the case's `output_contract`; the short JSON above only demonstrates field shape. Use `status=complete` only if the actual strict build succeeds and requested checks pass; otherwise report `partial`/`failed`, the observed dependency/error, evidence path, and unresolved items. No score or benchmark result is implied by this example.

## Reproducibility record

Record TeX distribution and engine version, class/template source/version, relevant package and font versions, exact command, working directory, build passes, exit status, and log/PDF paths. Keep generated temporary files out of the final source package.

