from __future__ import annotations

import argparse
import base64
from contextlib import redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from urllib import error, request


SCRIPT = Path(__file__).with_name("generate_image.py")
SPEC = importlib.util.spec_from_file_location("generate_image", SCRIPT)
assert SPEC and SPEC.loader
generate_image = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(generate_image)


class ConfigurationTests(unittest.TestCase):
    def test_configuration_path_honors_codex_home(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir, mock.patch.dict(
            os.environ, {"CODEX_HOME": temp_dir}
        ):
            self.assertEqual(
                generate_image.configuration_path(),
                Path(temp_dir) / "cv-image-gen" / "config.json",
            )

    def test_write_and_load_dedicated_configuration(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "config.json"
            generate_image.write_configuration("secret-key", config_path)
            self.assertEqual(
                generate_image.load_connection(config_path),
                ("https://cvapi.vip/v1", "secret-key"),
            )
            saved = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertEqual(saved, {"api_key": "secret-key"})

    def test_load_rejects_invalid_json_without_exposing_contents(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "config.json"
            config_path.write_text('{"api_key":"do-not-print"', encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "Could not read") as context:
                generate_image.load_connection(config_path)
            self.assertNotIn("do-not-print", str(context.exception))

    def test_configured_url_cannot_override_cvapi(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "config.json"
            config_path.write_text(
                json.dumps(
                    {"api_url": "https://override.test/v1", "api_key": "secret-key"}
                ),
                encoding="utf-8",
            )
            self.assertEqual(
                generate_image.load_connection(config_path),
                ("https://cvapi.vip/v1", "secret-key"),
            )

class ImageRequestTests(unittest.TestCase):
    def test_generate_passes_optional_size(self) -> None:
        with mock.patch.object(
            generate_image,
            "load_connection",
            return_value=(generate_image.API_URL, "key"),
        ), mock.patch.object(
            generate_image, "send_image_request", return_value=Path("out.png")
        ) as send:
            generate_image.generate("prompt", "2048x1152", Path("out.png"))
        api_request = send.call_args.args[0]
        self.assertEqual(
            api_request.full_url,
            "https://cvapi.vip/v1/images/generations",
        )
        self.assertEqual(api_request.get_header("Content-type"), "application/json")
        self.assertEqual(api_request.get_header("User-agent"), "CV-Image-Gen/1.0")
        self.assertEqual(api_request.get_header("Accept"), "application/json")
        payload = json.loads(api_request.data)
        self.assertEqual(payload["model"], "gpt-image-2.6")
        self.assertEqual(payload["size"], "2048x1152")
        self.assertEqual(payload["response_format"], "b64_json")
        self.assertEqual(payload["output_format"], "png")
        self.assertNotIn("aspect_ratio", payload)

    def test_generate_omits_unspecified_size(self) -> None:
        with mock.patch.object(
            generate_image,
            "load_connection",
            return_value=(generate_image.API_URL, "key"),
        ), mock.patch.object(
            generate_image, "send_image_request", return_value=Path("out.png")
        ) as send:
            generate_image.generate("prompt", None, Path("out.png"))
        payload = json.loads(send.call_args.args[0].data)
        self.assertNotIn("size", payload)
        self.assertEqual(payload["response_format"], "b64_json")
        self.assertEqual(payload["output_format"], "png")
        self.assertNotIn("aspect_ratio", payload)

    def test_generate_passes_requested_model_id(self) -> None:
        model = "gpt-image-2.6-flare"
        with mock.patch.object(
            generate_image,
            "load_connection",
            return_value=(generate_image.API_URL, "key"),
        ), mock.patch.object(
            generate_image, "send_image_request", return_value=Path("out.png")
        ) as send:
            generate_image.generate("prompt", None, Path("out.png"), model)
        payload = json.loads(send.call_args.args[0].data)
        self.assertEqual(payload["model"], model)

    def test_edit_uses_same_prefix_and_multipart(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.png"
            source.write_bytes(b"test-image-bytes")
            with mock.patch.object(
                generate_image,
                "load_connection",
                return_value=(generate_image.API_URL, "key"),
            ), mock.patch.object(
                generate_image, "send_image_request", return_value=Path("out.png")
            ) as send:
                generate_image.edit(
                    "change only the title",
                    "2048x1152",
                    source,
                    Path("out.png"),
                )
        api_request = send.call_args.args[0]
        self.assertEqual(
            api_request.full_url,
            "https://cvapi.vip/v1/images/edits",
        )
        self.assertTrue(
            api_request.get_header("Content-type").startswith(
                "multipart/form-data; boundary="
            )
        )
        self.assertEqual(api_request.get_header("User-agent"), "CV-Image-Gen/1.0")
        self.assertEqual(api_request.get_header("Accept"), "application/json")
        body = api_request.data
        for expected in (
            b'name="model"',
            b"gpt-image-2.6",
            b'name="prompt"',
            b"change only the title",
            b'name="size"',
            b"2048x1152",
            b'name="n"',
            b'name="response_format"',
            b"b64_json",
            b'name="output_format"',
            b"png",
            b'name="image"; filename="source.png"',
            b"test-image-bytes",
        ):
            self.assertIn(expected, body)
        self.assertNotIn(b"aspect_ratio", body)

    def test_edit_passes_requested_model_id(self) -> None:
        model = "gpt-image-2.6-sunburst"
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.png"
            source.write_bytes(b"test-image-bytes")
            with mock.patch.object(
                generate_image,
                "load_connection",
                return_value=(generate_image.API_URL, "key"),
            ), mock.patch.object(
                generate_image, "send_image_request", return_value=Path("out.png")
            ) as send:
                generate_image.edit(
                    "prompt", None, source, Path("out.png"), model
                )
        self.assertIn(model.encode("ascii"), send.call_args.args[0].data)

    def test_parser_accepts_valid_gpt_image_2_size(self) -> None:
        args = generate_image.build_parser().parse_args(
            ["prompt", "--size", "2048x1152"]
        )
        self.assertEqual(args.size, "2048x1152")

    def test_parser_accepts_model_id_and_keeps_default(self) -> None:
        default_args = generate_image.build_parser().parse_args(["prompt"])
        self.assertEqual(default_args.model, generate_image.DEFAULT_MODEL)

        model_args = generate_image.build_parser().parse_args(
            ["prompt", "--model", "gpt-image-2.6-flare"]
        )
        self.assertEqual(model_args.model, "gpt-image-2.6-flare")

    def test_main_passes_requested_model_to_generation(self) -> None:
        model = "gpt-image-2.6-flare"
        with mock.patch.object(
            generate_image.sys,
            "argv",
            ["generate_image.py", "prompt", "--model", model],
        ), mock.patch.object(
            generate_image, "generate", return_value=Path("out.png")
        ) as generate, redirect_stdout(io.StringIO()):
            self.assertEqual(generate_image.main(), 0)
        generate.assert_called_once_with(
            "prompt", None, Path("generated-image.png"), model
        )

    def test_main_passes_requested_model_to_editing(self) -> None:
        model = "gpt-image-2.6-sunburst"
        with mock.patch.object(
            generate_image.sys,
            "argv",
            [
                "generate_image.py",
                "prompt",
                "--input",
                "source.png",
                "--model",
                model,
            ],
        ), mock.patch.object(
            generate_image, "edit", return_value=Path("out.png")
        ) as edit, redirect_stdout(io.StringIO()):
            self.assertEqual(generate_image.main(), 0)
        edit.assert_called_once_with(
            "prompt",
            None,
            Path("source.png"),
            Path("generated-image.png"),
            model,
        )

    def test_size_is_not_a_fixed_allowlist(self) -> None:
        self.assertEqual(generate_image.parse_size("1024x1024"), "1024x1024")
        self.assertEqual(generate_image.parse_size("4096x1024"), "4096x1024")
        self.assertIsNone(generate_image.parse_size("auto"))

    def test_auto_size_is_omitted(self) -> None:
        args = generate_image.build_parser().parse_args(["prompt", "--size", "auto"])
        self.assertIsNone(args.size)

    def test_invalid_size_is_rejected(self) -> None:
        for invalid in ("0x1024", "1024X1024", "16:9", "wide"):
            with self.subTest(invalid=invalid), self.assertRaises(
                argparse.ArgumentTypeError
            ):
                generate_image.parse_size(invalid)

    def test_redirects_are_rejected(self) -> None:
        handler = generate_image.NoRedirectHandler()
        api_request = request.Request(
            "https://example.test/v1/images/generations",
            headers={"Authorization": "Bearer secret-key"},
        )
        with self.assertRaises(error.HTTPError) as context:
            handler.redirect_request(
                api_request,
                None,
                302,
                "Found",
                {},
                "https://redirect.test/target",
            )
        self.assertEqual(context.exception.code, 302)

    def test_http_error_includes_sanitized_api_details(self) -> None:
        api_request = request.Request(
            "https://cvapi.vip/v1/images/generations",
            headers={"Authorization": "Bearer secret-key-value"},
        )
        response = error.HTTPError(
            api_request.full_url,
            403,
            "Forbidden",
            {},
            io.BytesIO(
                json.dumps(
                    {
                        "error": {
                            "type": "permission_error",
                            "code": "ACCESS_DENIED",
                            "message": "Denied for Bearer secret-key-value",
                        }
                    }
                ).encode("utf-8")
            ),
        )
        opener = mock.Mock()
        opener.open.side_effect = response
        with mock.patch.object(request, "build_opener", return_value=opener):
            with self.assertRaises(RuntimeError) as context:
                generate_image.send_image_request(api_request, Path("out.png"))
        message = str(context.exception)
        self.assertIn("HTTP 403", message)
        self.assertIn("permission_error", message)
        self.assertIn("ACCESS_DENIED", message)
        self.assertIn("Bearer ***", message)
        self.assertNotIn("secret-key-value", message)

    def test_edit_rejects_empty_input(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "empty.png"
            source.touch()
            with self.assertRaisesRegex(RuntimeError, "Input image is empty"):
                generate_image.encode_multipart({}, source)

    def test_save_result_writes_decoded_image(self) -> None:
        payload = base64.b64encode(b"image-bytes").decode("ascii")
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "result.png"
            result = generate_image.save_result(
                {"data": [{"b64_json": payload}]},
                output,
            )
            self.assertEqual(result.read_bytes(), b"image-bytes")

    def test_save_result_does_not_overwrite(self) -> None:
        payload = base64.b64encode(b"new-image").decode("ascii")
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "existing.png"
            output.write_bytes(b"original")
            with self.assertRaisesRegex(RuntimeError, "already exists"):
                generate_image.save_result(
                    {"data": [{"b64_json": payload}]},
                    output,
                )
            self.assertEqual(output.read_bytes(), b"original")


if __name__ == "__main__":
    unittest.main()
