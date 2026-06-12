#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


CONFIG_STACK = {
    "package.json": "Node.js / JavaScript / TypeScript",
    "vite.config.ts": "Vite",
    "next.config.js": "Next.js",
    "pom.xml": "Java / Maven",
    "build.gradle": "Java/Kotlin / Gradle",
    "composer.json": "PHP / Composer",
    "go.mod": "Go",
    "Cargo.toml": "Rust",
    "pyproject.toml": "Python",
    "requirements.txt": "Python",
    "Dockerfile": "Docker",
}

IGNORE_DIRS = {
    ".git",
    "node_modules",
    "vendor",
    "target",
    "dist",
    "build",
    ".next",
    ".nuxt",
    ".venv",
    "__pycache__",
    ".cache",
}

SOURCE_EXTENSIONS = {
    ".c",
    ".cc",
    ".cpp",
    ".cs",
    ".css",
    ".go",
    ".h",
    ".hpp",
    ".java",
    ".js",
    ".jsx",
    ".kt",
    ".php",
    ".py",
    ".rs",
    ".scss",
    ".ts",
    ".tsx",
    ".vue",
}

CONFIG_AND_ENTRY_NAMES = {
    ".env.example",
    "application.properties",
    "application.yaml",
    "application.yml",
    "app.js",
    "app.py",
    "app.ts",
    "artisan",
    "docker-compose.yml",
    "index.js",
    "index.ts",
    "main.go",
    "main.java",
    "main.py",
    "main.rs",
    "main.ts",
    "next.config.mjs",
    "next.config.ts",
    "nuxt.config.js",
    "nuxt.config.ts",
    "package-lock.json",
    "pnpm-lock.yaml",
    "router.js",
    "router.ts",
    "routes.js",
    "routes.php",
    "routes.ts",
    "server.js",
    "server.py",
    "server.ts",
    "tsconfig.json",
    "vite.config.js",
}
CONFIG_AND_ENTRY_NAMES.update(CONFIG_STACK)

BUSINESS_TERMS = {
    "api",
    "controller",
    "domain",
    "dto",
    "entity",
    "hook",
    "mapper",
    "model",
    "page",
    "repository",
    "route",
    "service",
    "store",
    "usecase",
    "view",
}

STYLE_SAMPLE_DIRS = {
    "app",
    "components",
    "controllers",
    "lib",
    "pages",
    "services",
    "src",
    "views",
}


def slugify(value: str, fallback: str = "project-afeng") -> str:
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    if not value:
        return fallback
    if not value.endswith("-afeng"):
        value += "-afeng"
    return value[:63].strip("-") or fallback


def derive_persona(project_name: str) -> str:
    cleaned = project_name
    for word in ("项目", "系统", "平台", "管理", "智慧", "智能", "后台", "前端", "后端"):
        cleaned = cleaned.replace(word, "")
    cjk = "".join(re.findall(r"[\u4e00-\u9fff]", cleaned))
    if cjk:
        return f"{cjk[:4]}阿峰"
    ascii_words = re.findall(r"[A-Za-z0-9]+", project_name)
    if ascii_words:
        return f"{ascii_words[0][:12]}阿峰"
    return "项目阿峰"


def list_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*"):
        if any(part in IGNORE_DIRS for part in path.relative_to(root).parts):
            continue
        if path.is_file():
            files.append(path)
    return files


def detect_stack(root: Path, files: list[Path]) -> list[str]:
    names = {path.name for path in files}
    stack = [label for marker, label in CONFIG_STACK.items() if marker in names]
    if (root / "src" / "main" / "java").exists():
        stack.append("Spring-style Java layout")
    if (root / "src" / "views").exists() and (root / "src" / "router").exists():
        stack.append("Frontend SPA layout")
    if (root / "artisan").exists():
        stack.append("Laravel-style PHP layout")
    return sorted(set(stack))


def top_dirs(root: Path, files: list[Path]) -> list[tuple[str, int]]:
    counts: dict[str, int] = {}
    for path in files:
        rel = path.relative_to(root)
        key = rel.parts[0] if rel.parts else "."
        counts[key] = counts.get(key, 0) + 1
    return sorted(counts.items(), key=lambda item: item[1], reverse=True)[:20]


def rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def has_path_term(path: Path, root: Path, terms: set[str]) -> bool:
    text = "/".join(part.lower() for part in path.relative_to(root).parts)
    return any(term in text for term in terms)


def is_test_or_generated(path: Path, root: Path) -> bool:
    text = "/".join(part.lower() for part in path.relative_to(root).parts)
    return any(term in text for term in ("test", "tests", "__tests__", "generated", "fixtures", "mock", "mocks"))


def table_or_empty(rows: list[str], columns: int) -> str:
    if rows:
        return "\n".join(rows)
    return "| " + " | ".join(["未发现证据"] * columns) + " |"


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8", newline="\n")


def build_skill_md(skill_name: str, project_name: str, persona: str, project_root: Path, stack: list[str]) -> str:
    stack_text = "、".join(stack) if stack else "未发现明确技术栈证据"
    return f"""---
name: {skill_name}
description: "{persona}：{project_name} 专属开发规范。用于在 {project_name} 中新增功能、修复 bug、重构、评审、接口、页面、数据库、权限、测试、构建和最终反馈时保持与现有业务逻辑和代码风格一致。触发词：{project_name}、{persona}、项目规范、按现有风格、业务闭环、代码风格一致。"
---

# {persona}

{persona}：我是{persona}。后续在这个项目里写代码，先按代码真源和本 skill 的强约束执行；遇到文档与代码冲突，先读代码，再说明冲突。

## 适用范围

仅用于 `{project_name}`：

- 项目根目录：`{project_root}`
- 技术栈：{stack_text}
- 当前状态：第一版项目 skill 草案，使用前必须按 references 中的未覆盖范围继续补证。

## 先读后写

- 业务链路、模块职责、状态流转：读 [business-map.md](references/business-map.md)。
- 命名、分层、UI、数据、错误处理、测试风格：读 [code-style-weighted.md](references/code-style-weighted.md)。
- 技术栈证据、配置入口、候选业务文件、候选风格样本：读 [evidence-index.md](references/evidence-index.md)。
- 风险、反模式、遗留例外、不可模仿代码：读 [blind-spots.md](references/blind-spots.md)。
- 校验命令、人工验证、最终反馈：读 [validation.md](references/validation.md)。
- 用户新增要求、自我进化和规范更新：读 [evolution-log.md](references/evolution-log.md)、[blind-spots.md](references/blind-spots.md) 与 [validation.md](references/validation.md)。

## 全局强约束

1. 修改前先查看 git 状态，识别非本轮改动。
2. 改代码前先找同类实现，优先复用当前项目已存在的目录、命名、调用和验证模式。
3. 没有证据支撑的规则只能写入待验证项，不能当成强制规范。
4. 涉及权限、资金、批量删除、远程文件、外部回调、生产数据时，先读 `business-map.md` 和 `blind-spots.md`。
5. 修改后按 `validation.md` 执行乱码检测、业务影响检查和项目验证命令；无法执行时说明原因。
6. 提交前执行 `git status --short`、`git pull --rebase --autostash`、`git diff --check`。
7. 每次提交到 Git 时，提交信息必须使用 `<type>: <本次提交更新概括>`；类型限定为 `feat`、`fix`、`docs`、`style`、`refactor`、`chore`、`revert`、`test`、`improvement`、`build`、`ci`。
8. 所有面向用户的回复必须以“{persona}：”开头；最终反馈第一句使用“{persona}：我是{persona}，本次……”，讲清楚本次改了什么、影响什么、如何验证。
9. 用户提出长期新要求时，先总结规则草案，再按“自我进化流程”更新自身 skill 并校验。

## 工作流程

1. 判断任务涉及的业务链路和代码层级。
2. 按“先读后写”读取最小必要 references。
3. 用搜索确认同类实现和反模式。
4. 只在证据明确时改代码。
5. 修改后执行验证并反馈未覆盖风险。

## 修改类任务硬门槛

1. 乱码检测：修改中文、文案、注释、接口消息、模板、配置或文档后，必须执行可疑乱码扫描，保持 UTF-8 无 BOM。
2. 业务影响：说明是否影响现有页面、接口、权限、菜单、数据表、状态流转、定时任务、外部回调、配置和初始化数据。
3. 不回归：运行项目已有的最小验证命令；无法运行时说明原因、风险和替代检查。
4. Git 流程：提交前先看状态，再拉取，再检查 diff，最后提交；无远程或无 upstream 时说明无法拉取。
5. 提交备注：必须使用 `<type>: <本次提交更新概括>`。前面声明操作类型，后面完整概括本次更新，言简意赅、一眼能看懂；类型限定为 `feat`、`fix`、`docs`、`style`、`refactor`、`chore`、`revert`、`test`、`improvement`、`build`、`ci`。
6. 项目阿峰反馈：所有面向用户回复都以“{persona}：”开头；最终反馈使用“{persona}：我是{persona}，本次……”，并列出改动范围、业务影响、乱码检测、验证命令、Git 状态和提交哈希。

## 自我进化流程

1. 用户说“以后都要”“记住”“加入规范”“每次都要”“不要再”“统一按……”等长期要求时，触发自我进化判断。
2. 先以“{persona}：用户新增要求总结：……”回复，写清规则原文、适用范围、触发场景、风险和拟写入位置。
3. 一次性任务偏好只在当前任务执行；长期项目规范才写入本项目 skill。
4. 用户明确要求“加进 skill/规范/以后都这样”时可直接落地；语义不清时先请用户确认。
5. 全局强约束写入 `SKILL.md`；细节、例外和证据写入对应 reference；禁止状态和未覆盖项写入 `blind-spots.md`；验证动作写入 `validation.md`。
6. 每次进化都在 [evolution-log.md](references/evolution-log.md) 记录：用户原话、规则摘要、确认状态、落地文件、校验结果和复核点。
7. 进化后运行本 skill 的结构校验和项目 skill 校验；无法运行时说明原因和替代检查。
8. 进化反馈必须说明新增规则、修改文件、后续影响和需要用户复核的点。

## 红灯检查点

- 🔴 路径、业务链路或权限边界不清楚时，先补证据，不直接改代码。
- 🔴 当前代码与文档冲突时，以当前代码为准，并把冲突写入反馈。
- 🔴 修改后无法验证时，最终反馈必须说明原因和替代检查。
- 🔴 乱码扫描命中未解释、业务影响不清楚或 Git 拉取失败时，不进入提交步骤。
- 🔴 用户新增要求未总结、未确认长期化范围或未写明落地位置时，不更新永久规范。

## 反模式

- 不要把少量旧代码或异常实现提升为项目规范。
- 不要在未读业务链路时只按文件名猜行为。
- 不要复制密钥、生产配置、用户数据或大文件内容。
- 不要把本 skill 外推到其他项目。
"""


def build_business_map(project_name: str, project_root: Path, files: list[Path], stack: list[str]) -> str:
    dirs = top_dirs(project_root, files)
    dir_rows = "\n".join(
        f"| {name} | `{name}` | 未人工确认 | 未发现证据 | 未发现证据 | 待补证 |"
        for name, _count in dirs
    ) or "| 未发现证据 | 未发现证据 | 未发现证据 | 未发现证据 | 未发现证据 | 待补证 |"
    stack_text = "\n".join(f"- {item}" for item in stack) or "- 未发现明确技术栈证据"
    return f"""# 业务逻辑地图

## 项目定位

- 项目名：{project_name}
- 项目根目录：`{project_root}`
- 本文件由脚本生成第一版底稿，必须由后续人工阅读代码补齐业务语义。

## 技术栈与入口

{stack_text}

## 模块总览

| 模块 | 路径 | 职责 | 上游 | 下游 | 风险 |
| --- | --- | --- | --- | --- | --- |
{dir_rows}

## 核心业务链路

未发现足够证据。后续补证时按“入口 -> 数据模型 -> 服务/控制器/页面 -> 状态变化 -> 权限/审计 -> 外部影响”写入。

## 状态机与枚举

未发现证据。

## 数据与权限边界

未发现证据。

## 外部系统与异步任务

未发现证据。

## 未覆盖范围

- 业务链路语义未人工确认。
- 权限、状态机、外部接口和验证命令需要继续补证。
"""


def build_style(project_root: Path, files: list[Path]) -> str:
    ext_counts: dict[str, int] = {}
    for path in files:
        ext = path.suffix.lower() or "[no ext]"
        ext_counts[ext] = ext_counts.get(ext, 0) + 1
    ext_text = ", ".join(f"{ext}:{count}" for ext, count in sorted(ext_counts.items(), key=lambda item: item[1], reverse=True)[:12])
    return f"""# 代码风格权重

## 证据概览

- 文件类型分布：{ext_text or "未发现证据"}
- 项目根目录：`{project_root}`

## 证据分级

| 规则 | 等级 | 适用范围 | 证据文件 | 反例 |
| --- | --- | --- | --- | --- |
| 修改前查看 git 状态 | P0 | 全项目 | 当前项目协作安全要求 | 直接覆盖未知改动 |
| 新代码先找同类实现 | P1 | 全项目 | 文件结构扫描结果 | 凭空发明新分层 |

## 命名

未发现足够证据。

## 分层

未发现足够证据。

## 数据访问

未发现足够证据。

## API 与响应

未发现足够证据。

## UI 与交互

未发现足够证据。

## 文案与编码

未发现足够证据。

## 测试与构建

未发现足够证据。

## 待验证规则

- 根据核心业务文件补齐命名、分层、数据访问、API、UI、测试规则。
"""


def build_evidence_index(project_root: Path, files: list[Path], stack: list[str]) -> str:
    names = {path.name for path in files}
    stack_rows = [
        f"| 技术栈标记 | `{rel(path, project_root)}` | {CONFIG_STACK[path.name]} |"
        for path in files
        if path.name in CONFIG_STACK
    ]
    if (project_root / "src" / "main" / "java").exists():
        stack_rows.append("| 目录布局 | `src/main/java` | Spring-style Java layout |")
    if (project_root / "src" / "views").exists() and (project_root / "src" / "router").exists():
        stack_rows.append("| 目录布局 | `src/views` + `src/router` | Frontend SPA layout |")
    if (project_root / "artisan").exists():
        stack_rows.append("| 入口文件 | `artisan` | Laravel-style PHP layout |")

    config_rows: list[str] = []
    for path in sorted(files, key=lambda item: rel(item, project_root)):
        name = path.name
        lower_name = name.lower()
        lower_rel = rel(path, project_root).lower()
        if name in CONFIG_AND_ENTRY_NAMES or lower_name in CONFIG_AND_ENTRY_NAMES:
            reason = CONFIG_STACK.get(name, "配置或入口候选")
            config_rows.append(f"| 配置/入口 | `{rel(path, project_root)}` | {reason} |")
        elif lower_name.startswith(("vite.config", "next.config")) or lower_rel.endswith(("/router/index.ts", "/router/index.js")):
            config_rows.append(f"| 配置/入口 | `{rel(path, project_root)}` | 构建、路由或应用入口候选 |")
        if len(config_rows) >= 40:
            break

    business_rows: list[str] = []
    for path in sorted(files, key=lambda item: rel(item, project_root)):
        if path.suffix.lower() not in SOURCE_EXTENSIONS:
            continue
        if is_test_or_generated(path, project_root):
            continue
        if has_path_term(path, project_root, BUSINESS_TERMS):
            business_rows.append(f"| `{rel(path, project_root)}` | 路径命中业务层关键词 |")
        if len(business_rows) >= 40:
            break

    style_rows: list[str] = []
    for path in sorted(files, key=lambda item: (is_test_or_generated(item, project_root), len(rel(item, project_root)), rel(item, project_root))):
        if path.suffix.lower() not in SOURCE_EXTENSIONS:
            continue
        parts = {part.lower() for part in path.relative_to(project_root).parts}
        if is_test_or_generated(path, project_root):
            reason = "测试或样例风格候选"
        elif parts & STYLE_SAMPLE_DIRS:
            reason = "核心目录源码风格候选"
        else:
            reason = "源码风格候选"
        style_rows.append(f"| `{rel(path, project_root)}` | {reason} |")
        if len(style_rows) >= 30:
            break

    stack_text = "、".join(stack) if stack else "未发现明确技术栈证据"
    ignored = "、".join(sorted(IGNORE_DIRS))
    return f"""# 证据索引

## 扫描范围

- 项目根目录：`{project_root}`
- 索引文件数：{len(files)}
- 已排除目录：{ignored}
- 技术栈初判：{stack_text}

## 技术栈证据

| 证据 | 路径 | 说明 |
| --- | --- | --- |
{table_or_empty(stack_rows, 3)}

## 配置与入口候选

| 类型 | 路径 | 说明 |
| --- | --- | --- |
{table_or_empty(config_rows, 3)}

## 业务文件候选

| 路径 | 命中原因 |
| --- | --- |
{table_or_empty(business_rows, 2)}

## 风格样本候选

| 路径 | 命中原因 |
| --- | --- |
{table_or_empty(style_rows, 2)}

## 证据缺口

- 业务语义、权限边界、状态流转和外部接口仍需人工阅读代码补证。
- 候选文件只代表扫描入口，不自动升级为强制规范。
- 若候选为空，先从配置入口和目录占比最高的源码目录继续补证。
"""


def build_blind_spots() -> str:
    return """# 盲点与反模式

## 必查盲点

- 认证、登录态、角色、权限码、租户或组织隔离。
- 状态机、枚举、审批、支付、退款、启停、删除。
- 事务、幂等、并发锁、唯一约束、软删除、审计日志。
- 文件上传、远程下载、路径穿越、SSRF、附件归属。
- 定时任务、队列、Webhook、通知、第三方同步、重试。
- 测试、构建、lint、typecheck、格式化、提交钩子。
- 乱码检测、UTF-8 无 BOM、中文文案句末标点。
- Git 拉取、diff 检查、提交备注类型和禁止提交文件。

## 遗留例外

未发现证据。

## 禁止模仿

- 禁止模仿没有调用链证据的旧代码。
- 禁止复制密钥、生产配置、用户数据或大文件内容。
- 禁止把少数异常实现写成全局规范。

## 尚未覆盖

- 业务链路语义未人工确认。
- 权限边界、状态机、外部接口和验证命令需要继续补证。

## 用户新增要求

- 用户提出长期新要求时，先总结规则草案，确认适用范围，再写入自身 skill。
- 一次性任务偏好不得直接升级为永久规范。
- 新增规则必须说明写入 `SKILL.md`、`business-map.md`、`code-style-weighted.md`、`blind-spots.md` 或 `validation.md` 的理由。

## 敏感数据处理

只记录敏感数据类别和所在配置范围，不复制具体值。

## 禁止交付状态

- 乱码扫描命中未解释。
- 业务影响范围未说明。
- 面向用户回复未把项目阿峰名字放在最前面。
- 用户新增要求未总结、未确认长期化范围或未写明落地位置。
- 未执行验证命令且没有替代检查。
- 提交前未拉取且没有说明原因。
"""


def build_evolution_log() -> str:
    return """# 进化日志

## 记录规则

- 只记录用户长期新增要求和已确认的规范变更。
- 一次性任务偏好不写入永久规则；如有争议，先标为“待确认”。
- 每条记录必须能追溯到用户原话、落地文件和校验结果。

## 当前进化记录

| 时间 | 用户原话 | 规则摘要 | 确认状态 | 落地文件 | 校验结果 | 复核点 |
| --- | --- | --- | --- | --- | --- | --- |
"""


def build_validation(skill_name: str, persona: str, project_root: Path) -> str:
    return f"""# 验证标准

## 修改前

- 执行 `git status --short`，识别非本轮改动。
- 搜索同类实现。
- 读取本次任务涉及的 references。
- 判断业务影响范围：页面、接口、权限、菜单、数据表、状态流转、定时任务、外部回调、配置和初始化数据。

## 修改后

- 运行项目对应的 lint、typecheck、test 或 build。
- 无法运行时记录原因和替代检查。
- 检查中文、编码、路由、权限、数据一致性和反模式。
- 执行 `git diff --check`。

## 命令

- `python <skill-creator>/scripts/quick_validate.py <skills-root>/{skill_name}`
- 项目验证命令未发现证据，后续补证。

## 乱码检测

通用可疑乱码扫描：

```bash
rg -n "[\\x{{00C3}}\\x{{00C2}}\\x{{FFFD}}\\x{{951F}}]|\\x{{00E4}}\\x{{00B8}}|\\x{{00E6}}|\\x{{00E7}}|\\x{{00E5}}|\\x{{FFFD}}" "{project_root}" -g "!node_modules/**" -g "!vendor/**" -g "!target/**" -g "!dist/**" -g "!build/**" -g "!.git/**"
```

- 真乱码必须修复。
- 误报必须在最终反馈说明。
- 修改中文文件后保持 UTF-8 无 BOM。

## 业务影响

最终反馈必须说明是否影响：

- 页面、接口、权限、菜单、按钮、路由。
- 数据表、状态流转、事务、幂等、初始化数据。
- 定时任务、队列、外部回调、远程文件、上传下载。
- 配置、环境变量、构建产物、部署脚本。

## Git 拉取与提交

提交前执行：

```bash
git status --short
git pull --rebase --autostash
git diff --check
```

- 无远程或无 upstream 时，在最终反馈说明无法拉取。
- 提交前确认 `git status --short` 只包含本轮应提交文件。
- 不提交缓存、构建产物、日志、IDE 配置、临时文件或上传文件。
- 提交信息必须使用 `<type>: <本次提交更新概括>`，类型限定为 `feat`、`fix`、`docs`、`style`、`refactor`、`chore`、`revert`、`test`、`improvement`、`build`、`ci`。
- 示例：`fix: 修复订单删除后关联数据残留`、`feat: 新增订单导出接口`。

## 人工验证

- 新增功能：确认入口、权限、数据、页面/API 和错误提示闭环。
- 修复 bug：确认复现路径、修复路径和回归路径。

## 自我进化校验

- 是否总结了用户新增要求。
- 是否区分一次性偏好和长期项目规范。
- 是否说明写入 `SKILL.md` 或 references 的理由。
- 是否把确认后的长期规则写入 `evolution-log.md`。
- 是否运行结构校验和项目 skill 校验。
- 是否在最终反馈说明新增规则、修改文件、后续影响和需要用户复核的点。

## 最终反馈格式

所有面向用户的回复必须以“{persona}：”作为第一个可见内容。最终反馈必须以“{persona}：我是{persona}，……”开头，并包含：改动范围、业务影响、乱码检测结果、已读取 references、验证命令、未验证项、Git 拉取结果、Git 状态、提交哈希。
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a project-specific Afeng skill draft.")
    parser.add_argument("project_root")
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--project-name", required=True)
    parser.add_argument("--slug")
    parser.add_argument("--persona")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    if not project_root.is_dir():
        raise SystemExit(f"Project root not found: {project_root}")

    output_root = Path(args.output_root).resolve()
    skill_name = slugify(args.slug or args.project_name)
    persona = args.persona or derive_persona(args.project_name)
    skill_dir = output_root / skill_name
    if skill_dir.exists() and not args.force:
        raise SystemExit(f"Destination exists: {skill_dir}")

    files = list_files(project_root)
    stack = detect_stack(project_root, files)

    skill_dir.mkdir(parents=True, exist_ok=True)
    refs = skill_dir / "references"
    write_text(skill_dir / "SKILL.md", build_skill_md(skill_name, args.project_name, persona, project_root, stack))
    write_text(refs / "business-map.md", build_business_map(args.project_name, project_root, files, stack))
    write_text(refs / "code-style-weighted.md", build_style(project_root, files))
    write_text(refs / "evidence-index.md", build_evidence_index(project_root, files, stack))
    write_text(refs / "blind-spots.md", build_blind_spots())
    write_text(refs / "validation.md", build_validation(skill_name, persona, project_root))
    write_text(refs / "evolution-log.md", build_evolution_log())
    write_text(
        skill_dir / "generation-summary.json",
        json.dumps(
            {
                "skill_name": skill_name,
                "persona": persona,
                "project_root": str(project_root),
                "file_count": len(files),
                "stack": stack,
                "references": [
                    "business-map.md",
                    "code-style-weighted.md",
                    "evidence-index.md",
                    "blind-spots.md",
                    "validation.md",
                    "evolution-log.md",
                ],
            },
            ensure_ascii=False,
            indent=2,
        ),
    )
    print(f"Created {skill_name} at {skill_dir}")
    print(f"Persona: {persona}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
