"""Original 30-second orbit scene for the Blender CPU smoke test."""
import math
import sys

import bpy
from mathutils import Vector

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 1
scene.cycles.use_denoising = False
scene.render.threads_mode = "FIXED"
scene.render.threads = 3
scene.render.resolution_x = 480
scene.render.resolution_y = 270
scene.render.resolution_percentage = 100
scene.render.fps = 12
scene.frame_end = 360
scene.world.color = (0.08, 0.08, 0.08)

def color(obj, name, rgb):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*rgb, 1)
    obj.data.materials.append(material)

bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.15)
color(bpy.context.object, "Ocean", (0.035, 0.25, 0.75))
for index in range(3):
    radius = 1.65 + index * 0.62
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=0.018)
    color(bpy.context.object, f"Orbit {index + 1}", (0.16, 0.28, 0.35))
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.16)
    moon = bpy.context.object
    color(moon, f"Moon {index + 1}", [(0.96, 0.53, 0.10), (0.18, 0.8, 0.65), (0.80, 0.22, 0.35)][index])
    for frame in range(1, 362, 6):
        angle = frame * math.tau * (index + 2) / 360 + index
        moon.location = (radius * math.cos(angle), radius * math.sin(angle), 0.12)
        moon.keyframe_insert(data_path="location", frame=frame)

for location, energy in [((1, -4, 6), 1250), ((-4, 3, 5), 850)]:
    bpy.ops.object.light_add(type="AREA", location=location)
    lamp = bpy.context.object
    lamp.data.energy = energy
    lamp.data.size = 5
    lamp.rotation_euler = (-lamp.location).to_track_quat("-Z", "Y").to_euler()
bpy.ops.object.camera_add(location=(5, -8, 7))
camera = bpy.context.object
camera.rotation_euler = (Vector((0, 0, 0)) - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.type = "ORTHO"
camera.data.ortho_scale = 7.0
scene.camera = camera
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = sys.argv[sys.argv.index("--") + 1]
bpy.ops.render.render(animation=True)
