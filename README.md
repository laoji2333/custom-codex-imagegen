# custom-codex-imagegen

[English](README.md) | [简体中文](README.zh-CN.md)

An installable Codex Skill that generates and edits raster images through CVAPI at `https://cvapi.vip/v1`. It defaults to `gpt-image-2.6` and accepts an explicitly selected CVAPI model ID.

## Features

- One-time local setup for an API key
- Text-to-image through `POST https://cvapi.vip/v1/images/generations`
- Input-image editing through `POST https://cvapi.vip/v1/images/edits`
- Optional model ID, passed to the API unchanged; the default is `gpt-image-2.6`
- Optional `size`, passed through without a hardcoded allowlist; no unofficial `aspect_ratio` field
- Dedicated API-key configuration outside both the repository and the installed Skill directory
- Hidden API-key input, redirect rejection, and sanitized errors
- Non-destructive output and Python standard library only

## Install and configure

### Paste into Codex (recommended)

Paste this entire prompt into a local Codex session:

```text
Use $skill-installer to install CV Image Gen from this GitHub URL:
https://github.com/laoji2333/custom-codex-imagegen/tree/main/skills/cv-image-gen

After installation, locate the installed Skill and launch scripts/configure.py --gui yourself. Wait while I enter the API key into the local hidden-input dialog and close it. Never ask for, display, or repeat the API key in chat, and never put it in command arguments. If the graphical dialog cannot open, launch scripts/configure.py in a user-controlled interactive terminal and keep waiting instead of merely giving me a command. After configuration succeeds, run scripts/generate_image.py --check offline and tell me whether Codex must be restarted or a new task is needed.
```

Codex handles both installation and launching the configuration script, then waits for the local dialog to close. The user only enters the API key in that password dialog; they do not copy or run a configuration command. Codex falls back to a user-controlled interactive terminal when a graphical dialog is unavailable. If neither secure input method is available, Codex must stop without asking for the API key in chat.

### Install from the command line

```bash
npx skills@latest add laoji2333/custom-codex-imagegen
```

Select `cv-image-gen` if the installer asks which Skill to install. It is displayed as **CV Image Gen** in Codex. Restart Codex or start a new task after installation so the Skill list is refreshed.

Codex Skills do not currently expose a repository-level post-install hook. When you use the Codex installation prompt above, Codex launches the configuration script after installation. For a command-line-only installation, run:

```bash
python3 <installed-skill-dir>/scripts/configure.py
```

Windows:

```powershell
py -3 <installed-skill-dir>\scripts\configure.py
```

The script asks only for the API key, using hidden terminal input. The API URL is built into the Skill as `https://cvapi.vip/v1`.

It saves only the API key to `$CODEX_HOME/cv-image-gen/config.json`. If `CODEX_HOME` is unset, it uses `~/.codex/cv-image-gen/config.json`. This file is outside the repository and installed Skill directory, so Skill updates do not overwrite it. It contains the API key in plaintext for unattended calls; protect your local user account and never commit or share this file. On POSIX systems the script applies user-only directory/file modes, while Windows uses the ACL inherited from the user's `.codex` directory.

Re-run `configure.py` whenever the key changes.

## Requirements

- Codex with Skills support
- Python 3.11 or newer
- A CVAPI key with access to the selected model

## Usage

```text
$cv-image-gen Generate a cinematic photo of Shanghai on a rainy night.
```

To select a model, include its complete CVAPI model ID in the request. If you only have a short alias and its API ID is unclear, provide the exact ID before generation.

```text
$cv-image-gen Generate a rainy-night Shanghai photo using CVAPI model ID `your-full-model-id`.
```

For editing, attach or provide an input image:

```text
$cv-image-gen Change only the main title from "Free" to "Paid" and preserve everything else.
```

The model defaults to `gpt-image-2.6`. Other recognized Image 2.6 IDs are `gpt-image-2.6-flare` and `gpt-image-2.6-sunburst`. You can name one in the request, or specify another complete CVAPI model ID. The selected ID is passed to CVAPI for generation or editing. If an alias is unclear, provide its exact ID. `size` is optional. The script passes `WIDTHxHEIGHT` through unchanged and lets the API validate model-specific limits. `auto` omits the field and uses the API default. For example:

```text
$cv-image-gen Generate a panoramic city skyline with --size 2048x1152.
```

When omitted, the API chooses its default size.

## Verify

Run the offline tests without making an API request:

```bash
python3 skills/cv-image-gen/scripts/test_generate_image.py -v
```

On Windows:

```powershell
py -3 skills/cv-image-gen/scripts/test_generate_image.py -v
```

Validate local configuration without making an API request:

```bash
python3 <installed-skill-dir>/scripts/generate_image.py --check
```

Live image requests can be billable. Run them only when you intend to generate or edit an image.

## Repository layout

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
