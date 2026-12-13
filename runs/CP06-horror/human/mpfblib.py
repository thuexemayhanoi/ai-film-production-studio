"""CP06 · Thư viện dựng người tả thực bằng MPFB2 (Blender extension, GPL-3 chỉ dùng như công cụ) + asset CC0.

Mọi hàm chạy trong bpy (pip bpy==4.2.0). Không chép mã hoặc asset MPFB vào repo; tải trên runner theo commit/sha ghi trong log.
"""
import importlib, math, os, sys, zipfile
from pathlib import Path

import bpy, addon_utils

MODNAME = "bl_ext.user_default.mpfb"
_S = {}


def install(mpfb_src, packs):
    ext = Path(bpy.utils.user_resource("EXTENSIONS", path="user_default", create=True))
    dst = ext / "mpfb"
    if not dst.exists():
        os.symlink(Path(mpfb_src).resolve(), dst)
    try:
        bpy.ops.extensions.repo_refresh_all()
    except Exception as e:  # pragma: no cover
        print("repo_refresh_all:", e)
    enable()
    data = Path(svc("LocationService").get_user_data())
    for p in packs:
        if p and Path(p).exists():
            mark = data / f".pack_{Path(p).stem}"
            if not mark.exists():
                with zipfile.ZipFile(p) as z:
                    z.extractall(data)
                mark.write_text("ok")
    return data


def enable():
    addon_utils.enable(MODNAME, default_set=True, persistent=True)


def svc(name):
    if name not in _S:
        mod = name.replace("Service", "").lower() + "service"
        for m in list(sys.modules):
            if m.endswith(f"mpfb.services.{mod}"):
                _S[name] = getattr(importlib.import_module(m), name); break
        else:
            raise ValueError(name)
    return _S[name]


def find(sub, *keys, ext="mhclo"):
    data = Path(svc("LocationService").get_user_data())
    files = sorted((data / sub).rglob(f"*.{ext}"))
    for k in keys:
        for f in files:
            if k in f.name.lower():
                return str(f)
    return None


def make_person(name, *, gender, age, asian=0.9, weight=0.5, height=0.5, muscle=0.5, hair=("long01",), clothes=(), skin=(),
                eyes_mat=("brown",), x=0.0, y=0.0, rot_z=0.0, rig="default", cloth_tint=None, hair_tint=None):
    HS, AS, TS = svc("HumanService"), svc("AssetService"), svc("TargetService")
    macro = TS.get_default_macro_info_dict()
    macro.update(gender=gender, age=age, weight=weight, height=height, muscle=muscle)
    macro["race"] = {"african": 0.0, "asian": asian, "caucasian": round(1 - asian, 3)}
    bm = HS.create_human(macro_detail_dict=macro); bm.name = name
    sk = None
    for k in skin:
        sk = find("skins", k, ext="mhmat")
        if sk:
            break
    if sk:
        HS.set_character_skin(sk, bm, skin_type="MAKESKIN")
    arm = HS.add_builtin_rig(bm, rig) if rig else None
    equipped = []
    for sub, keys, atype in [("eyes", ("high-poly", "low-poly"), "Eyes"), ("eyebrows", ("eyebrow001",), "Eyebrows"),
                             ("eyelashes", ("eyelashes01",), "Eyelashes"), ("teeth", ("teeth_base",), "Teeth"),
                             ("hair", hair, "Hair"), ("clothes", clothes, "Clothes")]:
        for key in keys:
            f = find(sub, key)
            if f:
                try:
                    HS.add_mhclo_asset(f, bm, asset_type=atype, material_type="MAKESKIN"); equipped.append(Path(f).name)
                except Exception as e:
                    print("WARN equip", name, f, e)
                if atype in ("Eyes", "Eyebrows", "Eyelashes", "Teeth", "Hair"):
                    break
    root = arm or bm
    root.location = (x, y, 0); root.rotation_euler.z = rot_z
    for ob in root.children_recursive if hasattr(root, "children_recursive") else []:
        n = ob.name.lower()
        if cloth_tint and any(c.split(".")[0].lower() in n for c in clothes):
            tint(ob, cloth_tint)
        if hair_tint and any(h in n for h in hair):
            tint(ob, hair_tint)
    return {"mesh": bm, "rig": arm, "equipped": equipped}


def tint(ob, rgb, rough=None):
    """Đổi màu vật liệu (vd. váy trắng ma nữ, tóc đen) bằng MixRGB nhân với texture gốc."""
    for slot in ob.material_slots:
        m = slot.material
        if not m or not m.use_nodes:
            continue
        nt = m.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        inp = bsdf.inputs["Base Color"]
        if inp.is_linked:
            src = inp.links[0].from_socket
            mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
            mix.inputs[0].default_value = 1.0
            nt.links.new(src, mix.inputs[6]); mix.inputs[7].default_value = (*rgb, 1)
            hsv = nt.nodes.new("ShaderNodeHueSaturation"); hsv.inputs["Saturation"].default_value = 0.0 if max(rgb) > 0.8 else 1.0
            nt.links.new(mix.outputs[2], hsv.inputs["Color"]); nt.links.new(hsv.outputs[0], inp)
        else:
            inp.default_value = (*rgb, 1)
        if rough is not None:
            bsdf.inputs["Roughness"].default_value = rough


def pose(rig, bone, rot, frame=None, mode="XYZ"):
    pb = rig.pose.bones.get(bone)
    if pb is None:
        return False
    pb.rotation_mode = mode
    pb.rotation_euler = tuple(math.radians(v) for v in rot)
    if frame is not None:
        pb.keyframe_insert("rotation_euler", frame=frame)
    return True


def fast_cycles(scene, samples=16, res=(960, 540), bounces=4):
    scene.render.engine = "CYCLES"; c = scene.cycles
    c.device = "CPU"; c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = 0.05
    c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = bounces; c.diffuse_bounces = 2; c.glossy_bounces = 2; c.transmission_bounces = 2; c.volume_bounces = 0
    c.transparent_max_bounces = 8; c.caustics_reflective = False; c.caustics_refractive = False; c.blur_glossy = 1.0
    scene.render.resolution_x, scene.render.resolution_y = res; scene.render.resolution_percentage = 100
    scene.render.use_persistent_data = True
    scene.view_settings.view_transform = "AgX"; scene.view_settings.look = "AgX - Medium High Contrast"
