"""CP06 · Probe MPFB2 headless: tạo người tả thực (CC0), rig, ánh đèn dầu kinh dị, render 1 khung Cycles CPU.

Chạy: python3 mpfb_probe.py --mpfb SRC_DIR --pack ZIP --out OUTDIR [--samples 64] [--res 1280x720]
SRC_DIR = thư mục src/mpfb của repo makehumancommunity/mpfb2 (GPL-3, chỉ dùng như công cụ, không chép vào repo).
ZIP     = makehuman_system_assets_cc0.zip (CC0).
"""
import argparse, importlib, json, math, os, sys, time, zipfile
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--mpfb", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--samples", type=int, default=64); ap.add_argument("--res", default="1280x720")
a = ap.parse_args()
OUT = Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
T0 = time.time(); REPORT = {"steps": []}


def step(name, **kw):
    REPORT["steps"].append({"t": round(time.time() - T0, 1), "step": name, **kw}); print("STEP", name, kw, flush=True)


import bpy, addon_utils  # noqa: E402

# --- cài MPFB dạng extension (bl_ext.user_default.mpfb) — bắt buộc từ MPFB 2.0.x ---
ext = Path(bpy.utils.user_resource("EXTENSIONS", path="user_default", create=True))
dst = ext / "mpfb"
if not dst.exists():
    os.symlink(Path(a.mpfb).resolve(), dst)
try:
    bpy.ops.extensions.repo_refresh_all()
except Exception as e:
    print("repo_refresh_all:", e)
MODNAME = "bl_ext.user_default.mpfb"
mod = addon_utils.enable(MODNAME, default_set=True, persistent=True)
step("mpfb_enabled", ok=bool(mod))


def dyn(pkg, key):
    for m in list(sys.modules):
        if m.endswith(pkg):
            return getattr(importlib.import_module(m), key)
    raise ValueError(pkg)


HumanService = dyn("mpfb.services.humanservice", "HumanService")
AssetService = dyn("mpfb.services.assetservice", "AssetService")
LocationService = dyn("mpfb.services.locationservice", "LocationService")
TargetService = dyn("mpfb.services.targetservice", "TargetService")

data = Path(LocationService.get_user_data())
if not (data / "skins").exists():
    with zipfile.ZipFile(a.pack) as z:
        z.extractall(data)
for fn in ("update_all_asset_lists", "rescan_asset_lists"):
    if hasattr(AssetService, fn):
        getattr(AssetService, fn)()
step("assets_installed", user_data=str(data))


def ls(sub, ext):
    return sorted(p.name for p in (data / sub).rglob(f"*.{ext}"))


inv = {k: ls(k, e) for k, e in [("skins", "mhmat"), ("hair", "mhclo"), ("clothes", "mhclo"), ("eyes", "mhmat"), ("eyebrows", "mhclo"),
                                  ("eyelashes", "mhclo"), ("proxymeshes", "proxy")]}
REPORT["inventory"] = inv
step("inventory", **{k: len(v) for k, v in inv.items()})

# --- dọn cảnh ---
bpy.ops.wm.read_factory_settings(use_empty=True)
mod = addon_utils.enable(MODNAME, default_set=True)


def pick(lst, *keys, default=None):
    for k in keys:
        for x in lst:
            if k in x.lower():
                return x
    return default or (lst[0] if lst else None)


def make_person(name, gender, age, hair_keys, cloth_keys, skin_keys, x):
    macro = TargetService.get_default_macro_info_dict()
    macro["gender"] = gender; macro["age"] = age
    if "race" in macro:
        macro["race"] = {"african": 0.0, "asian": 0.9, "caucasian": 0.1}
    REPORT.setdefault("macro_keys", list(macro.keys()))
    bm = HumanService.create_human(macro_detail_dict=macro)
    bm.name = name
    sk = pick(inv["skins"], *skin_keys)
    if sk:
        HumanService.set_character_skin(AssetService.find_asset_absolute_path(sk, asset_subdir="skins"), bm, skin_type="ENHANCED_SSS")
    rig = HumanService.add_builtin_rig(bm, "default")
    for sub, keys, atype in [("eyes", ["high-poly", "low-poly"], "Eyes"), ("eyebrows", ["eyebrow001"], "Eyebrows"),
                             ("eyelashes", ["eyelashes01"], "Eyelashes"), ("teeth", ["teeth_base"], "Teeth"),
                             ("hair", hair_keys, "Hair"), ("clothes", cloth_keys, "Clothes")]:
        lst = inv.get(sub) or ls(sub, "mhclo")
        f = pick(lst, *keys)
        if f:
            try:
                HumanService.add_mhclo_asset(AssetService.find_asset_absolute_path(f, asset_subdir=sub), bm, asset_type=atype, material_type="MAKESKIN")
                REPORT.setdefault("equipped", {}).setdefault(name, []).append(f)
            except Exception as e:  # ghi lại, không dừng probe
                REPORT.setdefault("errors", []).append(f"{name} {f}: {e}")
    root = rig or bm
    root.location.x = x
    return bm, rig


woman, wrig = make_person("Ma_nu", 0.0, 0.45, ["long01", "braid", "ponytail"], ["female_elegantsuit", "female_casualsuit", "dress"],
                          ["young_asian_female", "asian_female", "female"], 0.0)
man, mrig = make_person("Chong", 1.0, 0.55, ["short02", "short01"], ["male_casualsuit04", "male_casualsuit", "male"],
                        ["middleage_asian_male", "young_asian_male", "asian_male", "male"], 1.6)
step("people_created")
if wrig:
    REPORT["bones"] = [b.name for b in wrig.data.bones][:200]
    # tư thế thử: đầu nghiêng, tay buông (pose bone)
    bpy.context.view_layer.objects.active = wrig
    bpy.ops.object.mode_set(mode="POSE")
    for bn, rot in [("head", (0.25, 0.0, 0.35)), ("neck01", (0.15, 0, 0))]:
        pb = wrig.pose.bones.get(bn)
        if pb:
            pb.rotation_mode = "XYZ"; pb.rotation_euler = rot
    bpy.ops.object.mode_set(mode="OBJECT")
if mrig:
    mrig.rotation_euler.z = math.radians(-35)

# --- phòng gỗ tối + đèn dầu + sương ---
sc = bpy.context.scene
bpy.ops.mesh.primitive_plane_add(size=12, location=(0.8, 0, 0))
floor = bpy.context.object
bpy.ops.mesh.primitive_plane_add(size=12, location=(0.8, 2.2, 3), rotation=(math.radians(90), 0, 0))
wall = bpy.context.object
for ob, col in [(floor, (0.09, 0.06, 0.04, 1)), (wall, (0.12, 0.09, 0.06, 1))]:
    m = bpy.data.materials.new(ob.name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = col; b.inputs["Roughness"].default_value = 0.85
    ob.data.materials.append(m)
bpy.ops.object.light_add(type="POINT", location=(0.6, -0.9, 1.05))
lamp = bpy.context.object; lamp.data.energy = 45; lamp.data.color = (1.0, 0.62, 0.3); lamp.data.shadow_soft_size = 0.05
bpy.ops.object.light_add(type="AREA", location=(-2.5, 1.5, 2.5), rotation=(0, math.radians(-60), 0))
moon = bpy.context.object; moon.data.energy = 25; moon.data.color = (0.45, 0.6, 1.0); moon.data.size = 1.5
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.002, 0.003, 0.006, 1)
vol = w.node_tree.nodes.new("ShaderNodeVolumePrincipled"); vol.inputs["Density"].default_value = 0.035
w.node_tree.links.new(vol.outputs[0], w.node_tree.nodes["World Output"].inputs["Volume"])
bpy.ops.object.camera_add(location=(0.9, -3.6, 1.45), rotation=(math.radians(86), 0, math.radians(4)))
cam = bpy.context.object; sc.camera = cam; cam.data.lens = 40
cam.data.dof.use_dof = True; cam.data.dof.focus_distance = 3.6; cam.data.dof.aperture_fstop = 2.8

rx, ry = map(int, a.res.split("x"))
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = a.samples
sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
sc.render.resolution_x, sc.render.resolution_y = rx, ry
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
sc.render.filepath = str(OUT / "probe.png")
t = time.time(); bpy.ops.render.render(write_still=True)
step("render", seconds=round(time.time() - t, 1), samples=a.samples, res=a.res)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "probe.blend"))
REPORT["total_s"] = round(time.time() - T0, 1)
(OUT / "probe.json").write_text(json.dumps(REPORT, ensure_ascii=False, indent=1))
print("PROBE DONE", REPORT["total_s"])
