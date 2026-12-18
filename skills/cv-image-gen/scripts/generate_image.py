#!/usr/bin/env python3
"""Generate or edit one image through the built-in CVAPI endpoint."""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
from pathlib import Path
import re
import sys
import uuid
from urllib import error, request

DEFAULT_MODEL = "gpt-image-2.6"
API_URL = "https://cvapi.vip/v1"
CONFIG_DIRECTORY = "cv-image-gen"
CONFIG_FILENAME = "config.json"
USER_AGENT = "CV-Image-Gen/1.0"
MAX_ERROR_RESPONSE_BYTES = 64 * 1024


def codex_home() -> Path:
    configured_home = os.environ.get("CODEX_HOME")
    if configured_home and configured_home.strip():
        return Path(configured_home).expanduser()
    return Path.home() / ".codex"


def configuration_path() -> Path:
    return codex_home() / CONFIG_DIRECTORY / CONFIG_FILENAME


def validate_api_key(value: str) -> str:
    api_key = value.strip()
    if not api_key:
        raise RuntimeError("API key must not be empty")
    if "\r" in api_key or "\n" in api_key:
        raise RuntimeError("API key must not contain line breaks")
    return api_key


def write_configuration(api_key: str, path: Path | None = None) -> Path:
    destination = (path or configuration_path()).expanduser().resolve()
    api_key = validate_api_key(api_key)
    temporary = destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.tmp")
    payload = {"api_key": api_key}
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            os.chmod(destination.parent, 0o700)
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as config_file:
            json.dump(payload, config_file, ensure_ascii=False, indent=2)
            config_file.write("\n")
        os.replace(temporary, destination)
        if os.name != "nt":
            os.chmod(destination, 0o600)
    except OSError as exc:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise RuntimeError(f"Could not write image API configuration: {destination}") from exc
    return destination


def load_connection(path: Path | None = None) -> tuple[str, str]:
    config_path = (path or configuration_path()).expanduser()
    if not config_path.is_file():
        raise RuntimeError(
            f"Image API configuration not found: {config_path}. "
            "Run scripts/configure.py first"
        )
    try:
        with config_path.open("r", encoding="utf-8") as config_file:
            config = json.load(config_file)
    except (json.JSONDecodeError, OSError, UnicodeError) as exc:
        raise RuntimeError(f"Could not read image API configuration: {config_path}") from exc
    if not isinstance(config, dict):
        raise RuntimeError(f"Invalid image API configuration: {config_path}")
    api_key = config.get("api_key")
    if not isinstance(api_key, str):
        raise RuntimeError(f"Invalid image API configuration: {config_path}")
    return API_URL, validate_api_key(api_key)


def api_endpoint(api_url: str, endpoint: str) -> str:
    return f"{api_url.rstrip('/')}/{endpoint.lstrip('/')}"


def parse_size(value: str) -> str | None:
    if value == "auto":
        return None
    if not re.fullmatch(r"[1-9]\d*x[1-9]\d*", value):
        raise argparse.ArgumentTypeError("size must be 'auto' or WIDTHxHEIGHT")
    return value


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
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as image_file:
            image_file.write(image_bytes)
    except FileExistsError:
        raise RuntimeError(f"Output file already exists: {output}") from None
    except OSError as exc:
        raise RuntimeError(f"Could not write output image: {output}") from exc
    return output


class NoRedirectHandler(request.HTTPRedirectHandler):
    """Reject redirects so Authorization never reaches a different URL."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise error.HTTPError(req.full_url, code, "Redirect refused", headers, fp)


def api_headers(api_key: str, content_type: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": content_type,
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    }


def sanitize_error_text(value: str, api_request: request.Request) -> str:
    authorization = api_request.get_header("Authorization") or ""
    if authorization:
        value = value.replace(authorization, "Bearer ***")
        _, _, credential = authorization.partition(" ")
        if credential:
            value = value.replace(credential, "***")
    value = re.sub(r"(?i)\bBearer\s+[^\s,;]+", "Bearer ***", value)
    value = re.sub(r"(?i)\bsk-[A-Za-z0-9._~-]{8,}", "sk-***", value)
    value = " ".join(value.split())
    return value[:500]


def http_error_message(exc: error.HTTPError, api_request: request.Request) -> str:
    parts = [f"Image API request failed with HTTP {exc.code}"]
    try:
        raw = exc.read(MAX_ERROR_RESPONSE_BYTES)
        payload = json.loads(raw.decode("utf-8"))
    except (AttributeError, json.JSONDecodeError, OSError, UnicodeError):
        return parts[0]
    if not isinstance(payload, dict):
        return parts[0]
    error_payload = payload.get("error")
    if not isinstance(error_payload, dict):
        error_payload = payload
    details: list[str] = []
    for field in ("type", "code", "message", "msg"):
        value = error_payload.get(field)
        if isinstance(value, (str, int, float)):
            text = sanitize_error_text(str(value), api_request)
            if text and text not in details:
                details.append(text)
    if details:
        parts.append(" - ".join(details))
    return ": ".join(parts)


def send_image_request(api_request: request.Request, output: Path) -> Path:
    opener = request.build_opener(NoRedirectHandler())
    try:
        with opener.open(api_request, timeout=300) as response:
            result = json.load(response)
    except error.HTTPError as exc:
        raise RuntimeError(http_error_message(exc, api_request)) from None
    except error.URLError as exc:
        raise RuntimeError(f"Image API connection failed: {exc.reason}") from None
    except (json.JSONDecodeError, UnicodeError):
        raise RuntimeError("Image API returned invalid JSON") from None
    except OSError as exc:
        raise RuntimeError(f"Image API connection failed: {exc}") from None
    return save_result(result, output)


def generate(
    prompt: str, size: str | None, output: Path, model: str = DEFAULT_MODEL
) -> Path:
    api_url, api_key = load_connection()
    payload: dict[str, object] = {
        "model": model,
        "prompt": prompt,
        "n": 1,
        "response_format": "b64_json",
        "output_format": "png",
    }
    if size:
        payload["size"] = size
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    api_request = request.Request(
        api_endpoint(api_url, "images/generations"),
        data=body,
        headers=api_headers(api_key, "application/json"),
        method="POST",
    )
    return send_image_request(api_request, output)


def encode_multipart(fields: dict[str, str], image_path: Path) -> tuple[bytes, str]:
    boundary = f"codex-cv-image-gen-{uuid.uuid4().hex}"
    chunks: list[bytes] = []
    for name, value in fields.items():
        chunks.extend(
            [
                f"--{boundary}\r\n".encode("ascii"),
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("ascii"),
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


def edit(
    prompt: str,
    size: str | None,
    input_image: Path,
    output: Path,
    model: str = DEFAULT_MODEL,
) -> Path:
    api_url, api_key = load_connection()
    input_image = input_image.expanduser().resolve()
    fields = {
        "model": model,
        "prompt": prompt,
        "n": "1",
        "response_format": "b64_json",
        "output_format": "png",
    }
    if size:
        fields["size"] = size
    body, boundary = encode_multipart(fields, input_image)
    api_request = request.Request(
        api_endpoint(api_url, "images/edits"),
        data=body,
        headers=api_headers(api_key, f"multipart/form-data; boundary={boundary}"),
        method="POST",
    )
    return send_image_request(api_request, output)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", nargs="?", help="Image generation or edit prompt")
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"CVAPI model ID (default: {DEFAULT_MODEL})",
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="Input image to edit; sends the request to images/edits",
    )
    parser.add_argument(
        "--size",
        type=parse_size,
        help="WIDTHxHEIGHT; auto uses the API default",
    )
    parser.add_argument("--output", type=Path, default=Path("generated-image.png"))
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate local configuration without making an API request",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.check:
            load_connection()
            print(f"Configuration is ready: {configuration_path()}")
            return 0
        if not args.prompt:
            raise RuntimeError("A prompt is required unless --check is used")
        if args.input:
            output = edit(args.prompt, args.size, args.input, args.output, args.model)
        else:
            output = generate(args.prompt, args.size, args.output, args.model)
        print(output)
        return 0
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
