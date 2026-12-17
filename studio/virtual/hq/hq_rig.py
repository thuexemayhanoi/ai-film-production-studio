"""Chuyển tư thế từ khung xương engine Three.js (body.js) sang khung xương MakeHuman 'default' trong Blender.

Nguyên tắc: mọi nhóm khớp của body.js có tư thế gốc (bind) = đơn vị, tay/chân buông thẳng xuống, mặt nhìn -Z(three).
Với khớp J: Δ = R0⁻¹·W_J (xoay so với bind, trong hệ cục bộ diễn viên). Xương MH đích:
    T_B = Rz⁻¹ · Δ · A_B · Rz · Rest_B
A_B căn hướng xương MH lúc nghỉ (A-pose) về hướng đoạn xương tương ứng của body.js lúc bind (tay/chân thẳng xuống).
Rz = xoay 180° quanh Z (MH nhìn -Y, diễn viên engine nhìn +Y sau khi đổi trục Y-up -> Z-up).
"""
import math

from mathutils import Matrix, Quaternion, Vector

C3 = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
C4 = C3.to_4x4()
RZ = Matrix.Rotation(3.141592653589793, 4, "Z")
DOWN = Vector((0, 0, -1))

# xương MH -> (khớp body.js, căn hướng: 'down' | None | 'wrist')
MAP = {"root": ("pelvis", None),
       "spine05": ("spine", None), "spine04": ("spine", None),
       "spine03": ("chest", None), "spine02": ("chest", None), "spine01": ("chest", None),
       "neck01": ("neck", None), "neck02": ("neck", None), "neck03": ("neck", None), "head": ("head", None)}
for s in "LR":
    MAP.update({
        f"clavicle.{s}": (f"shoulder{s}", None), f"shoulder01.{s}": (f"shoulder{s}", None),
        f"upperarm01.{s}": (f"upperArm{s}", "down"), f"upperarm02.{s}": (f"upperArm{s}", "down"),
        f"lowerarm01.{s}": (f"elbow{s}", "down"), f"lowerarm02.{s}": (f"elbow{s}", "down"),
        f"wrist.{s}": (f"hand{s}", "down"),
        f"pelvis.{s}": (f"hip{s}", None),
        f"upperleg01.{s}": (f"thigh{s}", "down"), f"upperleg02.{s}": (f"thigh{s}", "down"),
        f"lowerleg01.{s}": (f"knee{s}", "down"), f"lowerleg02.{s}": (f"knee{s}", "down"),
        f"foot.{s}": (f"foot{s}", None),
        f"eye.{s}": (f"eye{s}", None),
    })
    for mh, mine in ((1, "thumb"), (2, "finger0"), (3, "finger1"), (4, "finger2"), (5, "finger3")):
        key = f"{mine}{s}" if mine == "thumb" else f"{mine}{s}"
        MAP[f"finger{mh}-1.{s}"] = (key, "wrist")
        MAP[f"finger{mh}-2.{s}"] = (key + "_2", "wrist")
        MAP[f"finger{mh}-3.{s}"] = (key + "_2", "wrist")


def m4(elems):
    """Matrix4 cột-chính (three.js elements) -> mathutils."""
    e = elems
    return Matrix(((e[0], e[4], e[8], e[12]), (e[1], e[5], e[9], e[13]), (e[2], e[6], e[10], e[14]), (e[3], e[7], e[11], e[15])))


def t2b_matrix(M):
    """Ma trận đối tượng three -> Blender (đổi cả trục cục bộ)."""
    return C4 @ M @ C4.inverted()


def t2b_quat(q):
    return (C3 @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix() @ C3.inverted())


def t2b_vec(p):
    return C3 @ Vector(p)


class Retarget:
    def __init__(self, rig):
        self.rig = rig
        self.bind = rig.matrix_world.copy()
        self.bones = list(rig.data.bones)  # thứ tự cha trước con
        self.rest = {b.name: b.matrix_local.copy() for b in self.bones}
        self.A = {}
        rz3 = RZ.to_3x3()
        for name, (j, mode) in MAP.items():
            if name not in self.rest:
                continue
            if mode == "down":
                d = (rz3 @ self.rest[name].to_3x3().col[1]).normalized()
                self.A[name] = d.rotation_difference(DOWN).to_matrix()
        for s in "LR":
            if f"wrist.{s}" in self.A:
                for name, (j, mode) in MAP.items():
                    if mode == "wrist" and name.endswith("." + s):
                        self.A[name] = self.A[f"wrist.{s}"]
        self.hip_mh = rig.get("hq_hip_z", 0.9)

    def object_matrix(self, actor):
        """Ma trận thế giới cho đối tượng armature từ root của diễn viên engine."""
        Mr = t2b_matrix(m4(actor["root"]))
        loc, rot, _ = Mr.decompose()
        return Matrix.Translation(loc) @ rot.to_matrix().to_4x4() @ RZ, rot.to_matrix(), loc

    def pose(self, actor, my_hip):
        """Đặt matrix_basis cho mọi xương của rig theo một khung bake."""
        Mobj, R0, loc0 = self.object_matrix(actor)
        R0i = R0.inverted()
        rz3 = RZ.to_3x3(); rz3i = rz3.inverted()
        J = actor["joints"]
        delta = {}
        for k, v in J.items():
            delta[k] = R0i @ t2b_quat(v["q"])
        # dịch chậu (nhún, ngồi) theo tỉ lệ chiều cao hông
        off = Vector((0, 0, 0))
        if "pelvis" in J:
            pl = R0i @ (t2b_vec(J["pelvis"]["p"]) - loc0)
            off = (pl - Vector((0, 0, my_hip))) * (self.hip_mh / max(my_hip, 1e-3))
        self.apply_deltas(delta, off / self.bind.to_scale().z)
        return Mobj

    def relaxed(self, arm_out_deg=13, elbow_deg=10):
        """Tư thế đứng tự nhiên (tay buông sát thân) cho ảnh nghiệm thu."""
        d = {}
        for s, sg in (("L", 1), ("R", -1)):
            up = Matrix.Rotation(math.radians(arm_out_deg) * sg, 3, "Y")
            d[f"upperArm{s}"] = up
            d[f"elbow{s}"] = up @ Matrix.Rotation(math.radians(elbow_deg), 3, "X")
            d[f"hand{s}"] = d[f"elbow{s}"]
            for k in ("thumb", "finger0", "finger1", "finger2", "finger3"):
                d[f"{k}{s}"] = d[f"hand{s}"] @ Matrix.Rotation(math.radians(12), 3, "X")
                d[f"{k}{s}_2"] = d[f"hand{s}"] @ Matrix.Rotation(math.radians(25), 3, "X")
        self.apply_deltas(d, Vector((0, 0, 0)))

    def curl_fingers(self, base=8, mid=15, tip=11, thumb=6):
        """Ngón tay khép tự nhiên (vòng 5: tay xòe cứng kiểu A-pose). Trục X cục bộ của xương ngón MakeHuman
        là trục gập (đã thử X/Z trên A11). Ngón út gập hơn ngón trỏ một chút như bàn tay thả lỏng thật."""
        for s in ("L", "R"):
            for f in range(1, 6):
                for seg, ang in ((1, base), (2, mid), (3, tip)):
                    pb = self.rig.pose.bones.get(f"finger{f}-{seg}.{s}")
                    if pb is None:
                        continue
                    a = thumb if f == 1 else ang * (1 + 0.12 * (f - 2))
                    pb.rotation_mode = "XYZ"
                    pb.rotation_euler.x += math.radians(a)

    def apply_deltas(self, delta, off):
        rz3 = RZ.to_3x3(); rz3i = rz3.inverted()
        pose_mat = {}
        pbs = self.rig.pose.bones
        for b in self.bones:
            nm = b.name
            rest = self.rest[nm]
            if b.parent:
                pn = b.parent.name
                chain = pose_mat[pn] @ self.rest[pn].inverted() @ rest
            else:
                chain = rest.copy()
            m = MAP.get(nm)
            if m and m[0] in delta:
                T = rz3i @ delta[m[0]] @ self.A.get(nm, Matrix.Identity(3)) @ rz3 @ rest.to_3x3()
                head = chain.to_translation()
                if nm == "root":
                    head = rest.to_translation() + rz3i @ off
                P = T.to_4x4(); P.translation = head
                pose_mat[nm] = P
                pbs[nm].matrix_basis = chain.inverted() @ P
            else:
                pose_mat[nm] = chain
                pbs[nm].matrix_basis = Matrix.Identity(4)
