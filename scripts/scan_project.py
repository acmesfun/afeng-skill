#!/usr/bin/env python3
from __future__ import annotations

import argparse
import collections
import json
import os
import re
from pathlib import Path


IGNORE_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".idea",
    ".vscode",
    "node_modules",
    "vendor",
    "target",
    "dist",
    "build",
    ".next",
    ".nuxt",
    ".venv",
    "venv",
    "__pycache__",
    ".cache",
    ".turbo",
    "coverage",
    "logs",
}

TEXT_EXTS = {
    ".php",
    ".java",
    ".kt",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".vue",
    ".py",
    ".go",
    ".rs",
    ".cs",
    ".rb",
    ".swift",
    ".dart",
    ".sql",
    ".xml",
    ".yml",
    ".yaml",
    ".json",
    ".toml",
    ".ini",
    ".env",
    ".md",
    ".css",
    ".scss",
    ".less",
    ".html",
}

CONFIG_NAMES = {
    "package.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "package-lock.json",
    "pom.xml",
    "build.gradle",
    "settings.gradle",
    "composer.json",
    "go.mod",
    "Cargo.toml",
    "pyproject.toml",
    "requirements.txt",
    "Pipfile",
    "Dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "Makefile",
    "README.md",
    "README_EN.md",
    ".editorconfig",
    ".prettierrc",
    ".eslintrc",
    "eslint.config.js",
    "tsconfig.json",
    "vite.config.ts",
    "next.config.js",
}

ROUTE_PATTERNS = [
    re.compile(r"@(Get|Post|Put|Delete|Patch)?Mapping\s*\(([^)]*)\)"),
    re.compile(r"Route::(get|post|put|delete|patch|any)\s*\(([^)]*)\)"),
    re.compile(r"\b(router|app)\.(get|post|put|delete|patch|use)\s*\(([^)]*)\)"),
    re.compile(r"@(app|router)\.(get|post|put|delete|patch)\s*\(([^)]*)\)"),
    re.compile(r"@(?:GET|POST|PUT|DELETE|PATCH)\b"),
]

DECL_PATTERNS = [
    re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_][\w]*)", re.M),
    re.compile(r"^\s*def\s+([A-Za-z_][\w]*)", re.M),
    re.compile(r"^\s*(?:public|protected|private)?\s*(?:static\s+)?function\s+([A-Za-z_][\w]*)", re.M),
    re.compile(r"^\s*(?:public|private|protected)?\s*(?:static\s+)?(?:class|interface|enum)\s+([A-Za-z_][\w]*)", re.M),
    re.compile(r"^\s*(?:class|interface|enum|struct|trait)\s+([A-Za-z_][\w]*)", re.M),
]


def is_ignored(path: Path) -> bool:
    return any(part in IGNORE_DIRS for part in path.parts)


def safe_read(path: Path, max_bytes: int) -> str | None:
    try:
        if path.stat().st_size > max_bytes:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    for encoding in ("utf-8", "utf-8-sig", "gb18030", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return None


def detect_stack(configs: list[Path], root: Path) -> list[str]:
    names = {p.name for p in configs}
    stack: list[str] = []
    mapping = [
        ("package.json", "Node.js / JavaScript / TypeScript"),
        ("vite.config.ts", "Vite"),
        ("next.config.js", "Next.js"),
        ("pom.xml", "Java / Maven"),
        ("build.gradle", "Java/Kotlin / Gradle"),
        ("composer.json", "PHP / Composer"),
        ("go.mod", "Go"),
        ("Cargo.toml", "Rust"),
        ("pyproject.toml", "Python"),
        ("requirements.txt", "Python"),
        ("Dockerfile", "Docker"),
    ]
    for marker, label in mapping:
        if marker in names:
            stack.append(label)

    if (root / "src" / "main" / "java").exists():
        stack.append("Spring-style Java layout")
    if (root / "artisan").exists():
        stack.append("Laravel-style PHP layout")
    if (root / "src" / "views").exists() and (root / "src" / "router").exists():
        stack.append("Frontend SPA layout")
    return sorted(set(stack))


def quote_ratio(text: str) -> tuple[int, int]:
    single = len(re.findall(r"(?<!\\)'", text))
    double = len(re.findall(r'(?<!\\)"', text))
    return single, double


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan a project and produce an Afeng evidence report.")
    parser.add_argument("project_root", help="Project root to scan")
    parser.add_argument("--output", help="Markdown report path. Defaults to stdout.")
    parser.add_argument("--max-file-bytes", type=int, default=1_500_000)
    parser.add_argument("--max-examples", type=int, default=80)
    args = parser.parse_args()

    root = Path(args.project_root).resolve()
    if not root.exists() or not root.is_dir():
        raise SystemExit(f"Project root not found or not a directory: {root}")

    files: list[Path] = []
    dirs = collections.Counter()
    for dirpath, dirnames, filenames in os.walk(root):
        current = Path(dirpath)
        dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS]
        rel_dir = current.relative_to(root)
        if rel_dir.parts:
            dirs[rel_dir.parts[0]] += len(filenames)
        for filename in filenames:
            path = current / filename
            rel = path.relative_to(root)
            if not is_ignored(rel):
                files.append(path)

    ext_counts = collections.Counter(p.suffix.lower() or "[no ext]" for p in files)
    configs = [p for p in files if p.name in CONFIG_NAMES or p.parent.name in {"skills", ".codex"}]
    text_files = [p for p in files if p.suffix.lower() in TEXT_EXTS or p.name in CONFIG_NAMES]

    indent = collections.Counter()
    line_endings = collections.Counter()
    quote_counts = collections.Counter()
    semicolon_lines = 0
    code_lines = 0
    routes: list[str] = []
    declarations: list[str] = []
    todos: list[str] = []

    for path in text_files:
        text = safe_read(path, args.max_file_bytes)
        if text is None:
            continue
        rel = path.relative_to(root).as_posix()
        line_endings["crlf" if "\r\n" in text else "lf"] += 1
        for line in text.splitlines():
            if not line.strip():
                continue
            code_lines += 1
            if line.startswith("\t"):
                indent["tab"] += 1
            elif line.startswith("    "):
                indent["4 spaces"] += 1
            elif line.startswith("  "):
                indent["2 spaces"] += 1
            if line.rstrip().endswith(";"):
                semicolon_lines += 1
            if "TODO" in line or "FIXME" in line:
                todos.append(f"{rel}: {line.strip()[:160]}")
        single, double = quote_ratio(text)
        quote_counts["single quote"] += single
        quote_counts["double quote"] += double
        for pattern in ROUTE_PATTERNS:
            for match in pattern.finditer(text):
                routes.append(f"{rel}: {match.group(0).strip()[:160]}")
        for pattern in DECL_PATTERNS:
            for match in pattern.finditer(text):
                declarations.append(f"{rel}: {match.group(0).strip()[:160]}")

    report: list[str] = []
    report.append("# Afeng Project Scan")
    report.append("")
    report.append(f"- Project root: `{root}`")
    report.append(f"- Files scanned: {len(files)}")
    report.append(f"- Text-like files considered: {len(text_files)}")
    report.append("")
    report.append("## Detected Stack")
    stack = detect_stack(configs, root)
    report.extend(f"- {item}" for item in stack) if stack else report.append("- Unknown, inspect manually.")
    report.append("")
    report.append("## File Types")
    for ext, count in ext_counts.most_common(30):
        report.append(f"- `{ext}`: {count}")
    report.append("")
    report.append("## Top Directories")
    for directory, count in dirs.most_common(30):
        report.append(f"- `{directory}`: {count} direct files")
    report.append("")
    report.append("## Config And Norm Sources")
    for path in sorted(configs)[:120]:
        report.append(f"- `{path.relative_to(root).as_posix()}`")
    report.append("")
    report.append("## Style Signals")
    report.append(f"- Indentation: {dict(indent.most_common())}")
    report.append(f"- Line endings by file: {dict(line_endings.most_common())}")
    report.append(f"- Quote marks observed: {dict(quote_counts.most_common())}")
    if code_lines:
        report.append(f"- Semicolon-ending nonblank lines: {semicolon_lines}/{code_lines}")
    report.append("")
    report.append("## Route / API Signals")
    for item in routes[: args.max_examples]:
        report.append(f"- `{item}`")
    if len(routes) > args.max_examples:
        report.append(f"- ... {len(routes) - args.max_examples} more")
    report.append("")
    report.append("## Declaration Signals")
    for item in declarations[: args.max_examples]:
        report.append(f"- `{item}`")
    if len(declarations) > args.max_examples:
        report.append(f"- ... {len(declarations) - args.max_examples} more")
    report.append("")
    report.append("## TODO / FIXME")
    for item in todos[: args.max_examples]:
        report.append(f"- `{item}`")
    if len(todos) > args.max_examples:
        report.append(f"- ... {len(todos) - args.max_examples} more")
    report.append("")
    report.append("## Raw Summary JSON")
    summary = {
        "root": str(root),
        "file_count": len(files),
        "text_file_count": len(text_files),
        "extensions": dict(ext_counts.most_common(50)),
        "stack": stack,
        "indent": dict(indent.most_common()),
        "line_endings": dict(line_endings.most_common()),
        "quote_counts": dict(quote_counts.most_common()),
        "route_count": len(routes),
        "declaration_count": len(declarations),
        "todo_count": len(todos),
    }
    report.append("```json")
    report.append(json.dumps(summary, ensure_ascii=False, indent=2))
    report.append("```")

    output = "\n".join(report) + "\n"
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8", newline="\n")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
