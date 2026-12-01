#!/usr/bin/env python3
"""Advisory LaTeX source audit and bounded, evidence-producing build helper."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SKIP_DIRS = {".git", ".svn", "__pycache__", ".venv", "venv", "node_modules"}
LABEL_RE = re.compile(r"\\label\s*\{([^{}]+)\}")
REF_RE = re.compile(r"\\(?:[A-Za-z@]*ref|eqref|pageref)\s*\{([^{}]+)\}")
CITE_RE = re.compile(r"\\(?P<cmd>[A-Za-z@]*cite[A-Za-z@*]*)(?:\[[^\]]*\]){0,2}\s*\{([^{}]+)\}", re.I)
FILE_RE = re.compile(r"\\(?P<cmd>input|include|subfile|includegraphics)\s*(?:\[[^\]]*\])?\s*\{([^{}]+)\}")
BIB_RE = re.compile(r"\\(?:bibliography|addbibresource)\s*(?:\[[^\]]*\])?\s*\{([^{}]+)\}")
BIB_KEY_RE = re.compile(r"@\w+\s*\{\s*([^,\s]+)\s*,", re.I)
BUILD_SUFFIXES = {".aux", ".bbl", ".bcf", ".blg", ".fdb_latexmk", ".fls", ".log", ".out", ".run.xml", ".toc"}


def uncomment(text: str) -> str:
    """Drop unescaped TeX comments without altering escaped percent signs."""
    lines = []
    for line in text.splitlines():
        for i, char in enumerate(line):
            if char != "%":
                continue
            slashes = 0
            j = i - 1
            while j >= 0 and line[j] == "\\":
                slashes += 1
                j -= 1
            if slashes % 2 == 0:
                line = line[:i]
                break
        lines.append(line)
    return "\n".join(lines)


def relative(path: Path, base: Path) -> str:
    """Use a project-relative path when possible, never crash on ../ inputs."""
    try:
        return path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def resolve_root(project: Path, root_name: str | None) -> list[Path]:
    if root_name:
        candidate = Path(root_name)
        candidate = candidate.resolve() if candidate.is_absolute() else (project / candidate).resolve()
        if not candidate.is_file():
            raise ValueError(f"Root file not found: {candidate}")
        return [candidate]

    candidates = []
    for path in project.rglob("*.tex"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        candidates.append(path.resolve())
    if not candidates:
        raise ValueError("No .tex file found under project root; pass --root explicitly")
    document_roots = []
    for path in candidates:
        try:
            text = uncomment(read_text(path))
        except OSError:
            continue
        if re.search(r"\\documentclass(?:\[[^\]]*\])?\s*\{", text):
            document_roots.append(path)
    if len(document_roots) == 1:
        return document_roots
    if len(document_roots) > 1:
        raise ValueError("Multiple \\documentclass roots found: " + ", ".join(relative(p, project) for p in document_roots) + "; pass --root")
    top_level = [p for p in candidates if p.parent == project]
    if len(top_level) == 1:
        return top_level
    if len(candidates) == 1:
        return candidates
    raise ValueError("Could not identify one main .tex file; pass --root")


def resolve_reference(source: Path, value: str, kind: str) -> Path | None:
    value = value.strip()
    if not value:
        return None
    base = source.parent / value
    candidates = [base]
    if not base.suffix:
        ext = {"tex": [".tex"], "graphics": [".pdf", ".png", ".jpg", ".jpeg", ".eps", ".svg"]}.get(kind, [])
        candidates.extend(base.with_suffix(s) for s in ext)
    return next((p.resolve() for p in candidates if p.is_file()), None)


def reachable_tex(root: Path) -> list[Path]:
    seen: set[Path] = set()
    pending = [root.resolve()]
    while pending:
        current = pending.pop()
        if current in seen or not current.is_file():
            continue
        seen.add(current)
        try:
            text = uncomment(read_text(current))
        except OSError:
            continue
        for match in FILE_RE.finditer(text):
            if match.group("cmd").lower() == "includegraphics":
                continue
            target = resolve_reference(current, match.group(2), "tex")
            if target and target.suffix.lower() == ".tex":
                pending.append(target)
    return sorted(seen)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def audit(project_root: Path, root_name: str | None) -> dict:
    project = project_root.resolve()
    roots = resolve_root(project, root_name)
    tex_files = sorted({f for root in roots for f in reachable_tex(root)})
    labels: dict[str, list[str]] = {}
    refs: list[dict] = []
    cites: list[dict] = []
    missing: list[dict] = []
    referenced: set[Path] = set(tex_files)
    bib_paths: set[Path] = set()

    for path in tex_files:
        text = uncomment(read_text(path))
        src = relative(path, project)
        for key in LABEL_RE.findall(text):
            labels.setdefault(key.strip(), []).append(src)
        refs.extend({"key": key.strip(), "file": src} for key in REF_RE.findall(text))
        for match in CITE_RE.finditer(text):
            cites.extend({"key": key.strip(), "command": match.group("cmd"), "file": src} for key in match.group(2).split(","))
        for match in FILE_RE.finditer(text):
            kind = "graphics" if match.group("cmd").lower() == "includegraphics" else "tex"
            target = resolve_reference(path, match.group(2), kind)
            if target is None:
                missing.append({"path": match.group(2).strip(), "source": src, "kind": kind})
            else:
                referenced.add(target)
        for raw in BIB_RE.findall(text):
            for item in raw.split(","):
                name = item.strip()
                bib = path.parent / name
                if not bib.suffix:
                    bib = bib.with_suffix(".bib")
                bib = bib.resolve()
                if bib.is_file():
                    bib_paths.add(bib)
                    referenced.add(bib)
                else:
                    missing.append({"path": name, "source": src, "kind": "bibliography"})

    bib_keys: set[str] = set()
    for bib in bib_paths:
        bib_keys.update(BIB_KEY_RE.findall(read_text(bib)))
    defined = set(labels)
    duplicate = {key: files for key, files in labels.items() if len(files) > 1}
    unresolved_refs = [item for item in refs if item["key"] not in defined]
    unresolved_cites = [item for item in cites if item["key"] not in bib_keys and item["key"] != "*"]
    manifest = []
    for path in sorted(referenced):
        try:
            manifest.append({"path": relative(path, project), "bytes": path.stat().st_size, "sha256": sha256(path)})
        except OSError as exc:
            missing.append({"path": relative(path, project), "kind": "unreadable", "error": type(exc).__name__})
    return {
        "status": "issues_found" if duplicate or unresolved_refs or unresolved_cites or missing else "ok",
        "root_files": [relative(p, project) for p in roots],
        "tex_files": [relative(p, project) for p in tex_files],
        "bibliography_files": [relative(p, project) for p in sorted(bib_paths)],
        "counts": {"tex_files": len(tex_files), "labels": len(labels), "references": len(refs), "citations": len(cites), "tracked_sources": len(manifest)},
        "source_manifest": manifest,
        "duplicate_labels": duplicate,
        "unresolved_references": unresolved_refs,
        "unresolved_citations": unresolved_cites,
        "missing_inputs_or_assets": missing,
        "limitations": ["Static scan is advisory; dynamic macros, conditional branches, generated files, graphics paths, and custom bibliography commands may evade detection."]
    }


def decode_output(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def run_command(command: list[str], cwd: Path, seconds: int) -> dict:
    start = time.monotonic()
    try:
        proc = subprocess.run(command, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=max(1, seconds))
        return {"command": command, "return_code": proc.returncode, "stdout": proc.stdout or "", "stderr": proc.stderr or "", "wall_seconds": round(time.monotonic() - start, 3)}
    except subprocess.TimeoutExpired as exc:
        return {"command": command, "return_code": None, "timeout": True, "stdout": decode_output(exc.stdout), "stderr": decode_output(exc.stderr), "wall_seconds": round(time.monotonic() - start, 3)}
    except OSError as exc:
        return {"command": command, "return_code": None, "error": f"{type(exc).__name__}: {exc}", "wall_seconds": round(time.monotonic() - start, 3)}


def summarize_log(text: str, limit: int = 60) -> dict:
    patterns = [
        ("tex_error", re.compile(r"^!\s|^l\.\d+\s", re.I)),
        ("missing_dependency", re.compile(r"not found|file .*\.(?:sty|cls|fd|def|tex)'.*not found|cannot find.*(?:font|file)|missing.*(?:package|font)", re.I)),
        ("reference_warning", re.compile(r"undefined references?|undefined citation|citation .* undefined|There were undefined", re.I)),
        ("layout_warning", re.compile(r"Overfull|Underfull|float specifier changed", re.I)),
        ("font_warning", re.compile(r"font warning|font shape .* undefined|font .* not found", re.I)),
    ]
    lines = text.splitlines()
    found = []
    for i, line in enumerate(lines):
        for category, pattern in patterns:
            if pattern.search(line):
                snippet = lines[max(0, i - 1):min(len(lines), i + 3)]
                found.append({"category": category, "line": i + 1, "text": "\n".join(snippet)[:1200]})
                break
    return {"diagnostic_count": len(found), "diagnostics": found[:limit], "truncated": len(found) > limit}


def engine_path(engine: str) -> str | None:
    return shutil.which(engine)


def versions(path: str) -> str | None:
    result = run_command([path, "--version"], Path.cwd(), 5)
    value = (result.get("stdout", "") + result.get("stderr", "")).strip()
    return value.splitlines()[0][:300] if value else None


def root_for_build(project: Path, root_name: str | None) -> Path:
    roots = resolve_root(project, root_name)
    if len(roots) != 1:
        raise ValueError("Build requires exactly one root .tex file")
    return roots[0]


def log_pass(result: dict, root: Path, index: int, kind: str) -> dict:
    log_name = f"build-{kind}-{index:02d}.log"
    log_path = root.parent / log_name
    log_path.write_text(result.get("stdout", "") + "\n" + result.get("stderr", ""), encoding="utf-8")
    return {k: v for k, v in result.items() if k not in {"stdout", "stderr"}} | {"log": relative(log_path, root.parent)}


def run_diagnose(project_root: Path, root_name: str | None, engine: str, timeout: int) -> dict:
    project = project_root.resolve()
    root = root_for_build(project, root_name)
    exe = engine_path(engine)
    if not exe:
        return {"status": "unavailable", "engine": engine, "root": relative(root, project), "error": f"Executable not found on PATH: {engine}", "passes": []}
    flags = ["-interaction=nonstopmode", "-file-line-error"]
    command = [exe, "-f"] + flags + [root.name] if engine == "latexmk" else [exe] + flags + [root.name]
    result = run_command(command, root.parent, timeout)
    pass_record = log_pass(result, root, 1, "diagnostic")
    log_text = (result.get("stdout", "") + "\n" + result.get("stderr", ""))
    report = {"status": "timeout" if result.get("timeout") else "diagnostic_complete", "engine": engine, "engine_version": versions(exe), "root": relative(root, project), "working_directory": str(root.parent), "passes": [pass_record], **summarize_log(log_text), "notes": ["Diagnostic mode may continue after TeX errors to collect downstream evidence; never treat this pass alone as a successful build."]}
    return report


def fingerprint(root: Path) -> str:
    digest = hashlib.sha256()
    for suffix in sorted(BUILD_SUFFIXES):
        path = root.with_suffix(suffix)
        if path.is_file():
            digest.update(suffix.encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()


def bibliography_backend(root: Path) -> tuple[str, str] | None:
    bcf = root.with_suffix(".bcf")
    if bcf.is_file():
        return ("biber", root.stem)
    aux = root.with_suffix(".aux")
    if aux.is_file() and re.search(r"\\bibdata\s*\{", read_text(aux)):
        return ("bibtex", root.stem)
    return None


def run_build(project_root: Path, root_name: str | None, engine: str, timeout: int, max_passes: int) -> dict:
    project = project_root.resolve()
    root = root_for_build(project, root_name)
    exe = engine_path(engine)
    if not exe:
        return {"status": "unavailable", "engine": engine, "root": relative(root, project), "error": f"Executable not found on PATH: {engine}", "passes": []}
    start = time.monotonic()
    records = []

    def remaining() -> int:
        return max(1, timeout - int(time.monotonic() - start))

    if engine == "latexmk":
        command = [exe, "-interaction=nonstopmode", "-halt-on-error", "-file-line-error", root.name]
        result = run_command(command, root.parent, remaining())
        records.append(log_pass(result, root, 1, "build"))
        status = "timeout" if result.get("timeout") else ("failed" if result.get("return_code") != 0 else "success")
        converged = status == "success"
    else:
        records = []
        status, converged, last_fp, last_bib_input = "success", False, None, None
        for index in range(1, max_passes + 1):
            command = [exe, "-interaction=nonstopmode", "-halt-on-error", "-file-line-error", root.name]
            result = run_command(command, root.parent, remaining())
            records.append(log_pass(result, root, index, "build"))
            if result.get("timeout"):
                status = "timeout"
                break
            if result.get("return_code") != 0:
                status = "failed"
                break
            backend = bibliography_backend(root)
            if backend:
                tool, target = backend
                bib_input = root.with_suffix(".bcf") if tool == "biber" else root.with_suffix(".aux")
                bib_fp = sha256(bib_input) if bib_input.is_file() else None
                bib_exe = engine_path(tool)
                if bib_fp and bib_fp != last_bib_input and not bib_exe:
                    status = "dependency_missing"
                    records.append({"command": [tool, target], "error": f"{tool} is required by the project but was not found on PATH"})
                    break
                if bib_fp and bib_fp != last_bib_input:
                    bib_result = run_command([bib_exe, target], root.parent, remaining())
                    records.append(log_pass(bib_result, root, index, tool))
                    if bib_result.get("timeout"):
                        status = "timeout"
                        break
                    if bib_result.get("return_code") != 0:
                        status = "bibliography_failed"
                        break
                    last_bib_input = bib_fp
            current = fingerprint(root)
            if index >= 2 and current == last_fp:
                converged = True
                break
            last_fp = current
        if status == "success" and not converged:
            status = "not_converged"

    pdf = root.with_suffix(".pdf")
    report = {
        "status": status,
        "converged": converged,
        "engine": engine,
        "engine_path": exe,
        "engine_version": versions(exe),
        "root": relative(root, project),
        "working_directory": str(root.parent),
        "passes": records,
        "pdf": relative(pdf, project) if pdf.is_file() else None,
        "pdf_sha256": sha256(pdf) if pdf.is_file() and status == "success" else None,
        "wall_seconds": round(time.monotonic() - start, 3),
        "notes": ["latexmk honors the project latexmkrc and runs its configured bibliography/reference passes.", "Direct engines use the detected Biber/BibTeX backend and require stable auxiliary-file fingerprints.", "A zero exit code is not proof of visual or scientific correctness; inspect the PDF and compare factual invariants."]
    }
    report_path = project / "build-report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def write_json(result: dict, out: Path | None) -> None:
    rendered = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("audit", "diagnose", "build"):
        cmd = sub.add_parser(name)
        cmd.add_argument("project_root", type=Path)
        cmd.add_argument("--root", help="Main .tex filename or path")
        cmd.add_argument("--out", type=Path, help="Write the JSON report to this path")
        if name in {"diagnose", "build"}:
            cmd.add_argument("--engine", choices=("latexmk", "xelatex", "lualatex", "pdflatex"), default="latexmk")
            cmd.add_argument("--timeout", type=int, default=180)
        if name == "build":
            cmd.add_argument("--max-passes", type=int, default=6)
    args = parser.parse_args()
    try:
        if args.action == "audit":
            result = audit(args.project_root, args.root)
            write_json(result, args.out)
            return 1 if result["status"] != "ok" else 0
        if args.action == "diagnose":
            result = run_diagnose(args.project_root, args.root, args.engine, args.timeout)
            write_json(result, args.out)
            return 0 if result["status"] == "diagnostic_complete" else 1
        if args.max_passes < 2:
            raise ValueError("--max-passes must be at least 2 for convergence checking")
        result = run_build(args.project_root, args.root, args.engine, args.timeout, args.max_passes)
        write_json(result, args.out)
        return 0 if result["status"] == "success" else 1
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        report = {"status": "tool_error", "error_type": type(exc).__name__, "error": str(exc)}
        write_json(report, getattr(args, "out", None))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

