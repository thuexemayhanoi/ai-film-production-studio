"""Reusable HQ rig tests. Coordinates below are Blender local (front = -Y).
The solver uses the measured femur/tibia, not an average-height skeleton.
"""
import math
from mathutils import Matrix, Vector
from morph_math import smoothstep
from hq_rig import Retarget
from expressions import FEAR, channels, apply


def rotate(degrees, axis="X"):
    return Matrix.Rotation(math.radians(degrees), 3, axis)


def leg(a, b, forward, drop):
    # Positive thigh flexion raises the knee towards -Y in rig space.
    d = min(a+b, max(abs(a-b)+1e-6, math.hypot(forward, drop)))
    flex = math.acos(min(1, max(-1, (d*d-a*a-b*b)/(2*a*b))))
    hip = math.atan2(forward, drop) + math.atan2(b*math.sin(flex), a+b*math.cos(flex))
    return math.degrees(hip), math.degrees(hip-flex)


class Actions:
    def __init__(self, rig, body):
        self.rig = rig
        self.rt = Retarget(rig)
        self.base = channels(body.data.shape_keys.key_blocks)
        self.lengths = [sum(rig.data.bones[f"{part}leg0{i}.L"].length for i in (1, 2))
                        for part in ("upper", "lower")]
        self.scale = self.rt.bind.to_scale().z
        self.stride = sum(self.lengths)
        self.sit_adjust = 0.0
        self.robe = any(o.name.endswith(".skirt") or "elegantsuit" in o.name for o in rig.children)
        self.hip = rig.data.bones["upperleg01.L"].head_local.z
        for pb in rig.pose.bones:
            pb.rotation_mode = "QUATERNION"

    def pose(self, action, t):
        # t = normalized clip time. Walk/run loop once per full left-right stride.
        a, b = self.lengths
        length = self.stride
        run = action == "run"
        gait = run or action == "walk"
        sit = math.sin(math.pi*t)**2 if action == "sit" else 0
        reach = smoothstep(.05, .55, t)*smoothstep(1, .68, t) if action == "touch" else 0
        bob = (.070 if run else .019)*math.cos(4*math.pi*(t-(.175 if run else .25))) if gait else 0
        drop = length*((.087 if run else .042)+bob) if gait else (a*.99 + self.sit_adjust)*sit
        # Keep ankle within reach throughout the planted phase.
        if gait:
            if run and t % .5 > .345:
                drop -= .042*length*math.sin(math.pi*(t % .5-.345)/.155)
            else:
                drop = max(drop, length*(.049 if run else .026))
        if gait and self.robe:
            drop *= .68 if run else .79
        off = Vector((0, -a*sit, -drop))
        # apply_deltas only translates the root when it has a pelvis rotation.
        d = {"pelvis": Matrix.Identity(3)}
        # Separate the thorax from the planted leg chain. The arm solver
        # consumes absolute rotations, so carry the shoulder into the arm too.
        stride = math.cos(math.tau*(t-.04)) if gait else 0.
        twist = (11 if run else 6)*stride + 6*reach
        bend = (11+1.9*math.cos(2*math.tau*t) if run else 2.5 if gait else 0.)
        bend += 4*reach+4*sit+13*4*sit*(1-sit)
        sway = (3 if run else 1.7)*math.sin(math.tau*t) if gait else 0.
        if action == "stand":
            bend = .9*math.sin(t*math.pi)
        d["spine"] = rotate(-.52*bend) @ rotate(.35*twist,"Z")
        d["chest"] = rotate(-bend) @ rotate(sway,"Y") @ rotate(twist,"Z")
        d["neck"] = rotate(-.55*bend) @ rotate(.45*twist,"Z")
        self.travel = 0
        self.planted = []
        for side, sign in (("L", 1), ("R", -1)):
            phase = (t + (0 if sign > 0 else .5)) % 1
            fwd, lift, swing = a*sit, 0, 0
            if gait:
                support = .345 if run else .56
                half = length*(.29 if run else .22)
                if self.robe:
                    half *= .74
                self.travel = 2*half*t/support*self.scale
                if phase < support:
                    fwd = half*(1-2*phase/support)
                    self.planted.append(side)
                else:
                    u = (phase-support)/(1-support)
                    fwd = -half*math.cos(math.pi*u)
                    lift = length*(.34 if run else .115)*math.sin(math.pi*u)**2
                    if run:
                        fwd -= (.09 if self.robe else .18)*length*math.sin(2*math.pi*u)
                    if self.robe:
                        lift *= .50 if run else .72
                swing = -(39 if run else 20)*math.cos(2*math.pi*phase)
            hip, shin = leg(a,b,fwd,length-drop-lift)
            d["thigh"+side] = rotate(hip)
            d["knee"+side] = rotate(shin)
            d["foot"+side] = rotate(-35*lift/length)
            r = reach if side == "R" else 0
            d["shoulder"+side] = d["chest"]
            arm = rotate(twist*.65,"Z") @ rotate((11+2*sit)*sign*(1-r), "Y")
            arm = arm @ rotate(swing + 17*sit + 69*r - (25 if run else 0))

            d["upperArm"+side] = arm
            d["elbow"+side] = arm @ rotate((72 if run else 12)+32*sit+14*r)
            d["hand"+side] = d["elbow"+side] @ rotate(-8*r-5*sit+2*stride*sign)
        d["head"] = rotate(-.19*bend+2*reach) @ rotate(14*math.sin(2*math.pi*t) if action=="face" else 0, "Z")
        self.rt.apply_deltas(d, off)
        self.rt.curl_fingers(21 if run else 8, 33 if run else 15, 20 if run else 11)
        # Keep the index extended and flex the remaining fingers on approach.
        if reach:
            for f in (2,3,4,5):
                for j,amount in enumerate((8,15,11),1):
                    pb = self.rig.pose.bones[f"finger{f}-{j}.R"]
                    pb.rotation_euler.x += math.radians((-amount if f==2 else amount*1.7)*reach)
        vals = {}
        if action == "face":
            fear = smoothstep(.55,.86,t)
            vals = {k:v*fear for k,v in FEAR.items()}
            for name, center in (("PP",.13), ("aa",.30), ("O",.48)):
                vals["viseme_"+name] = max(0, 1-abs(t-center)/.16)
            vals["jawOpen"] += .18*vals["viseme_aa"]
            vals["eyeBlinkLeft"] = vals["eyeBlinkRight"] = max(0, 1-abs(t-.6)/.10)
        apply(self.base, vals)
        return self.rt.bind @ Matrix.Translation((0, -self.travel/self.scale, 0))
