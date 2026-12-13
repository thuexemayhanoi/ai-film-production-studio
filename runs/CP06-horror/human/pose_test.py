"""CP06 · Probe 3: dò trục xoay khớp (để hạ tay khỏi tư thế chữ A) + đo tốc độ render tối ưu + cận mặt ma nữ.
Chạy: python3 pose_test.py --mpfb SRC --packs a.zip,b.zip --out DIR
"""
import argparse, json, math, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import bpy
import mpfblib as M

ap = argparse.ArgumentParser(); ap.add_argument("--mpfb"); ap.add_argument("--packs"); ap.add_argument("--out"); a = ap.parse_args()
OUT = Path(a.out); OUT.mkdir(parents=True, exist_ok=True); R = {}
M.install(a.mpfb, a.packs.split(","))
bpy.ops.wm.read_factory_settings(use_empty=True); M.enable()
R["dresses"] = sorted(p.name for p in (Path(M.svc("LocationService").get_user_data()) / "clothes").rglob("*.mhclo"))

VAR = [("Z+L Z-R", (0, 0, 60), (0, 0, -60)), ("Z-L Z+R", (0, 0, -60), (0, 0, 60)),
       ("X+ both", (60, 0, 0), (60, 0, 0)), ("X- both", (-60, 0, 0), (-60, 0, 0))]
people = []
for i, (lab, l, r) in enumerate(VAR):
    p = M.make_person(f"W{i}", gender=0.0, age=0.4, hair=("long01",), clothes=("toigo_shift_dress", "shift_dress"),
                      skin=("young_asian_female", "asian_female"), x=(i - 1.5) * 1.1, cloth_tint=(0.92, 0.92, 0.9), hair_tint=(0.05, 0.04, 0.035))
    rig = p["rig"]; bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode="POSE")
    R.setdefault("pose_ok", []).append([M.pose(rig, "upperarm01.L", l), M.pose(rig, "upperarm01.R", r)])
    bpy.ops.object.mode_set(mode="OBJECT"); people.append(p)
R["equipped"] = people[0]["equipped"]

sc = bpy.context.scene
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.02, 0.025, 1)
bpy.ops.object.light_add(type="AREA", location=(0, -4, 3.5), rotation=(math.radians(55), 0, 0)); bpy.context.object.data.energy = 900; bpy.context.object.data.size = 4
bpy.ops.mesh.primitive_plane_add(size=20)
bpy.ops.object.camera_add(location=(0, -6.2, 1.1), rotation=(math.radians(88), 0, 0)); cam = bpy.context.object; sc.camera = cam; cam.data.lens = 35
M.fast_cycles(sc, samples=16, res=(960, 540))
sc.render.filepath = str(OUT / "axes.png"); t = time.time(); bpy.ops.render.render(write_still=True); R["axes_s"] = round(time.time() - t, 1)

# cận mặt ma nữ: đèn dầu thấp từ dưới cằm + trăng xanh ngược
for p in people[1:]:
    for ob in [p["rig"]] + list(p["rig"].children_recursive):
        ob.hide_render = True
bpy.data.objects.remove(bpy.data.objects[[o.name for o in bpy.data.objects if o.type == "LIGHT"][0]])
g = people[0]["rig"]; g.location.x = 0
bpy.ops.object.light_add(type="POINT", location=(0.15, -0.45, 1.2)); L1 = bpy.context.object; L1.data.energy = 6; L1.data.color = (1, 0.6, 0.28); L1.data.shadow_soft_size = 0.03
bpy.ops.object.light_add(type="SPOT", location=(-1.2, 1.2, 2.4)); L2 = bpy.context.object; L2.data.energy = 120; L2.data.color = (0.5, 0.65, 1.0)
L2.rotation_euler = (math.radians(-40), math.radians(-30), 0)
cam.location = (0.05, -0.75, 1.55); cam.rotation_euler = (math.radians(90), 0, 0); cam.data.lens = 50
sc.render.filepath = str(OUT / "face.png"); t = time.time(); bpy.ops.render.render(write_still=True); R["face_s"] = round(time.time() - t, 1)
(OUT / "pose_test.json").write_text(json.dumps(R, ensure_ascii=False, indent=1)); print("POSETEST", R["axes_s"], R["face_s"])
