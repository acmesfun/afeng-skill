#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


REQUIRED_FILES = [
    "SKILL.md",
    "references/business-map.md",
    "references/code-style-weighted.md",
    "references/evidence-index.md",
    "references/blind-spots.md",
    "references/validation.md",
    "references/evolution-log.md",
]

REQUIRED_CONTENT = {
    "SKILL.md": [
        "乱码检测",
        "业务影响",
        "evidence-index.md",
        "git status --short",
        "git pull --rebase --autostash",
        "git diff --check",
        "<type>: <本次提交更新概括>",
        "improvement",
        "面向用户",
        "：我是",
        "自我进化",
        "用户新增要求",
        "最终反馈",
        "阿峰",
    ],
    "references/validation.md": [
        "乱码检测",
        "业务影响",
        "Git 拉取与提交",
        "git status --short",
        "git pull --rebase --autostash",
        "git diff --check",
        "<type>: <本次提交更新概括>",
        "improvement",
        "面向用户",
        "：我是",
        "自我进化校验",
        "用户新增要求",
        "最终反馈格式",
    ],
    "references/blind-spots.md": [
        "乱码",
        "业务影响",
        "面向用户",
        "用户新增要求",
        "禁止交付状态",
    ],
    "references/evidence-index.md": [
        "证据索引",
        "扫描范围",
        "技术栈证据",
        "配置与入口候选",
        "业务文件候选",
        "风格样本候选",
        "证据缺口",
    ],
    "references/evolution-log.md": [
        "进化日志",
        "用户原话",
        "规则摘要",
        "确认状态",
        "落地文件",
        "校验结果",
        "复核点",
    ],
}

FORBIDDEN_TEXT = [
    "<project",
    "<P0",
    "<anti-pattern",
    "<languages",
    "<major",
    "<out-of-scope",
    "TODO",
    "待补充",
]

SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"]?[A-Za-z0-9_./+=-]{12,}"),
    re.compile(r"(?i)-----BEGIN (RSA |OPENSSH |EC )?PRIVATE KEY-----"),
]

MARKDOWN_LINK = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def validate_frontmatter(skill_md: Path) -> list[str]:
    errors: list[str] = []
    text = read(skill_md)
    if not text.startswith("---\n"):
        return ["SKILL.md missing YAML frontmatter"]
    end = text.find("\n---\n", 4)
    if end == -1:
        return ["SKILL.md frontmatter is not closed"]
    front = text[4:end]
    fields: dict[str, str] = {}
    for line in front.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip().strip('"')
    name = fields.get("name", "")
    desc = fields.get("description", "")
    if not NAME_RE.match(name):
        errors.append(f"Invalid skill name: {name!r}")
    if not desc:
        errors.append("description is empty")
    if len(desc) > 1024:
        errors.append("description exceeds 1024 characters")
    return errors


def validate_links(skill_dir: Path, path: Path, text: str) -> list[str]:
    errors: list[str] = []
    for match in MARKDOWN_LINK.finditer(text):
        target = match.group(1).split("#", 1)[0]
        if not target or "://" in target or target.startswith("mailto:"):
            continue
        if target.startswith("/"):
            continue
        resolved = (path.parent / target).resolve()
        try:
            resolved.relative_to(skill_dir.resolve())
        except ValueError:
            errors.append(f"{path.relative_to(skill_dir)} links outside skill: {target}")
            continue
        if not resolved.exists():
            errors.append(f"{path.relative_to(skill_dir)} has missing link: {target}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a project-specific Afeng skill.")
    parser.add_argument("skill_dir")
    args = parser.parse_args()

    skill_dir = Path(args.skill_dir).resolve()
    errors: list[str] = []
    if not skill_dir.is_dir():
        print(f"Not a directory: {skill_dir}", file=sys.stderr)
        return 2

    for relative in REQUIRED_FILES:
        path = skill_dir / relative
        if not path.is_file():
            errors.append(f"Missing required file: {relative}")

    for relative, snippets in REQUIRED_CONTENT.items():
        path = skill_dir / relative
        if not path.is_file():
            continue
        text = read(path)
        for snippet in snippets:
            if snippet not in text:
                errors.append(f"{relative} missing required content: {snippet}")

    skill_md = skill_dir / "SKILL.md"
    if skill_md.is_file():
        errors.extend(validate_frontmatter(skill_md))

    for path in skill_dir.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in {".md", ".json", ".yaml", ".yml"}:
            continue
        text = read(path)
        rel = path.relative_to(skill_dir)
        for forbidden in FORBIDDEN_TEXT:
            if forbidden in text:
                errors.append(f"{rel} contains forbidden placeholder/text: {forbidden}")
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                errors.append(f"{rel} may contain secret material")
        if path.suffix.lower() == ".md":
            errors.extend(validate_links(skill_dir, path, text))

    if errors:
        print("Validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"Project skill is valid: {skill_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
