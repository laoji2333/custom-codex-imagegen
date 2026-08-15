---
name: image2gen
description: 'Route raster image generation and editing between Codex imagegen and a configured OpenAI-compatible Image API. Use for text-to-image or input-image edit requests when backend selection is needed: prefer this skill''s fixed gpt-image-2 script when ~/.codex/config.toml selects model_provider = "custom" with a non-empty base_url, or use it as a fallback after system imagegen is unavailable or fails when a non-empty base_url exists.'
---

# Image Generation Router

Route image generation and editing by configuration. Use `scripts/generate_image.py` only on an eligible `image2gen` branch. Keep the model fixed to `gpt-image-2`.

## Routing

1. Inspect `~/.codex/config.toml` without printing it. Resolve the selected `model_provider` and its `base_url`, falling back to a top-level `base_url` only when present.
2. For a generation or edit request, use this skill first when `model_provider` equals `custom` and the resolved `base_url` is non-empty.
3. Otherwise use system `imagegen` first. If system `imagegen` is unavailable or fails, use this skill only when the resolved `base_url` is non-empty.
4. If the resolved `base_url` is missing or empty, use system `imagegen` or report that no eligible backend is available.
5. When the user explicitly invokes `$image2gen`, require a non-empty resolved `base_url`.

## Workflow

1. Apply the routing rules and stop unless the `image2gen` branch is eligible.
2. Build a complete prompt. For edits, state the exact change and every invariant that must remain unchanged.
3. If the user requests a size or aspect ratio supported by the provider, pass it through unchanged. Otherwise omit both and let the provider use its defaults.
4. Select an available Python 3.11+ launcher: `python3`, `python`, or `py -3`.
5. Run the matching command from the user's working directory.

   Generate:

   ```text
   <python> <skill-dir>/scripts/generate_image.py "<prompt>" [--size <size>] [--aspect-ratio <ratio>] --output <filename>.png
   ```

   Edit:

   ```text
   <python> <skill-dir>/scripts/generate_image.py "<prompt>" --input <source-image> [--size <size>] [--aspect-ratio <ratio>] --output <filename>.png
   ```

6. Confirm the output exists and is non-empty.
7. Show the image with an absolute Markdown image path and report its saved path.

## Configuration

- Read the selected provider's `base_url` from `~/.codex/config.toml`.
- Read `OPENAI_API_KEY` from the environment first, then `~/.codex/auth.json`.
- Send generation requests to `POST <base_url>/images/generations` as JSON.
- Send edits as `multipart/form-data` to `<base_url>/images/edits` when `base_url` ends in `/v1`; otherwise append `/v1/images/edits`.
- Pass `size` and `aspect_ratio` through only when explicitly provided; supported values are determined by the provider.
- Keep credentials out of commands, prompts, files, URLs, logs, and responses.
- Run `<python> <skill-dir>/scripts/generate_image.py --check` to validate configuration without an API request.

## Output Rules

- Generate one PNG per request.
- Choose a new filename instead of overwriting an existing file.
- Preserve all unrequested input-image content.
- Treat API calls as potentially billable and run them only for explicit image requests.
- Report sanitized failures without changing the model or endpoint.
