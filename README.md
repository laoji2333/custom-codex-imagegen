# custom-codex-imagegen

[English](README.md) | [简体中文](README.zh-CN.md)

An installable Codex Skill that generates and edits raster images through the OpenAI-compatible provider selected in Codex. It uses the fixed `gpt-image-2` model and routes requests according to `~/.codex/config.toml`.

## Features

- Text-to-image through `POST <base_url>/images/generations`
- Input-image editing through `POST /v1/images/edits`
- Optional provider-specific size and aspect-ratio pass-through
- Automatic routing when `model_provider = "custom"`
- Fallback after the built-in `imagegen` tool is unavailable or fails
- API key loading from `OPENAI_API_KEY` or `~/.codex/auth.json`
- Non-destructive output and credential-safe errors
- Python standard library only

## Install

After publishing this repository to GitHub:

```bash
npx skills@latest add laoji2333/custom-codex-imagegen
```

Select `image2gen` if the installer asks which Skill to install. Restart Codex or start a new task after installation so the Skill list is refreshed.

## Requirements

- Codex with Skills support
- Python 3.11 or newer
- An OpenAI-compatible provider that supports `gpt-image-2`
- A non-empty `base_url`
- An API key configured locally

Example `~/.codex/config.toml`:

```toml
model_provider = "custom"

[model_providers.custom]
base_url = "https://api.example.com/v1"
```

Set `OPENAI_API_KEY` in the environment. Alternatively, the Skill can read this local file:

```json
{
  "OPENAI_API_KEY": "YOUR_API_KEY_HERE"
}
```

Save it as `~/.codex/auth.json`. Never commit `config.toml`, `auth.json`, or real credentials to this repository.

## Usage

```text
$image2gen Generate a cinematic photo of Shanghai on a rainy night.
```

For editing, attach or provide an input image:

```text
$image2gen Change only the main title from "Free" to "Paid" and preserve everything else.
```

The Skill also participates in automatic routing when the selected Codex provider is `custom`.

Dimensions are optional and are passed to the provider unchanged:

```text
$image2gen Generate a panoramic city skyline with --size 2048x1152 --aspect-ratio 16:9.
```

Supported values depend on the configured provider. When omitted, the provider's defaults are used.

## Verify

Run the offline tests without making an API request:

```bash
python3 skills/image2gen/scripts/test_generate_image.py -v
```

On Windows:

```powershell
py -3 skills/image2gen/scripts/test_generate_image.py -v
```

Validate local configuration without making an API request:

```bash
python3 skills/image2gen/scripts/generate_image.py --check
```

Live image requests can be billable. Run them only when you intend to generate or edit an image.

## Repository Layout

```text
skills/image2gen/
|-- SKILL.md
|-- agents/
|   +-- openai.yaml
+-- scripts/
    |-- generate_image.py
    +-- test_generate_image.py
```
