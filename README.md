# 阿峰.skill

> 从现有代码项目里提炼业务逻辑、架构边界和代码风格，生成项目专属开发 skill。

阿峰不是通用代码规范生成器。它会优先读取项目里的真实代码、配置、数据库脚本、测试命令和已有规范，把项目当前真正执行的规则整理成一个可安装、可复用、可进化的项目专属 skill。

```bash
npx skills add https://github.com/acmesfun/afeng-skill -g -y
```

安装后重启 Codex，在任意会话中说：

```text
用阿峰分析这个项目，并生成项目专属 skill。
```

## 它解决什么

当一个项目开发久了，真正的规范往往不在 README 里，而散在代码、配置、迁移脚本、接口返回、提交记录和历史实现里。阿峰的职责是把这些隐性规则梳理出来，让后续生成的新代码继续保持项目一致。

阿峰会重点提炼：

| 维度 | 输出 |
| --- | --- |
| 业务逻辑 | 业务对象、状态流转、权限边界、数据关系、外部接口 |
| 架构边界 | 模块职责、分层调用、入口位置、跨模块依赖 |
| 风格权重 | 强制规则、主流规则、局部规则、遗留例外、噪声 |
| 验证流程 | 乱码检测、业务影响检查、最小验证命令、Git 流程 |
| 项目人格 | 生成以“项目名 + 阿峰”自称的项目专属 skill |

## 快速开始

### 1. 安装

```bash
npx skills add https://github.com/acmesfun/afeng-skill -g -y
```

### 2. 生成项目 skill

```text
用阿峰分析 C:\Projects\SmartPark，并生成智慧园区项目的专属 skill。
```

阿峰会扫描项目结构、提炼业务地图和风格权重，然后生成类似这样的目录：

```text
park-afeng/
  SKILL.md
  generation-summary.json
  references/
    business-map.md
    code-style-weighted.md
    evidence-index.md
    blind-spots.md
    validation.md
    evolution-log.md
```

### 3. 后续使用

生成后的项目 skill 会以项目名自称，例如：

```text
园区阿峰：我是园区阿峰，本次先按项目代码真源确认业务边界，再开始修改。
```

## 工作流

阿峰按五个阶段处理项目：

1. **范围确认**：确认项目根目录、输出目录、目标 skill 名称和工作区状态。
2. **项目盘点**：识别语言、框架、构建工具、运行入口、配置真源和业务模块。
3. **业务地图**：梳理业务对象、状态机、权限、数据一致性、外部系统和验证入口。
4. **风格权重**：按 P0 到 P4 区分强制规则、主流规则、局部规则、遗留例外和噪声。
5. **生成校验**：创建项目专属 skill，运行结构校验、链接校验、乱码扫描和模拟任务检查。

## 风格权重

阿峰不会把所有代码写法都提升成规范。它会先判断证据权重：

| 等级 | 含义 | 写入方式 |
| --- | --- | --- |
| P0 | 安全、架构、权限、数据一致性、构建约束 | 写入强约束 |
| P1 | 核心模块持续使用的主流写法 | 写入默认规范 |
| P2 | 只在某个模块成立的局部规则 | 写入 reference 并标注范围 |
| P3 | 历史遗留，新代码不应模仿 | 写入反模式 |
| P4 | 偶发噪声、生成物、第三方代码 | 只记录，不提升为规则 |

## 修改类任务硬门槛

阿峰生成的项目专属 skill 会要求后续修改代码时执行这些检查：

- 乱码检测
- 业务影响检查
- 现有业务不回归
- Git 先拉后交
- 提交备注使用 `<type>: <本次提交更新概括>`，类型限定为 `feat`、`fix`、`docs`、`style`、`refactor`、`chore`、`revert`、`test`、`improvement`、`build`、`ci`
- 用项目阿峰名字向用户说明改动范围、验证结果和剩余风险

## 自我进化

项目阿峰支持把用户确认过的新要求写回自身规范。

当用户说“以后都要”“记住”“加入规范”“不要再这样写”等长期要求时，项目阿峰会先总结规则草案，确认后再更新自身 `SKILL.md` 或 `references/`，并记录到 `evolution-log.md`。

## 官方版本

阿峰 1.0 本体的官方 manifest：

```text
https://skills.zhangfeng.cn/api/afeng/latest.json
```

更新规则：

- 官方版本号只由正式发布定义。
- 本地自我进化不自动递增版本号。
- 线上更新只作用于 `afeng` 本体。
- 不覆盖用户个性化要求和本地长期规则。
- 缺少 checksum 或来源不可信时进入人工确认流程。

## 自动更新

阿峰内置安全更新脚本：

```bash
python scripts/update_skill.py --check-only
python scripts/update_skill.py --apply
```

脚本会读取 `https://skills.zhangfeng.cn/api/afeng/latest.json`，下载官方仓库源码包，校验 `source-tree-sha256`，备份当前目录，再合并更新。自动应用必须通过 checksum；缺少 checksum、来源不可信或个性化规则冲突时会停止并等待人工确认。

## 仓库结构

本仓库只发布阿峰 skill，根目录就是可安装的 skill 目录。

```text
SKILL.md
README.md
WeChat.png
skill-version.json
agents/
  openai.yaml
references/
  evidence-and-blind-spots.md
  project-skill-template.md
  test-prompts.json
scripts/
  update_skill.py
  scan_project.py
  create_project_skill.py
  validate_project_skill.py
```

## 适合场景

- 接手一个缺少规范但代码量很大的项目。
- 想让 AI 后续写代码完全贴近当前项目风格。
- 想从项目代码中反推业务逻辑、分层边界和验证流程。
- 想为一个项目生成长期可进化的专属开发 skill。

## 不适合场景

- 只想生成一份通用代码规范。
- 项目代码不可访问，无法读取真实实现。
- 希望直接套用外部项目风格，而不是尊重当前项目真源。

## 关于作者

| 项目 | 信息 |
| --- | --- |
| 作者 | 张峰 |
| 个人主页 | [zhangfeng.cc](https://zhangfeng.cc) |
| 邮箱 | [hi@zhangfeng.cc](mailto:hi@zhangfeng.cc) |

微信二维码：

![WeChat](./WeChat.png)

## License

MIT License © 张峰
