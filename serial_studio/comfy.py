"""Use a locally reviewed ComfyUI checkpoint to render reusable 2D backgrounds."""

import hashlib
import http.client
import io
import json
from pathlib import Path
import re
import tempfile
import time
from urllib.parse import urlencode, urlsplit

from PIL import Image


_DEFAULTS = {
    "port": 8188,
    "width": 768,
    "height": 448,
    "steps": 20,
    "cfg": 7.0,
    "timeout_s": 900,
    "seed": 0,
}
_REQUIRED = {
    "checkpoint_path", "checkpoint_sha256", "model_license", "model_source",
    "commercial_use", "deployment",
}
_STYLE = "painted cinematic graphic-novel environment, composition for foreground actors, empty set"
_NEGATIVE = "people, characters, faces, crowds, signage, lettering, watermarks, logos"
_ADAPTER_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
_MAX_JSON = 2 * 1024 * 1024
_MAX_PNG = 24 * 1024 * 1024


class ComfyError(RuntimeError):
    """The local ComfyUI job could not create the requested backdrop."""


def _file_identity(path):
    info = path.stat()
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def prepare(config_path, project_dir):
    """Validate the reviewed model manifest and verify the checkpoint bytes once."""
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    if not isinstance(config, dict) or not _REQUIRED <= config.keys() or config.keys() - (_REQUIRED | _DEFAULTS.keys()):
        raise ValueError("Invalid ComfyUI configuration fields")
    config = _DEFAULTS | config
    for field in ("checkpoint_path", "checkpoint_sha256", "model_license", "model_source", "deployment"):
        value = config[field]
        if not isinstance(value, str) or not value.strip() or len(value) > 1024:
            raise ValueError(f"ComfyUI {field} must be non-empty text")
        config[field] = value.strip()
    source = urlsplit(config["model_source"])
    if source.scheme != "https" or not source.hostname or source.username or source.password or source.query:
        raise ValueError("ComfyUI model_source must be an HTTPS evidence URL without credentials or query parameters")
    if config["commercial_use"] is not True:
        raise ValueError("ComfyUI commercial use must be verified in the model manifest")

    for field, minimum, maximum in (
        ("port", 1, 65535), ("width", 256, 1536), ("height", 256, 1536),
        ("steps", 1, 100), ("timeout_s", 1, 7200), ("seed", 0, 2**32 - 1),
    ):
        value = config[field]
        if type(value) is not int or not minimum <= value <= maximum:
            raise ValueError(f"ComfyUI {field} must be an integer between {minimum} and {maximum}")
    if config["width"] % 8 or config["height"] % 8:
        raise ValueError("ComfyUI dimensions must be divisible by eight")
    cfg = config["cfg"]
    if type(cfg) not in (int, float) or not 1 <= cfg <= 30:
        raise ValueError("ComfyUI cfg must be a number from 1 to 30")
    config["cfg"] = float(cfg)

    expected = config["checkpoint_sha256"].lower()
    model = (Path(project_dir) / config["checkpoint_path"]).resolve()
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("ComfyUI checkpoint_sha256 must contain 64 hexadecimal characters")
    if not model.is_file() or model.suffix != ".safetensors" or model.stat().st_size == 0 or "\\" in model.name:
        raise ValueError("ComfyUI checkpoint_path must identify a local non-empty .safetensors file")
    identity = _file_identity(model)
    with model.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected or _file_identity(model) != identity:
        raise ValueError("ComfyUI checkpoint does not match the reviewed SHA-256")
    config.update(checkpoint_path=str(model), checkpoint_sha256=expected, checkpoint_identity=identity)
    return config


def _backdrop_prompt(shot, library):
    location = library["locations"][shot["location"]]
    description = location.get("backdrop_prompt", location["description"])
    if not isinstance(description, str) or not description.strip() or len(description) > 4000:
        raise ValueError("ComfyUI backdrop description must be non-empty text of at most 4000 characters")
    return f"{location['name']}, {description.strip()}, {_STYLE}"


def backdrop_key(shot, episode, library, config, settings):
    """Keep the backdrop stable across shots and episodes that share a set."""
    payload = {
        "adapter_sha256": _ADAPTER_SHA256,
        "location": shot["location"],
        "prompt": _backdrop_prompt(shot, library),
        "negative_prompt": _NEGATIVE,
        "config": {field: config[field] for field in (
            "deployment", "checkpoint_sha256", "model_license", "model_source", "width", "height",
            "steps", "cfg", "seed",
        )},
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _graph(shot, library, config, key):
    prompt = _backdrop_prompt(shot, library)
    seed_material = json.dumps([config["seed"], shot["location"], prompt]).encode()
    seed = int(hashlib.sha256(seed_material).hexdigest()[:8], 16)
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {
            "ckpt_name": Path(config["checkpoint_path"]).name,
        }},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["1", 1]}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": _NEGATIVE, "clip": ["1", 1]}},
        "4": {"class_type": "EmptyLatentImage", "inputs": {
            "width": config["width"], "height": config["height"], "batch_size": 1,
        }},
        "5": {"class_type": "KSampler", "inputs": {
            "model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["4", 0],
            "seed": seed, "steps": config["steps"], "cfg": config["cfg"],
            "sampler_name": "euler", "scheduler": "normal", "denoise": 1.0,
        }},
        "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
        "7": {"class_type": "SaveImage", "inputs": {"images": ["6", 0], "filename_prefix": f"serial_studio/{key[:20]}"}},
    }


def _call(config, path, deadline, *, payload=None, image=False):
    timeout = min(30, deadline - time.monotonic())
    if timeout <= 0:
        raise ComfyError("Timed out waiting for the local ComfyUI backdrop")
    # A direct connection to a literal loopback address bypasses proxy variables and redirects.
    connection = http.client.HTTPConnection("127.0.0.1", config["port"], timeout=timeout)
    try:
        if payload is None:
            connection.request("GET", path)
        else:
            body = json.dumps(payload).encode()
            connection.request("POST", path, body=body, headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise ComfyError(f"Local ComfyUI returned HTTP {response.status} for {path.split('?')[0]}")
        limit = _MAX_PNG if image else _MAX_JSON
        content = response.read(limit + 1)
        if len(content) > limit:
            raise ComfyError("Local ComfyUI response exceeded the size limit")
        if image:
            return content
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            raise ComfyError("Local ComfyUI returned unexpected JSON")
        return parsed
    except (OSError, http.client.HTTPException, ValueError) as error:
        raise ComfyError(f"Local ComfyUI request failed for {path.split('?')[0]}: {error}") from error
    finally:
        connection.close()


def _wait_for_image(config, prompt_id, key, deadline):
    while True:
        history = _call(config, f"/history/{prompt_id}", deadline).get(prompt_id, {})
        try:
            status = history.get("status", {})
            if status.get("status_str") == "error":
                raise ComfyError(f"Local ComfyUI prompt {prompt_id} failed. Inspect the local server log.")
            if status.get("completed"):
                selected, = history["outputs"]["7"]["images"]
                subfolder, filename = selected["subfolder"], selected["filename"]
                if selected["type"] != "output" or subfolder != "serial_studio" or not re.fullmatch(
                    rf"{key[:20]}_[0-9]+_\.png", filename,
                ):
                    raise ComfyError("Local ComfyUI returned an unexpected image path")
                query = urlencode({"filename": filename, "subfolder": subfolder, "type": "output"})
                return _call(config, f"/view?{query}", deadline, image=True)
        except (AttributeError, KeyError, TypeError, ValueError) as error:
            raise ComfyError("Local ComfyUI returned malformed render history") from error
        time.sleep(max(0, min(1, deadline - time.monotonic())))


def render_backdrop(shot, episode, library, destination_png, config, settings):
    """Render a set illustration and replace the destination only after PNG validation."""
    try:
        if _file_identity(Path(config["checkpoint_path"])) != config["checkpoint_identity"]:
            raise ComfyError("ComfyUI checkpoint changed since verification")
    except OSError as error:
        raise ComfyError("ComfyUI checkpoint disappeared since verification") from error

    key = backdrop_key(shot, episode, library, config, settings)
    deadline = time.monotonic() + config["timeout_s"]
    result = _call(config, "/prompt", deadline, payload={"prompt": _graph(shot, library, config, key)})
    prompt_id = result.get("prompt_id")
    if not isinstance(prompt_id, str) or not re.fullmatch(r"[0-9a-fA-F-]{32,36}", prompt_id):
        raise ComfyError("Local ComfyUI returned an invalid prompt ID")
    content = _wait_for_image(config, prompt_id, key, deadline)
    try:
        with Image.open(io.BytesIO(content), formats=["PNG"]) as picture:
            if picture.size != (config["width"], config["height"]):
                raise ComfyError("Local ComfyUI returned unexpected image dimensions")
            picture.verify()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise ComfyError("Local ComfyUI returned invalid PNG data") from error

    destination = Path(destination_png)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as staging:
        pending = Path(staging) / "backdrop.png"
        pending.write_bytes(content)
        pending.replace(destination)
