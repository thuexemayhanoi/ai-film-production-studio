"""Build one MPFB2 character from a JSON spec and save it as a .blend (reused by every shot).

usage: python build_character.py characters/<id>.json out.blend
Spec keys: macro{gender,age,muscle,weight,height,proportions,race{asian,caucasian,african}},
targets{name:weight}, skin, eyes_material, eyebrows, eyelashes, hair, clothes[], rig, visemes, faceunits.
"""
import bpy, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpfb_boot import boot

spec_path, out = sys.argv[-2], sys.argv[-1]
spec = json.load(open(spec_path))
S = boot(); HS, AS, TS, FS = S["HumanService"], S["AssetService"], S["TargetService"], S["FaceService"]
t0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)

macro = TS.get_default_macro_info_dict(); macro.update({k: v for k, v in spec["macro"].items() if k != "race"})
macro["race"] = spec["macro"]["race"]
body = HS.create_human(macro_detail_dict=macro)
body.name = spec["id"] + "_body"
for name, w in spec.get("targets", {}).items():
    p = TS.target_full_path(name)
    if p: TS.load_target(body, p, weight=w)
    else: print("WARN target missing", name)

def asset(subdir, fname):
    p = AS.find_asset_absolute_path(fname, asset_subdir=subdir)
    if not p: raise SystemExit(f"asset missing: {subdir}/{fname}")
    return p

HS.set_character_skin(asset("skins", spec["skin"]), body, skin_type=spec.get("skin_type", "ENHANCED_SSS"))
rig = HS.add_builtin_rig(body, spec.get("rig", "default"))
rig.name = spec["id"] + "_rig"
items = [("eyes", spec.get("eyes", "high-poly.mhclo"), "Eyes"), ("eyebrows", spec["eyebrows"], "Eyebrows"),
         ("eyelashes", spec["eyelashes"], "Eyelashes"), ("teeth", "teeth_base.mhclo", "Teeth"),
         ("tongue", "tongue01.mhclo", "Tongue"), ("hair", spec["hair"], "Hair")]
items += [("clothes", c, "Clothes") for c in spec.get("clothes", [])]
for sub, f, typ in items:
    o = HS.add_mhclo_asset(asset(sub, f), body, asset_type=typ, material_type="MAKESKIN",
                           subdiv_levels=spec.get("subdiv", 1))
    o.name = f"{spec['id']}_{typ.lower()}_{os.path.splitext(f)[0]}"

FS.load_targets(body, load_microsoft_visemes=spec.get("visemes", True), load_meta_visemes=False,
                load_arkit_faceunits=spec.get("faceunits", True))
FS.interpolate_targets(body)
keys = [k.name for k in body.data.shape_keys.key_blocks]
print(json.dumps({"id": spec["id"], "verts": len(body.data.vertices), "shape_keys": len(keys),
                  "objects": [o.name for o in bpy.data.objects], "build_s": round(time.time() - t0, 1)}))
# lighter render cost: proxies (clothes, hair, brows...) keep 1 subdivision only where it shows
for o in bpy.data.objects:
    for m in o.modifiers:
        if m.type == "SUBSURF":
            m.levels = 0
            m.render_levels = 1 if any(x in o.name for x in ("eyebrows", "eyelashes", "eyes", "hair", "clothes_male", "clothes_female")) else 0
bpy.ops.file.pack_all()  # textures travel inside the .blend (no broken paths when appended elsewhere)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out), compress=True)
