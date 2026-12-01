# Building and maintaining the skill resource

The skill helper is a single Python 3 standard-library script. No `pip install` is required. The LaTeX project itself requires the engine, class, packages, fonts, and bibliography tools declared by its supplied template; this skill does not bundle or guess them.

```sh
python scripts/latex_audit.py audit PATH_TO_PROJECT --root main.tex
python scripts/latex_audit.py build PATH_TO_PROJECT --root main.tex --engine latexmk --timeout 180
```

Use the exact engine specified by the paper/template. `latexmk` is preferred when the project already declares it because it coordinates bibliography and reference passes. If it is unavailable, report that fact; only use a direct engine if the template's instructions give the complete pass sequence. Copy the input to a writable work directory before invoking tools. `audit` writes no files except an optional JSON report; `diagnose` and `build` write per-pass logs beside the root. `build` also writes `build-report.json` in the project directory and can copy the report to `--out`.

For reproducible manuscript builds, retain the TeX distribution release, engine version, class/style source and version, relevant package/font versions, bibliography backend, exact command and pass sequence. Re-run from a clean copy when comparing builds. Inspect the resulting PDF; a zero exit code alone cannot confirm visual correctness. This bundled `BUILD.md` documents the skill resource. Each case run must write its own evidence record to `/app/output/BUILD.md`.

