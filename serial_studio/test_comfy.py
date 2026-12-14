"""Verify the optional local adapter without a model, network, or GPU."""

import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from serial_studio import comfy


class LocalComfyTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.model = self.root / "test.safetensors"
        self.model.write_bytes(b"fixture for verification, not checkpoint weights")
        self.config_path = self.root / "config.json"
        self.request = {
            "checkpoint_path": self.model.name,
            "checkpoint_sha256": hashlib.sha256(self.model.read_bytes()).hexdigest(),
            "model_license": "test fixture terms",
            "model_source": "https://example.com/license",
            "commercial_use": True,
            "deployment": "test fixture",
            "height": 256,
            "width": 256,
        }
        self.library = {"locations": {"pier": {"name": "Pier", "description": "Wind at night"}}}
        self.shot = {"id": "scene-1", "location": "pier"}

    def prepare(self):
        self.config_path.write_text(json.dumps(self.request), encoding="utf-8")
        return comfy.prepare(self.config_path, self.root)

    def test_licenses_and_model_hash_are_checked_before_render(self):
        self.request["commercial_use"] = False
        with self.assertRaisesRegex(ValueError, "commercial use"):
            self.prepare()
        self.request["commercial_use"] = True
        self.model.write_bytes(b"changed fixture")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.prepare()

    def test_backdrop_key_tracks_set_and_model_without_shot_drift(self):
        config = self.prepare()
        initial = comfy.backdrop_key(self.shot, {"id": "one"}, self.library, config, {})
        later = {"id": "scene-2", "location": "pier", "lighting": "sunrise", "cast": ["hero"]}
        self.assertEqual(initial, comfy.backdrop_key(later, {"id": "two"}, self.library, config, {}))
        self.library["locations"]["pier"]["description"] = "Pier after the storm"
        self.assertNotEqual(initial, comfy.backdrop_key(later, {}, self.library, config, {}))

    def test_requests_fixed_graph_and_accepts_only_expected_png(self):
        config = self.prepare()
        key = comfy.backdrop_key(self.shot, {}, self.library, config, {})
        prompt_id = "9f359c67-83c4-49d6-adf0-6ddf59aef9d8"
        history = {prompt_id: {"status": {"completed": True}, "outputs": {"7": {"images": [{
            "filename": f"{key[:20]}_00001_.png", "subfolder": "serial_studio", "type": "output",
        }]}}}}
        pending_png = io.BytesIO()
        Image.new("RGB", (256, 256)).save(pending_png, "PNG")
        replies = [json.dumps({"prompt_id": prompt_id}).encode(), json.dumps(history).encode(), pending_png.getvalue()]

        with patch("serial_studio.comfy.http.client.HTTPConnection") as transport:
            client = transport.return_value
            client.getresponse.return_value.status = 200
            client.getresponse.return_value.read.side_effect = replies
            destination = self.root / "output.png"
            comfy.render_backdrop(self.shot, {}, self.library, destination, config, {})

        self.assertEqual(pending_png.getvalue(), destination.read_bytes())
        for call in transport.call_args_list:
            self.assertEqual(("127.0.0.1", 8188), call.args)
        prompt, status, image = client.request.call_args_list
        self.assertEqual(("POST", "/prompt"), prompt.args)
        graph = json.loads(prompt.kwargs["body"])["prompt"]
        self.assertEqual({
            "CheckpointLoaderSimple", "CLIPTextEncode", "EmptyLatentImage", "KSampler", "VAEDecode", "SaveImage",
        }, {node["class_type"] for node in graph.values()})
        self.assertEqual(("GET", f"/history/{prompt_id}"), status.args)
        self.assertEqual("GET", image.args[0])
        self.assertTrue(image.args[1].startswith("/view?filename="))

    def test_redirect_cannot_change_destination_or_leave_a_file(self):
        config = self.prepare()
        destination = self.root / "output.png"
        with patch("serial_studio.comfy.http.client.HTTPConnection") as transport:
            client = transport.return_value
            client.getresponse.return_value.status = 307
            with self.assertRaisesRegex(comfy.ComfyError, "HTTP 307"):
                comfy.render_backdrop(self.shot, {}, self.library, destination, config, {})
            client.request.assert_called_once()
        self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
