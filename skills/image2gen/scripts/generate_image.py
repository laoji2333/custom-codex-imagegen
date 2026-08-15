#!/usr/bin/env python3
"""Generate or edit one image through the Codex-configured API."""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
from pathlib import Path
import sys
import tomllib
import uuid
from urllib import error, request

MODEL = "gpt-image-2"


def load_api_key() -> str:
    api_key = os.environ.get("OPENAI_API_KEY")
    if api_key:
        return api_key
    auth_path = Path.home() / ".codex" / "auth.json"
    if not auth_path.is_file():
        raise RuntimeError(
            "OPENAI_API_KEY is not set and Codex auth.json was not found"
        )
    try:
        with auth_path.open("r", encoding="utf-8") as auth_file:
            auth = json.load(auth_file)
    except (json.JSONDecodeError, OSError, UnicodeError) as exc:
        raise RuntimeError(f"Could not read Codex credentials from {auth_path}") from exc
    api_key = auth.get("OPENAI_API_KEY")
    if not isinstance(api_key, str) or not api_key:
        raise RuntimeError(f"OPENAI_API_KEY is missing from {auth_path}")
    return api_key


def load_connection() -> tuple[str, str]:
    config_path = Path.home() / ".codex" / "config.toml"
    if not config_path.is_file():
        raise RuntimeError(f"Codex config not found: {config_path}")
    with config_path.open("rb") as config_file:
        config = tomllib.load(config_file)
    provider_name = config.get("model_provider")
    providers = config.get("model_providers", {})
    provider = providers.get(provider_name, {}) if provider_name else {}
    base_url = provider.get("base_url") or config.get("base_url")
    if not isinstance(base_url, str) or not base_url.strip():
        selected = provider_name or "default"
        raise RuntimeError(
            f"No base_url found for Codex model provider '{selected}' in {config_path}"
        )
    return base_url.rstrip("/"), load_api_key()


def save_result(result: object, output: Path) -> Path:
    if not isinstance(result, dict):
        raise RuntimeError("Image API response was not a JSON object")
    data = result.get("data")
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        raise RuntimeError("Image API response did not contain data[0]")
    encoded = data[0].get("b64_json")
    if not isinstance(encoded, str) or not encoded:
        raise RuntimeError("Image API response did not contain data[0].b64_json")
    try:
        image_bytes = base64.b64decode(encoded, validate=True)
    except ValueError as exc:
        raise RuntimeError("Image API returned invalid base64 image data") from exc
    if not image_bytes:
        raise RuntimeError("Image API returned an empty image")
    output = output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with output.open("xb") as image_file:
            image_file.write(image_bytes)
    except FileExistsError:
        raise RuntimeError(f"Output file already exists: {output}") from None
    return output


def send_image_request(api_request: request.Request, output: Path) -> Path:
    try:
        with request.urlopen(api_request, timeout=300) as response:
            result = json.load(response)
    except error.HTTPError as exc:
        raise RuntimeError(f"Image API request failed with HTTP {exc.code}") from None
    except error.URLError as exc:
        raise RuntimeError(f"Image API connection failed: {exc.reason}") from None
    return save_result(result, output)


def generate(
    prompt: str,
    size: str | None,
    aspect_ratio: str | None,
    output: Path,
) -> Path:
    base_url, api_key = load_connection()
    payload: dict[str, object] = {"model": MODEL, "prompt": prompt, "n": 1}
    if size:
        payload["size"] = size
    if aspect_ratio:
        payload["aspect_ratio"] = aspect_ratio
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    api_request = request.Request(
        f"{base_url}/images/generations",
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    return send_image_request(api_request, output)


def encode_multipart(
    fields: dict[str, str], image_path: Path
) -> tuple[bytes, str]:
    boundary = f"codex-image2gen-{uuid.uuid4().hex}"
    chunks: list[bytes] = []
    for name, value in fields.items():
        chunks.extend(
            [
                f"--{boundary}\r\n".encode("ascii"),
                (
                    f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
                ).encode("ascii"),
                value.encode("utf-8"),
                b"\r\n",
            ]
        )
    try:
        image_bytes = image_path.read_bytes()
    except OSError as exc:
        raise RuntimeError(f"Could not read input image: {image_path}") from exc
    if not image_bytes:
        raise RuntimeError(f"Input image is empty: {image_path}")
    filename = image_path.name.replace('"', "")
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    chunks.extend(
        [
            f"--{boundary}\r\n".encode("ascii"),
            (
                'Content-Disposition: form-data; name="image"; '
                f'filename="{filename}"\r\n'
            ).encode("utf-8"),
            f"Content-Type: {content_type}\r\n\r\n".encode("ascii"),
            image_bytes,
            b"\r\n",
            f"--{boundary}--\r\n".encode("ascii"),
        ]
    )
    return b"".join(chunks), boundary


def edit_endpoint(base_url: str) -> str:
    base_url = base_url.rstrip("/")
    if not base_url.endswith("/v1"):
        base_url = f"{base_url}/v1"
    return f"{base_url}/images/edits"


def edit(
    prompt: str,
    size: str | None,
    aspect_ratio: str | None,
    input_image: Path,
    output: Path,
) -> Path:
    base_url, api_key = load_connection()
    input_image = input_image.expanduser().resolve()
    fields = {"model": MODEL, "prompt": prompt, "n": "1"}
    if size:
        fields["size"] = size
    if aspect_ratio:
        fields["aspect_ratio"] = aspect_ratio
    body, boundary = encode_multipart(fields, input_image)
    api_request = request.Request(
        edit_endpoint(base_url),
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    return send_image_request(api_request, output)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", nargs="?", help="Image generation or edit prompt")
    parser.add_argument(
        "--input",
        type=Path,
        help="Input image to edit; sends the request to /v1/images/edits",
    )
    parser.add_argument(
        "--size",
        help="Provider-supported image size, passed through unchanged",
    )
    parser.add_argument(
        "--aspect-ratio",
        help="Provider-supported aspect ratio, passed through unchanged",
    )
    parser.add_argument("--output", type=Path, default=Path("generated-image.png"))
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate config and credentials without making an API request",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.check:
            load_connection()
            print(f"Configuration is ready for model {MODEL}.")
            return 0
        if not args.prompt:
            raise RuntimeError("A prompt is required unless --check is used")
        if args.input:
            output = edit(
                args.prompt,
                args.size,
                args.aspect_ratio,
                args.input,
                args.output,
            )
        else:
            output = generate(
                args.prompt,
                args.size,
                args.aspect_ratio,
                args.output,
            )
        print(output)
        return 0
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
