# custom-codex-imagegen

[English](README.md) | [简体中文](README.zh-CN.md)

一个可安装的 Codex Skill，通过 `https://cvapi.vip/v1` 的 CVAPI 生成和编辑位图。默认使用 `gpt-image-2.6`，也支持在请求中指定 CVAPI 模型 ID。

## 功能

- 首次使用时在本地配置 API Key
- 通过 `POST https://cvapi.vip/v1/images/generations` 文生图
- 通过 `POST https://cvapi.vip/v1/images/edits` 编辑输入图片
- 可选指定模型 ID 并原样传给 API；默认模型为 `gpt-image-2.6`
- 可选传入 `size` 并原样透传；不使用写死的尺寸列表，也不发送 `aspect_ratio`
- API Key 配置独立存放在仓库和 Skill 安装目录之外，更新 Skill 不会覆盖
- API Key 隐藏输入、拒绝重定向、错误信息脱敏
- 不覆盖已有输出，仅使用 Python 标准库

## 安装和配置

### 复制给 Codex 安装（推荐）

把下面整段提示词复制到本机 Codex：

```text
请使用 $skill-installer 从以下 GitHub 地址安装 CV Image Gen：
https://github.com/laoji2333/custom-codex-imagegen/tree/main/skills/cv-image-gen

安装完成后，请找到 Skill 安装目录，并由你主动运行 scripts/configure.py --gui，等待我在弹出的本机隐藏输入窗口中填写 API Key 并关闭窗口。不要在聊天中向我索取、显示或复述 API Key，也不要把它放入命令参数。如果图形窗口无法打开，请改为调度用户可输入的交互式终端运行 scripts/configure.py 并继续等待，不要只把命令发给我。配置成功后运行 scripts/generate_image.py --check 做离线检查，并告诉我是否需要重启 Codex 或新建任务。
```

Codex 会负责安装并启动配置脚本，然后等待配置窗口关闭。用户只需要在弹出的本机密码输入窗口中填写 API Key，不需要复制或手动执行配置命令。图形界面不可用时，Codex 再使用用户可输入的交互式终端。如果两种安全输入方式都不可用，Codex 应停止配置且不得在聊天中索取 API Key。

### 使用命令行安装

```bash
npx skills@latest add laoji2333/custom-codex-imagegen
```

如果安装程序询问要安装哪个 Skill，请选择 `cv-image-gen`；它在 Codex 中显示为 **CV Image Gen**。安装后重启 Codex 或新建任务，以刷新 Skill 列表。

Codex Skill 目前没有仓库级的安装后钩子。使用上面的 Codex 安装提示词时，Codex 会在安装完成后主动启动配置脚本；如果选择纯命令行安装，则运行：

```bash
python3 <Skill安装目录>/scripts/configure.py
```

Windows：

```powershell
py -3 <Skill安装目录>\scripts\configure.py
```

脚本只会要求输入 API Key，并隐藏终端输入内容。API URL 已在 Skill 中固定为 `https://cvapi.vip/v1`。

API Key 保存在 `$CODEX_HOME/cv-image-gen/config.json`。如果没有设置 `CODEX_HOME`，则保存在 `~/.codex/cv-image-gen/config.json`。这个文件不在仓库和 Skill 安装目录内，所以更新 Skill 不会覆盖它。为了后续自动调用，API Key 会以明文保存在本机文件中；请保护好本地用户账户，不要提交或分享该文件。在 POSIX 系统上，脚本会设置仅当前用户可访问的目录和文件权限；Windows 使用用户 `.codex` 目录继承的 ACL。

API Key 变化时，重新运行 `configure.py` 即可覆盖旧配置。

## 环境要求

- 支持 Skills 的 Codex
- Python 3.11 或更高版本
- 可调用所选模型的 CVAPI Key

## 使用方法

```text
$cv-image-gen 生成一张雨夜上海的电影感照片。
```

如果要指定模型，请在请求中提供完整的 CVAPI 模型 ID。只有简称且无法确认 API ID 时，应先补充准确 ID。

```text
$cv-image-gen 使用 CVAPI 模型 ID `your-full-model-id` 生成一张雨夜上海照片。
```

编辑图片时，请附加或提供输入图片：

```text
$cv-image-gen 只把主标题从“免费”改为“付费”，其他内容保持不变。
```

默认模型为 `gpt-image-2.6`。其他已知的 Image 2.6 模型 ID 有 `gpt-image-2.6-flare` 和 `gpt-image-2.6-sunburst`。可以在请求中指定这些名称，也可以传入其他完整的 CVAPI 模型 ID，Skill 会把选中的 ID 用于生成或编辑。简称不明确时，请先提供准确 ID。`size` 是可选参数。脚本会原样透传 `宽x高`，由 API 判断是否符合当前模型限制；`auto` 会省略该字段并使用 API 默认值。例如：

```text
$cv-image-gen 生成城市天际线全景图，使用 --size 2048x1152。
```

省略时由 API 使用默认尺寸。

## 验证

运行离线测试，不会发起 API 请求：

```bash
python3 skills/cv-image-gen/scripts/test_generate_image.py -v
```

Windows：

```powershell
py -3 skills/cv-image-gen/scripts/test_generate_image.py -v
```

验证本地配置，不会发起 API 请求：

```bash
python3 <Skill安装目录>/scripts/generate_image.py --check
```

真实图片请求可能产生费用。仅在确实需要生成或编辑图片时运行。

## 仓库结构

```text
skills/cv-image-gen/
|-- SKILL.md
|-- agents/
|   +-- openai.yaml
+-- scripts/
    |-- configure.py
    |-- generate_image.py
    |-- test_configure.py
    +-- test_generate_image.py
```
