---
name: cv-image-gen
description: '通过 CVAPI 调用固定的 gpt-image-2 模型进行文生图和输入图片编辑。适用于用户明确提到 CVAPI、CV Image Gen、CVAPI 生图 Skill、CVAPI 生图或修图，或显式调用 $cv-image-gen 的请求。不要用于未指定 CVAPI 或本 Skill 的普通生图、修图请求。'
---

# CV Image Gen

Generate or edit one image through `https://cvapi.vip/v1`. Keep the model fixed to `gpt-image-2`.

## Workflow

1. Select an available Python 3.11+ launcher: `python3`, `python`, or `py -3`.
2. Run `<python> <skill-dir>/scripts/generate_image.py --check` before the first request in a task.
3. If configuration is missing, launch `<python> <skill-dir>/scripts/configure.py --gui` yourself and wait for the process. Tell the user to enter the API key only in the hidden local dialog opened by the script. Never ask for the key in chat, pass it in command arguments, or echo it through tool output.
4. If the graphical dialog cannot open, launch `<python> <skill-dir>/scripts/configure.py` in a user-visible interactive terminal or PTY and wait while the user enters the key into its hidden prompt. Do not merely paste a configuration command for the user. If neither secure input method is available, explain that configuration requires a local interactive Codex surface and stop without requesting the key.
5. After the configuration process exits successfully, run `generate_image.py --check` again. Continue only when the offline check passes.
6. Build a complete prompt. For edits, state the exact change and every invariant that must remain unchanged.
7. If the user requests a `gpt-image-2` pixel size, pass it unchanged with `--size`. Let the API validate model-specific limits. Do not synthesize or send an `aspect_ratio` field. Omit `--size`, or use `--size auto`, to use the API default.
8. Run the matching command from the user's working directory.

   Generate:

   ```text
   <python> <skill-dir>/scripts/generate_image.py "<prompt>" [--size <width>x<height>] --output <filename>.png
   ```

   Edit:

   ```text
   <python> <skill-dir>/scripts/generate_image.py "<prompt>" --input <source-image> [--size <width>x<height>] --output <filename>.png
   ```

9. Confirm the output exists and is non-empty.
10. Show the image with an absolute Markdown image path and report its saved path.

## Configuration

- Codex launches `scripts/configure.py --gui` and waits for the local hidden-input dialog to close. A user-visible interactive terminal is the fallback when the graphical dialog is unavailable.
- Store only the API key in `$CODEX_HOME/cv-image-gen/config.json`; when `CODEX_HOME` is unset, use `~/.codex/cv-image-gen/config.json`.
- Keep the API prefix fixed at `https://cvapi.vip/v1`. Send requests to `https://cvapi.vip/v1/images/generations` or `https://cvapi.vip/v1/images/edits`.
- Reject redirects so the Authorization header is never forwarded to another URL.
- Never print, quote, log, or include the API key in commands, prompts, or responses.

## Output Rules

- Generate one PNG per request.
- Choose a new filename instead of overwriting an existing file.
- Preserve all unrequested input-image content.
- Treat API calls as potentially billable and run them only for explicit image requests.
- Report sanitized failures without changing the model or endpoint.
