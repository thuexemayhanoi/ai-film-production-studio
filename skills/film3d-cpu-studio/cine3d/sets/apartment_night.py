"""Small city apartment at night: desk by a window, warm desk lamp, cool city light (Poly Haven CC0 assets)."""
import bpy, math, os
import scene_lib as L

ANCHORS = {"seat_hip": (0.0, 0.52, 0.56), "desk_top": 0.80, "window": (-2.0, 0.2, 1.45), "letter": (0.02, 0.02, 0.802)}


def build(sc, letter_img=None, hdri="modern_buildings_night", city=0.55):
    wall = L.pbr("wall", "painted_plaster_wall", scale=1.2, tint=(0.80, 0.74, 0.64), bump=0.25)
    L.box("floor", (4.6, 4.6, .02), (0, 0.2, -.01), L.pbr("floor", "laminate_floor_02", scale=1.4, rough_mul=0.9))
    L.box("ceiling", (4.6, 4.6, .05), (0, 0.2, 2.72), L.flat("ceil", (0.75, 0.72, 0.68), 0.9))
    L.box("wall_back", (4.6, .12, 2.8), (0, 2.5, 1.4), wall)
    L.box("wall_right", (.12, 4.6, 2.8), (2.3, 0.2, 1.4), wall)
    L.box("wall_front", (4.6, .12, 2.8), (0, -2.1, 1.4), wall)
    # left wall with a window opening (x=-2.3), opening y∈[-0.55,0.95], z∈[0.85,2.15]
    for nm, size, loc in [("wl_a", (.12, 1.55, 2.8), (-2.3, -1.325, 1.4)), ("wl_b", (.12, 1.55, 2.8), (-2.3, 1.725, 1.4)),
                          ("wl_c", (.12, 1.5, .85), (-2.3, 0.2, .425)), ("wl_d", (.12, 1.5, .57), (-2.3, 0.2, 2.435))]:
        L.box(nm, size, loc, wall)
    frame = L.flat("frame", (0.86, 0.84, 0.80), 0.4)
    for nm, size, loc in [("f1", (.16, .06, 1.34), (-2.3, -0.53, 1.5)), ("f2", (.16, .06, 1.34), (-2.3, 0.93, 1.5)),
                          ("f3", (.16, 1.5, .06), (-2.3, 0.2, 0.86)), ("f4", (.16, 1.5, .06), (-2.3, 0.2, 2.14)),
                          ("f5", (.1, .04, 1.3), (-2.3, 0.2, 1.5)), ("sill", (.3, 1.6, .04), (-2.2, 0.2, 0.84))]:
        L.box(nm, size, loc, frame)
    # furniture and props
    L.append_model("wooden_table_02", (0, 0, 0))
    L.append_model("dining_chair_02", (0, 0.58, 0))
    L.append_model("desk_lamp_arm_01", (0.50, -0.24, 0.80), rot=(0, 0, 215), scale=0.5)
    L.append_model("tea_set_01", (-0.40, -0.12, 0.80), rot=(0, 0, 30))
    L.append_model("potted_plant_04", (-0.46, -0.26, 0.80))
    L.append_model("standing_picture_frame_01", (0.30, -0.27, 0.80), rot=(0, 0, 160))
    L.append_model("binder_notebook", (0.33, 0.08, 0.80), rot=(0, 0, 80))
    L.append_model("wooden_bookshelf_worn", (1.25, 2.18, 0), rot=(0, 0, 180))
    bpy.context.view_layer.update()
    lv = [z for z in L.shelves(1.25, 2.2, 2.3) if 0.25 < z < 1.95]
    props = [("book_encyclopedia_set_01", 0.62, 0), ("ceramic_vase_01", 1.55, 0), ("book_encyclopedia_set_01", 1.05, 0),
             ("brass_pot_01", 0.85, 0), ("book_encyclopedia_set_01", 0.70, 0), ("ceramic_vase_03", 1.35, 0)]
    for (aid, x, r), z in zip(props, sorted(lv)):
        L.append_model(aid, (x, 2.22, z + 0.002), rot=(0, 0, r))
    # letter + envelope
    if letter_img:
        pm = bpy.data.materials.new("letter"); pm.use_nodes = True; n = pm.node_tree.nodes; b = n["Principled BSDF"]
        t = n.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(letter_img)
        pm.node_tree.links.new(t.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.85
        b.inputs["Subsurface Weight"].default_value = 0.1
        bpy.ops.mesh.primitive_plane_add(size=1, location=ANCHORS["letter"], rotation=(0, 0, math.radians(180 + 6)))
        p = bpy.context.object; p.name = "letter"; p.scale = (0.21, 0.297, 1); p.data.materials.append(pm)
        sd = p.modifiers.new("bend", "SIMPLE_DEFORM"); sd.deform_method = "BEND"; sd.angle = math.radians(8); sd.deform_axis = "X"
        bpy.ops.object.modifier_add(type="SUBSURF"); p.modifiers["Subdivision"].render_levels = 3; p.modifiers["Subdivision"].subdivision_type = "SIMPLE"
    env = L.flat("envelope", (0.78, 0.66, 0.48), 0.8)
    L.box("envelope", (0.23, 0.12, 0.003), (-0.17, 0.12, 0.8025), env).rotation_euler.z = math.radians(-12)
    # lights: lamp bulb (warm practical key), city spill through window (cool), soft room bounce
    bpy.ops.object.light_add(type="SPOT", location=(0.36, -0.12, 1.10)); k = bpy.context.object; k.name = "lamp_key"
    k.data.energy = 32; k.data.color = (1.0, 0.66, 0.36); k.data.shadow_soft_size = 0.06; k.data.spot_size = math.radians(120)
    k.data.spot_blend = 0.6; L.look_at(k, (0.0, 0.25, 0.9))
    bpy.ops.object.light_add(type="POINT", location=(0.38, -0.15, 1.07)); b = bpy.context.object; b.name = "lamp_glow"
    b.data.energy = 6; b.data.color = (1.0, 0.62, 0.32); b.data.shadow_soft_size = 0.03
    bpy.ops.object.light_add(type="AREA", location=(-2.15, 0.2, 1.5)); w = bpy.context.object; w.name = "window_spill"
    w.data.shape = "RECTANGLE"; w.data.size = 1.4; w.data.size_y = 1.25; w.data.energy = 90; w.data.color = (0.55, 0.68, 1.0)
    w.rotation_euler = (0, math.radians(-90), 0)
    bpy.ops.object.light_add(type="AREA", location=(1.2, -1.2, 2.5)); f = bpy.context.object; f.name = "bounce"
    f.data.size = 2.0; f.data.energy = 12; f.data.color = (1.0, 0.85, 0.7); L.look_at(f, (0, 0.5, 1.0))
    # world: night city through the window
    wd = bpy.data.worlds.new("night"); sc.world = wd; wd.use_nodes = True; nt = wd.node_tree
    env_t = nt.nodes.new("ShaderNodeTexEnvironment")
    env_t.image = bpy.data.images.load(os.path.join(L.PH, "hdris", f"{hdri}_2k.hdr"))
    nt.links.new(env_t.outputs[0], nt.nodes["Background"].inputs[0]); nt.nodes["Background"].inputs[1].default_value = city
    print("shelf levels", lv)
    return ANCHORS
