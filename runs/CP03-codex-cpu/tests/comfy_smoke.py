"""T08 - ComfyUI headless API test (CPU): SD1.5 txt2img 512x512 via /prompt, waits for result.
Usage: python comfy_smoke.py <ComfyUI output directory> <evidence directory> [steps] [seed]"""
import json, sys, time, urllib.request, shutil, os

HOST = "http://127.0.0.1:8188"
source_dir = sys.argv[1]
out_dir = sys.argv[2]
steps = int(sys.argv[3]) if len(sys.argv) > 3 else 20
seed = int(sys.argv[4]) if len(sys.argv) > 4 else 938

PROMPT = ("ancient wooden war boats on a misty river at dawn, wooden stakes rising from the water, "
          "ink wash illustration, bold comic panel linework, muted earth colours, cinematic composition")
NEG = "photo, text, watermark, signature, blurry, deformed, extra limbs, lowres"

wf = {
    "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "sd15-fp16.safetensors"}},
    "2": {"class_type": "CLIPTextEncode", "inputs": {"text": PROMPT, "clip": ["1", 1]}},
    "3": {"class_type": "CLIPTextEncode", "inputs": {"text": NEG, "clip": ["1", 1]}},
    "4": {"class_type": "EmptyLatentImage", "inputs": {"width": 512, "height": 512, "batch_size": 1}},
    "5": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0],
                                                "latent_image": ["4", 0], "seed": seed, "steps": steps, "cfg": 7.0,
                                                "sampler_name": "euler", "scheduler": "normal", "denoise": 1.0}},
    "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
    "7": {"class_type": "SaveImage", "inputs": {"images": ["6", 0], "filename_prefix": "t08_comfy"}},
}


def call(path, data=None):
    req = urllib.request.Request(HOST + path, data=json.dumps(data).encode() if data else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


for _ in range(120):  # wait for server
    try:
        call("/system_stats"); break
    except Exception:
        time.sleep(2)
t0 = time.time()
pid = call("/prompt", {"prompt": wf})["prompt_id"]
deadline = time.monotonic() + 1200
while time.monotonic() < deadline:
    h = call(f"/history/{pid}")
    if pid in h and h[pid].get("status", {}).get("completed"):
        break
    if pid in h and h[pid].get("status", {}).get("status_str") == "error":
        print(json.dumps(h[pid]["status"])[:800]); sys.exit(1)
    time.sleep(3)
else:
    raise TimeoutError("ComfyUI did not finish within 20 minutes")
img = h[pid]["outputs"]["7"]["images"][0]
src = os.path.join(source_dir, img["subfolder"], img["filename"])
os.makedirs(out_dir, exist_ok=True)
dst = os.path.join(out_dir, img["filename"])
shutil.copy(os.path.abspath(src), dst)
print(json.dumps({"prompt_id": pid, "seconds": round(time.time() - t0, 1), "steps": steps, "image": dst}))
