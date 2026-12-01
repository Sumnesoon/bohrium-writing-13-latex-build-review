#!/usr/bin/env python3
"""Advisory LaTeX project audit and bounded build runner (Python stdlib only)."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path


COMMAND_RE = re.compile(r"(?<!\\)%")
LABEL_RE = re.compile(r"\\label\s*\{([^{}]+)\}")
REF_RE = re.compile(r"\\(?:[a-zA-Z]*ref|eqref|pageref)\s*\{([^{}]+)\}")
CITE_RE = re.compile(r"\\(?:cite|citep|citet|autocite|parencite|textcite|nocite)(?:\[[^\]]*\]){0,2}\s*\{([^{}]+)\}")
FILE_RE = re.compile(r"\\(?:input|include|subfile|includegraphics)\s*(?:\[[^\]]*\])?\s*\{([^{}]+)\}")
BIB_RE = re.compile(r"\\(?:bibliography|addbibresource)\s*(?:\[[^\]]*\])?\s*\{([^{}]+)\}")
BIB_KEY_RE = re.compile(r"@\w+\s*\{\s*([^,\s]+)\s*,", re.I)


def uncomment(text: str) -> str:
    """Remove TeX comments while respecting escaped percent signs."""
    kept = []
    for line in text.splitlines():
        out, i = [], 0
        while i < len(line):
            if line[i] == "%":
                slashes = 0
                j = i - 1
                while j >= 0 and line[j] == "\\":
                    slashes += 1
                    j -= 1
                if slashes % 2 == 0:
                    break
            out.append(line[i])
            i += 1
        kept.append("".join(out))
    return "\n".join(kept)


def resolve_file(root: Path, value: str, graphics: bool = False) -> Path | None:
    value = value.strip()
    if not value:
        return None
    base = (root.parent / value)
    candidates = [base]
    if not base.suffix:
        suffixes = [".tex"]
        if graphics:
            suffixes = [".pdf", ".png", ".jpg", ".jpeg", ".eps", ".svg"]
        candidates.extend(base.with_suffix(ext) for ext in suffixes)
    return next((p for p in candidates if p.is_file()), None)


def discover_tex(root: Path) -> list[Path]:
    found = set()
    pending = [root]
    while pending:
        current = pending.pop()
        if current in found or not current.is_file():
            continue
        found.add(current)
        try:
            text = uncomment(current.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        for raw in FILE_RE.findall(text):
            target = resolve_file(current, raw, graphics=False)
            if target and target.suffix.lower() == ".tex":
                pending.append(target)
    return sorted(found)


def audit(root_dir: Path, root_name: str | None) -> dict:
    root_dir = root_dir.resolve()
    roots = [root_dir / root_name] if root_name else sorted(root_dir.glob("*.tex"))
    if not roots:
        raise ValueError("No .tex root found; pass --root explicitly")
    for path in roots:
        if not path.is_file():
            raise ValueError(f"Root file not found: {path}")
    tex_files = sorted({f for root in roots for f in discover_tex(root)})
    labels: dict[str, list[str]] = {}
    refs: list[dict] = []
    cites: list[dict] = []
    missing_files: list[dict] = []
    bib_paths: set[Path] = set()
    for path in tex_files:
        text = uncomment(path.read_text(encoding="utf-8", errors="replace"))
        rel = str(path.relative_to(root_dir))
        for label in LABEL_RE.findall(text):
            labels.setdefault(label.strip(), []).append(rel)
        refs.extend({"key": k.strip(), "file": rel} for k in REF_RE.findall(text))
        cites.extend({"key": k.strip(), "file": rel} for group in CITE_RE.findall(text) for k in group.split(","))
        for raw in FILE_RE.findall(text):
            is_graphic = "includegraphics" in text[max(0, text.find("{" + raw + "}") - 24):text.find("{" + raw + "}")]
            if not resolve_file(path, raw, graphics=is_graphic):
                missing_files.append({"path": raw, "source": rel, "kind": "graphic-or-tex"})
        for raw in BIB_RE.findall(text):
            for item in raw.split(","):
                name = item.strip()
                candidate = path.parent / name
                if not candidate.suffix:
                    candidate = candidate.with_suffix(".bib")
                if candidate.is_file():
                    bib_paths.add(candidate)
                else:
                    missing_files.append({"path": name, "source": rel, "kind": "bibliography"})
    bib_keys = set()
    for bib in bib_paths:
        bib_keys.update(BIB_KEY_RE.findall(bib.read_text(encoding="utf-8", errors="replace")))
    defined = set(labels)
    duplicate = {k: v for k, v in labels.items() if len(v) > 1}
    missing_refs = [r for r in refs if r["key"] not in defined]
    # '*' means all bibliography entries and does not name an individual key.
    missing_cites = [c for c in cites if c["key"] not in bib_keys and c["key"] != "*"]
    return {
        "root_files": [str(p.relative_to(root_dir)) for p in roots],
        "tex_files": [str(p.relative_to(root_dir)) for p in tex_files],
        "bibliography_files": [str(p.relative_to(root_dir)) for p in sorted(bib_paths)],
        "counts": {"tex_files": len(tex_files), "labels": len(labels), "references": len(refs), "citations": len(cites)},
        "duplicate_labels": duplicate,
        "unresolved_references": missing_refs,
        "unresolved_citations": missing_cites,
        "missing_inputs_or_assets": missing_files,
        "limitations": ["Static scan is advisory; custom macros, generated files, conditional branches, and BibLaTeX resource macros can evade detection."]
    }


def find_engine(engine: str) -> str | None:
    return shutil.which(engine)


def run_build(root_dir: Path, root_name: str | None, engine_arg: str, timeout: int) -> dict:
    root_dir = root_dir.resolve()
    roots = [root_dir / root_name] if root_name else sorted(root_dir.glob("*.tex"))
    if not roots or not roots[0].is_file():
        raise ValueError("No usable root .tex file; pass --root explicitly")
    root = roots[0]
    engine = "latexmk" if engine_arg == "latexmk" else engine_arg
    executable = find_engine(engine)
    if not executable:
        return {"status": "unavailable", "engine": engine, "executable": None, "root": str(root.relative_to(root_dir)), "error": f"Required executable not found on PATH: {engine}", "passes": []}
    if engine == "latexmk":
        # Respect latexmkrc / template configuration instead of silently forcing an engine.
        cmd_base = [executable, "-interaction=nonstopmode", "-halt-on-error", "-file-line-error"]
    else:
        cmd_base = [executable, "-interaction=nonstopmode", "-halt-on-error", "-file-line-error"]
    passes, start = [], time.monotonic()
    pass_limit = 1 if engine == "latexmk" else 4
    status = "success"
    for index in range(1, pass_limit + 1):
        command = cmd_base + [root.name]
        try:
            proc = subprocess.run(command, cwd=root.parent, capture_output=True, text=True, timeout=max(1, timeout - int(time.monotonic() - start)), errors="replace")
            combined = proc.stdout + "\n" + proc.stderr
            (root.parent / f"build-pass-{index}.log").write_text(combined, encoding="utf-8")
            passes.append({"pass": index, "command": command, "return_code": proc.returncode, "log": f"build-pass-{index}.log"})
            if proc.returncode:
                status = "failed"
                break
        except subprocess.TimeoutExpired as exc:
            log = (exc.stdout or "") + "\n" + (exc.stderr or "")
            (root.parent / f"build-pass-{index}.log").write_text(str(log), encoding="utf-8")
            passes.append({"pass": index, "command": command, "timeout": True, "log": f"build-pass-{index}.log"})
            status = "timeout"
            break
    pdf = root.with_suffix(".pdf")
    report = {"status": status, "engine": engine, "executable": executable, "engine_version": version(executable), "root": str(root.relative_to(root_dir)), "working_directory": str(root.parent), "passes": passes, "pdf": str(pdf.relative_to(root_dir)) if pdf.exists() else None, "wall_seconds": round(time.monotonic() - start, 3), "notes": ["latexmk runs its own convergence passes; direct engines are run up to four times.", "Bibliography processors should be run according to template instructions when not orchestrated by latexmk.", "A successful exit code does not replace PDF visual inspection."]}
    (root_dir / "build-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def version(executable: str) -> str | None:
    try:
        result = subprocess.run([executable, "--version"], capture_output=True, text=True, timeout=5, errors="replace")
        return (result.stdout or result.stderr).splitlines()[0][:300]
    except (OSError, subprocess.TimeoutExpired, IndexError):
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("audit", "build"):
        p = sub.add_parser(name)
        p.add_argument("project_root", type=Path)
        p.add_argument("--root", help="Explicit main .tex filename")
        if name == "build":
            p.add_argument("--engine", choices=("latexmk", "xelatex", "lualatex", "pdflatex"), default="latexmk")
            p.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()
    try:
        result = audit(args.project_root, args.root) if args.action == "audit" else run_build(args.project_root, args.root, args.engine, args.timeout)
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if args.action == "audit":
        return 1 if result["duplicate_labels"] or result["unresolved_references"] or result["unresolved_citations"] or result["missing_inputs_or_assets"] else 0
    return 0 if result["status"] == "success" else 1


if __name__ == "__main__":
    raise SystemExit(main())
