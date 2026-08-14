from __future__ import annotations

import base64
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest import mock


SCRIPT = Path(__file__).with_name("generate_image.py")
SPEC = importlib.util.spec_from_file_location("generate_image", SCRIPT)
assert SPEC and SPEC.loader
generate_image = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(generate_image)


class ImageRequestTests(unittest.TestCase):
    def test_generate_keeps_generation_endpoint(self) -> None:
        with mock.patch.object(
            generate_image,
            "load_connection",
            return_value=("https://example.test/v1", "key"),
        ), mock.patch.object(
            generate_image, "send_image_request", return_value=Path("out.png")
        ) as send:
            generate_image.generate("prompt", "1024x1024", Path("out.png"))
        api_request = send.call_args.args[0]
        self.assertEqual(
            api_request.full_url,
            "https://example.test/v1/images/generations",
        )
        self.assertEqual(api_request.get_header("Content-type"), "application/json")

    def test_edit_uses_multipart_edits_endpoint(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.png"
            source.write_bytes(b"test-image-bytes")
            with mock.patch.object(
                generate_image,
                "load_connection",
                return_value=("https://example.test/v1", "key"),
            ), mock.patch.object(
                generate_image, "send_image_request", return_value=Path("out.png")
            ) as send:
                generate_image.edit(
                    "change only the title",
                    "1536x1024",
                    source,
                    Path("out.png"),
                )
        api_request = send.call_args.args[0]
        self.assertEqual(
            api_request.full_url,
            "https://example.test/v1/images/edits",
        )
        self.assertTrue(
            api_request.get_header("Content-type").startswith(
                "multipart/form-data; boundary="
            )
        )
        body = api_request.data
        for expected in (
            b'name="model"',
            b"gpt-image-2",
            b'name="prompt"',
            b"change only the title",
            b'name="size"',
            b"1536x1024",
            b'name="n"',
            b'name="image"; filename="source.png"',
            b"test-image-bytes",
        ):
            self.assertIn(expected, body)

    def test_edit_adds_v1_when_base_url_omits_it(self) -> None:
        self.assertEqual(
            generate_image.edit_endpoint("https://example.test"),
            "https://example.test/v1/images/edits",
        )

    def test_edit_does_not_duplicate_v1(self) -> None:
        self.assertEqual(
            generate_image.edit_endpoint("https://example.test/v1/"),
            "https://example.test/v1/images/edits",
        )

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
