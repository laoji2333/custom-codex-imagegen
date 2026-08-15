# custom-codex-imagegen

[English](README.md) | [简体中文](README.zh-CN.md)

一个可安装的 Codex Skill，通过 Codex 中选定的 OpenAI 兼容服务商生成和编辑位图。它固定使用 `gpt-image-2` 模型，并根据 `~/.codex/config.toml` 路由请求。

## 功能

- 通过 `POST <base_url>/images/generations` 文生图
- 通过 `POST /v1/images/edits` 编辑输入图片
- 可选透传服务商支持的尺寸和宽高比
- 当 `model_provider = "custom"` 时自动路由
- 内置 `imagegen` 工具不可用或调用失败时提供回退方案
- 从 `OPENAI_API_KEY` 或 `~/.codex/auth.json` 加载 API 密钥
- 不覆盖已有输出，并对错误信息中的凭据进行安全保护
- 仅使用 Python 标准库

## 安装

```bash
npx skills@latest add laoji2333/custom-codex-imagegen
```

如果安装程序询问要安装哪个 Skill，请选择 `image2gen`。安装后重启 Codex 或新建任务，以刷新 Skill 列表。

## 环境要求

- 支持 Skills 的 Codex
- Python 3.11 或更高版本
- 支持 `gpt-image-2` 的 OpenAI 兼容服务商
- 非空的 `base_url`
- 已在本地配置 API 密钥

`~/.codex/config.toml` 配置示例：

```toml
model_provider = "custom"

[model_providers.custom]
base_url = "https://api.example.com/v1"
```

在环境变量中设置 `OPENAI_API_KEY`。也可以让该 Skill 读取以下本地文件：

```json
{
  "OPENAI_API_KEY": "YOUR_API_KEY_HERE"
}
```

将其保存为 `~/.codex/auth.json`。切勿把 `config.toml`、`auth.json` 或真实凭据提交到此仓库。

## 使用方法

```text
$image2gen 生成一张雨夜上海的电影感照片。
```

编辑图片时，请附加或提供输入图片：

```text
$image2gen 只把主标题从“免费”改为“付费”，其他内容保持不变。
```

当 Codex 选用的服务商为 `custom` 时，该 Skill 也会参与自动路由。

尺寸与宽高比为可选参数，并会原样传给服务商：

```text
$image2gen 生成城市天际线全景图，使用 --size 2048x1152 --aspect-ratio 16:9。
```

可用值取决于所配置的服务商。省略参数时使用服务商默认值。

## 验证

运行离线测试，不会发起 API 请求：

```bash
python3 skills/image2gen/scripts/test_generate_image.py -v
```

Windows：

```powershell
py -3 skills/image2gen/scripts/test_generate_image.py -v
```

验证本地配置，不会发起 API 请求：

```bash
python3 skills/image2gen/scripts/generate_image.py --check
```

真实图片请求可能产生费用。仅在你确实需要生成或编辑图片时运行。

## 仓库结构

```text
skills/image2gen/
|-- SKILL.md
|-- agents/
|   +-- openai.yaml
+-- scripts/
    |-- generate_image.py
    +-- test_generate_image.py
```
