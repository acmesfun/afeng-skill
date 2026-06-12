#!/usr/bin/env python3
"""
Safe network updater for a single Codex skill repository.

The updater never executes commands from the remote manifest. It reads a
manifest, downloads the declared source archive, validates the source tree
checksum, backs up the current skill, merges the update, preserves local-only
personalization files, then runs lightweight validation.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple


DEFAULT_MANIFESTS = {
    "afeng": "https://skills.zhangfeng.cn/api/afeng/latest.json",
    "fengge": "https://skills.zhangfeng.cn/api/fengge/latest.json",
}

DEFAULT_TRUSTED_REPOS = {
    "afeng": "acmesfun/afeng-skill",
    "fengge": "acmesfun/fengge-skill",
}

TREE_HASH_EXCLUDES = {
    ".git",
    ".skill-updates",
    ".pytest_cache",
    "__pycache__",
}

TREE_HASH_EXCLUDE_PATTERNS = {
    "*.pyc",
    ".DS_Store",
}

PROTECTED_LOCAL_FILES = {
    "personalization.md",
    "local-rules.md",
    "references/personalization.md",
    "references/local-personalization.md",
    "references/evolution-log.md",
    "skill-version.local.json",
}

LOCAL_ONLY_DIRS = {
    ".local",
    "local",
}

TEXT_EXTENSIONS = {
    ".md",
    ".txt",
    ".yaml",
    ".yml",
}

LOCAL_BLOCK_RE = re.compile(
    rb"<!--\s*(?:SKILL|AFENG|FENGGE|LOCAL|PERSONALIZATION)-LOCAL-START\s*-->.*?"
    rb"<!--\s*(?:SKILL|AFENG|FENGGE|LOCAL|PERSONALIZATION)-LOCAL-END\s*-->",
    re.DOTALL,
)

GARBLED_RE = re.compile(
    "[\\u00c3\\u00c2\\ufffd\\u951f]|\\u00e4\\u00b8|\\u00e6|\\u00e7|\\u00e5|\\ufffd"
)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json_stdout(data: dict) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def skill_root_from_script() -> Path:
    return Path(__file__).resolve().parents[1]


def normalize_rel(path: Path) -> str:
    return path.as_posix().lstrip("./")


def is_excluded(rel: str) -> bool:
    parts = set(Path(rel).parts)
    if parts & TREE_HASH_EXCLUDES:
        return True
    name = Path(rel).name
    return any(fnmatch.fnmatch(name, pattern) for pattern in TREE_HASH_EXCLUDE_PATTERNS)


def is_local_only(rel: str) -> bool:
    first = Path(rel).parts[0] if Path(rel).parts else ""
    return first in LOCAL_ONLY_DIRS


def should_preserve_local(rel: str) -> bool:
    return rel in PROTECTED_LOCAL_FILES or is_local_only(rel)


def iter_files(root: Path) -> Iterable[Tuple[str, Path]]:
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = normalize_rel(path.relative_to(root))
        if is_excluded(rel):
            continue
        yield rel, path


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def tree_sha256(root: Path) -> str:
    digest = hashlib.sha256()
    for rel, path in iter_files(root):
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def collect_hashes(root: Path) -> Dict[str, str]:
    return {rel: file_sha256(path) for rel, path in iter_files(root)}


def read_local_version(root: Path) -> Optional[str]:
    version_file = root / "skill-version.json"
    if version_file.exists():
        try:
            value = read_json(version_file).get("version")
            if value:
                return str(value)
        except Exception:
            pass

    skill_md = root / "SKILL.md"
    if skill_md.exists():
        text = skill_md.read_text(encoding="utf-8", errors="ignore")
        match = re.search(r"当前版本[:：].*?(\d+(?:\.\d+){0,3})", text)
        if match:
            return match.group(1)
    return None


def fetch_manifest(args: argparse.Namespace) -> dict:
    if args.manifest_file:
        return read_json(Path(args.manifest_file))

    url = args.manifest_url
    with urllib.request.urlopen(url, timeout=args.timeout) as response:
        body = response.read()
    return json.loads(body.decode("utf-8"))


def github_archive_url(source: dict) -> str:
    repo = source.get("repo")
    ref = source.get("ref", "main")
    if not repo:
        raise ValueError("manifest.source.repo is required for github source")
    quoted_ref = urllib.parse.quote(str(ref), safe="/")
    return f"https://github.com/{repo}/archive/{quoted_ref}.zip"


def download_archive(manifest: dict, timeout: int) -> Tuple[bytes, str]:
    artifact = manifest.get("artifact") or {}
    source = manifest.get("source") or {}
    url = artifact.get("url")
    if not url:
        source_type = source.get("type")
        if source_type != "github":
            raise ValueError("manifest.artifact.url is required for non-github source")
        url = github_archive_url(source)

    request = urllib.request.Request(url, headers={"User-Agent": "zhangfeng-skill-updater/1.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(), url


def extract_source(archive_bytes: bytes, manifest: dict, work_dir: Path) -> Path:
    archive_path = work_dir / "source.zip"
    archive_path.write_bytes(archive_bytes)
    extract_dir = work_dir / "extract"
    extract_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(archive_path) as zf:
        zf.extractall(extract_dir)

    source = manifest.get("source") or {}
    source_path = str(source.get("path") or ".").strip("/\\")
    candidates: List[Path] = []

    if source_path in {"", "."}:
        candidates.append(extract_dir)
        candidates.extend(path for path in extract_dir.iterdir() if path.is_dir())
    else:
        candidates.append(extract_dir / source_path)
        candidates.extend(path / source_path for path in extract_dir.iterdir() if path.is_dir())

    for candidate in candidates:
        if (candidate / "SKILL.md").exists():
            return candidate

    raise ValueError(f"cannot locate skill source path {source_path!r} in archive")


def validate_manifest(manifest: dict, expected_name: str) -> List[str]:
    issues: List[str] = []
    if manifest.get("name") != expected_name:
        issues.append(f"manifest name mismatch: expected {expected_name}, got {manifest.get('name')}")
    if not manifest.get("version"):
        issues.append("manifest.version is required")
    source = manifest.get("source") or {}
    if source.get("type") != "github":
        issues.append("manifest.source.type must be github")
    if not source.get("repo"):
        issues.append("manifest.source.repo is required")
    trusted_repo = DEFAULT_TRUSTED_REPOS.get(expected_name)
    if trusted_repo and source.get("repo") != trusted_repo:
        issues.append(f"untrusted repo: expected {trusted_repo}, got {source.get('repo')}")
    return issues


def validate_checksum(
    manifest: dict,
    archive_bytes: bytes,
    source_dir: Path,
    allow_missing_checksum: bool,
) -> Tuple[bool, str, Optional[str]]:
    checksum = manifest.get("checksum") or {}
    algorithm = checksum.get("algorithm")
    expected = checksum.get("value")

    if not expected:
        if allow_missing_checksum:
            return True, "checksum-missing-allowed", None
        return False, "checksum-missing", None

    if algorithm == "source-tree-sha256":
        actual = tree_sha256(source_dir)
    elif algorithm == "sha256":
        actual = hashlib.sha256(archive_bytes).hexdigest()
    else:
        return False, f"unsupported-checksum-algorithm:{algorithm}", None

    if actual.lower() != str(expected).lower():
        return False, "checksum-mismatch", actual

    return True, "checksum-ok", actual


def plan_changes(local_root: Path, source_dir: Path) -> dict:
    local = collect_hashes(local_root)
    remote = collect_hashes(source_dir)

    added = sorted(rel for rel in remote if rel not in local)
    modified = sorted(rel for rel in remote if rel in local and remote[rel] != local[rel])
    removed = sorted(rel for rel in local if rel not in remote and not should_preserve_local(rel))
    preserved = sorted(rel for rel in local if should_preserve_local(rel))

    return {
        "added": added,
        "modified": modified,
        "localOnlyNotDeleted": removed,
        "protectedLocal": preserved,
    }


def make_backup(local_root: Path) -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup_dir = local_root / ".skill-updates" / "backups" / stamp
    backup_dir.parent.mkdir(parents=True, exist_ok=True)

    def ignore(_dir: str, names: List[str]) -> set:
        return {name for name in names if name in TREE_HASH_EXCLUDES}

    shutil.copytree(local_root, backup_dir, ignore=ignore)
    return backup_dir


def merge_local_blocks(local_path: Path, remote_bytes: bytes) -> bytes:
    if local_path.suffix.lower() not in TEXT_EXTENSIONS:
        return remote_bytes
    if not local_path.exists():
        return remote_bytes

    local_bytes = local_path.read_bytes()
    blocks = LOCAL_BLOCK_RE.findall(local_bytes)
    if not blocks:
        return remote_bytes

    merged = remote_bytes.rstrip() + b"\n"
    for block in blocks:
        if block not in remote_bytes:
            merged += b"\n" + block.rstrip() + b"\n"
    return merged


def apply_update(local_root: Path, source_dir: Path) -> dict:
    copied: List[str] = []
    preserved: List[str] = []

    for rel, source_path in iter_files(source_dir):
        target_path = local_root / rel
        if target_path.exists() and should_preserve_local(rel):
            preserved.append(rel)
            continue

        target_path.parent.mkdir(parents=True, exist_ok=True)
        content = merge_local_blocks(target_path, source_path.read_bytes())
        target_path.write_bytes(content)
        copied.append(rel)

    return {
        "copied": sorted(copied),
        "preserved": sorted(preserved),
    }


def parse_skill_frontmatter(skill_md: Path) -> Tuple[Optional[str], Optional[str]]:
    text = skill_md.read_text(encoding="utf-8", errors="ignore")
    if not text.startswith("---"):
        return None, None
    end = text.find("\n---", 3)
    if end < 0:
        return None, None
    frontmatter = text[3:end]
    name = None
    description = None
    for line in frontmatter.splitlines():
        if line.startswith("name:"):
            name = line.split(":", 1)[1].strip().strip('"')
        if line.startswith("description:"):
            description = line.split(":", 1)[1].strip().strip('"')
    return name, description


def validate_skill(root: Path, expected_name: str) -> List[str]:
    issues: List[str] = []
    skill_md = root / "SKILL.md"
    if not skill_md.exists():
        issues.append("SKILL.md is missing")
    else:
        name, description = parse_skill_frontmatter(skill_md)
        if name != expected_name:
            issues.append(f"SKILL.md name mismatch: expected {expected_name}, got {name}")
        if not description:
            issues.append("SKILL.md description is missing")

    for rel, path in iter_files(root):
        if path.suffix.lower() == ".json":
            try:
                json.loads(path.read_text(encoding="utf-8"))
            except Exception as exc:
                issues.append(f"invalid json: {rel}: {exc}")

        if path.suffix.lower() in {".md", ".txt", ".yaml", ".yml", ".json", ".py"}:
            text = path.read_text(encoding="utf-8", errors="ignore")
            if GARBLED_RE.search(text):
                issues.append(f"possible garbled text: {rel}")

    return issues


def run_optional_quick_validate(root: Path, quick_validate: Optional[str]) -> dict:
    if not quick_validate:
        return {"ran": False}
    script = Path(quick_validate)
    if not script.exists():
        return {"ran": False, "error": f"quick_validate not found: {quick_validate}"}
    completed = subprocess.run(
        [sys.executable, str(script), str(root)],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    return {
        "ran": True,
        "returnCode": completed.returncode,
        "stdout": completed.stdout.strip(),
        "stderr": completed.stderr.strip(),
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Safely update a Codex skill from its latest.json manifest.")
    parser.add_argument("--skill-dir", default=None, help="Skill root directory. Defaults to the parent of this script.")
    parser.add_argument("--manifest-url", default=None, help="Manifest URL. Defaults to skills.zhangfeng.cn for this skill.")
    parser.add_argument("--manifest-file", default=None, help="Read manifest JSON from a local file instead of network.")
    parser.add_argument("--check-only", action="store_true", help="Only check and report update status.")
    parser.add_argument("--apply", action="store_true", help="Apply the update when the remote version differs.")
    parser.add_argument("--allow-missing-checksum", action="store_true", help="Allow manual-confirmed update without checksum.")
    parser.add_argument("--delete-missing", action="store_true", help="Reserved. Missing remote files are reported but not deleted.")
    parser.add_argument("--quick-validate", default=None, help="Optional path to skill-creator quick_validate.py.")
    parser.add_argument("--timeout", type=int, default=30, help="Network timeout in seconds.")
    parser.add_argument("--print-tree-hash", default=None, help="Print source-tree-sha256 for a directory and exit.")
    return parser


def main() -> int:
    parser = build_arg_parser()
    args = parser.parse_args()

    if args.print_tree_hash:
        root = Path(args.print_tree_hash).resolve()
        write_json_stdout({
            "path": str(root),
            "algorithm": "source-tree-sha256",
            "value": tree_sha256(root),
        })
        return 0

    local_root = Path(args.skill_dir).resolve() if args.skill_dir else skill_root_from_script()
    expected_name = local_root.name
    args.manifest_url = args.manifest_url or DEFAULT_MANIFESTS.get(expected_name)
    if not args.manifest_url and not args.manifest_file:
        write_json_stdout({"ok": False, "error": f"no default manifest for {expected_name}"})
        return 2

    try:
        manifest = fetch_manifest(args)
        manifest_issues = validate_manifest(manifest, expected_name)
        if manifest_issues:
            write_json_stdout({"ok": False, "stage": "manifest", "issues": manifest_issues})
            return 2

        local_version = read_local_version(local_root)
        remote_version = str(manifest.get("version"))
        status = "up-to-date" if local_version == remote_version else "update-available"

        result = {
            "ok": True,
            "skill": expected_name,
            "localVersion": local_version,
            "remoteVersion": remote_version,
            "status": status,
            "manifest": args.manifest_file or args.manifest_url,
            "changelog": manifest.get("changelog", []),
        }

        if status == "up-to-date" and not args.apply:
            write_json_stdout(result)
            return 0

        with tempfile.TemporaryDirectory(prefix=f"{expected_name}-update-") as temp_name:
            temp_dir = Path(temp_name)
            archive_bytes, archive_url = download_archive(manifest, args.timeout)
            source_dir = extract_source(archive_bytes, manifest, temp_dir)
            checksum_ok, checksum_status, actual_checksum = validate_checksum(
                manifest,
                archive_bytes,
                source_dir,
                args.allow_missing_checksum,
            )
            result["archiveUrl"] = archive_url
            result["checksumStatus"] = checksum_status
            if actual_checksum:
                result["actualChecksum"] = actual_checksum
            result["plan"] = plan_changes(local_root, source_dir)

            source_issues = validate_skill(source_dir, expected_name)
            if source_issues:
                result.update({"ok": False, "stage": "source-validation", "issues": source_issues})
                write_json_stdout(result)
                return 2

            if not checksum_ok:
                result.update({"ok": False, "stage": "checksum", "manualConfirmationRequired": True})
                write_json_stdout(result)
                return 3

            if not args.apply:
                result["action"] = "check-only"
                write_json_stdout(result)
                return 0

            backup_dir = make_backup(local_root)
            apply_result = apply_update(local_root, source_dir)
            validation_issues = validate_skill(local_root, expected_name)
            quick_validate = run_optional_quick_validate(local_root, args.quick_validate)

            if quick_validate.get("ran") and quick_validate.get("returnCode") != 0:
                validation_issues.append("quick_validate failed")

            result.update({
                "action": "applied",
                "backupDir": str(backup_dir),
                "applyResult": apply_result,
                "validationIssues": validation_issues,
                "quickValidate": quick_validate,
                "ok": not validation_issues,
            })
            write_json_stdout(result)
            return 0 if not validation_issues else 4

    except Exception as exc:
        write_json_stdout({"ok": False, "error": str(exc), "type": exc.__class__.__name__})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
