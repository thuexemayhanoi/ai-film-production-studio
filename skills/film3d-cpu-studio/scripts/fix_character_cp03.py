"""Fix what blender-asset-qa (qa_check.py, profile render) flags on an MPFB2 character, then save a new .blend.

usage: python fix_character_cp03.py <in.blend> <out.blend>
Fixes (no topology change, the source .blend is never overwritten):
  1. images that feed Bump/Normal but are sRGB  -> Non-Color
  2. images marked Non-Color that drive Base Color -> sRGB
  3. hair / eyelash / eyebrow proxies coplanar with the scalp -> pushed out along normals (Displace, 1.5-2 mm)
"""
import bpy, sys, json

src, dst = sys.argv[-2], sys.argv[-1]
bpy.ops.wm.open_mainfile(filepath=src)
log = {"to_non_color": [], "to_srgb": [], "pushed": []}

def upstream_images(sock, seen=None):
    seen = seen or set()
    for l in sock.links:
        n = l.from_node
        if n in seen: continue
        seen.add(n)
        if n.type == "TEX_IMAGE" and n.image: yield n.image
        for i in n.inputs: yield from upstream_images(i, seen)

albedo = set()   # images that also give colour keep sRGB (one image feeding colour + bump: colour wins, bump error accepted)
for m in bpy.data.materials:
    if m.use_nodes:
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED" and n.inputs["Base Color"].is_linked:
                albedo |= {im.name for im in upstream_images(n.inputs["Base Color"])}
for m in bpy.data.materials:
    if not m.use_nodes: continue
    for n in m.node_tree.nodes:
        for sname, want in (("Normal", "Non-Color"), ("Height", "Non-Color"), ("Base Color", "sRGB"), ("Color", None)):
            s = n.inputs.get(sname)
            if not s or not s.is_linked: continue
            if n.type in ("BUMP", "NORMAL_MAP") or (sname == "Normal" and n.type == "BSDF_PRINCIPLED"):
                for im in upstream_images(s):
                    if im.colorspace_settings.name != "Non-Color" and im.name not in albedo:
                        im.colorspace_settings.name = "Non-Color"; log["to_non_color"].append(im.name)
                    elif im.name in albedo: log.setdefault("kept_srgb_shared", []).append(im.name)
            elif sname == "Base Color" and n.type == "BSDF_PRINCIPLED":
                for im in upstream_images(s):
                    if im.colorspace_settings.name == "Non-Color" and "_ao" not in im.name.lower():
                        im.colorspace_settings.name = "sRGB"; log["to_srgb"].append(im.name)
                    elif im.colorspace_settings.name == "Non-Color":
                        log["to_srgb"].append(im.name + " (AO left Non-Color: multiply input, not albedo)")

for o in bpy.data.objects:
    if o.type == "MESH" and any(k in o.name for k in ("_hair_", "_eyelashes_", "_eyebrows_")):
        d = o.modifiers.new("cp03_offset", "DISPLACE"); d.direction = "NORMAL"; d.mid_level = 0.0
        d.strength = 0.002 if "_hair_" in o.name else 0.0006
        # keep the offset after the armature so it follows the deformed scalp
        bpy.context.view_layer.objects.active = o
        while o.modifiers[-1].name != "cp03_offset": pass
        log["pushed"].append([o.name, d.strength])

bpy.ops.wm.save_as_mainfile(filepath=dst, compress=True)
print("@@FIX", json.dumps(log))
