"""Faz 4b — gerçek ağlarla kol-gövde içe geçmesi (build_clips push_out için).

Gövde vekili (build_clips._torso_proxy) kemiklerle katı taşınır ve kıyafet kalınlığını tahmin eder; explain,
point_board ve kadında talk_1'de Unity'de 15-27 mm içe geçme kalıyordu. Bu modül iki öğretmenin .blend'lerini
(LOD0 Body/Outfit/Headscarf + iskelet, kol yardımcı kemikleri dahil) sahneye kopyalar, klip karesini iki
iskelete uygular, deri bağlı ağları değerlendirir ve check_clips.py / TeacherPenetrationTests ile aynı ölçüyü
alır: ön kol/el köşesinin en yakın dışa bakan gövde yüzeyine işaretli uzaklığı. Sonuç, avuç merkezinin itilmesi
gereken vektördür (taraf başına, iki öğretmenin en büyüğü).
"""
import os
import shutil
import tempfile

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import apose

P = "mixamorig:"
ARM_KEYS = ("ForeArm", "Hand")
TORSO_KEYS = ("Spine", "Hips", "Neck", "Head")
PARTS = ("Body", "Outfit", "Headscarf")
CLEAR = 0.003          # köşe yüzeyden en az bu kadar dışarıda kalsın (ölçü eşiği 5 mm)
# Klipler erkek iskeletinde yazılır; kadına Unity Humanoid kas eşlemesiyle geçer ve
# orada sağ önkol bu yerel-dönüş kopyasından 2-7 mm daha içeride kalır (CI ölçümü).
# Kadın için pay bu farkı karşılayacak kadar büyük tutulur.
EXTRA_CLEAR = {"TeacherFemale": 0.010}


class Character:
    def __init__(self, blend_path, tag):
        tmp = os.path.join(tempfile.mkdtemp(prefix="pen_"), os.path.basename(blend_path))
        shutil.copy(blend_path, tmp)                 # çalışılan dosyadan doğrudan eklenemez
        with bpy.data.libraries.load(tmp, link=False) as (src, dst):
            dst.objects = list(src.objects)
        names = list(dst.objects and [o.name for o in dst.objects])
        col = bpy.data.collections.new("pen_" + tag)
        bpy.context.scene.collection.children.link(col)
        self.rig = None
        self.meshes = []
        for o in dst.objects:
            if o is None:
                continue
            col.objects.link(o)
            if o.type == 'ARMATURE':
                self.rig = o
        for o in dst.objects:
            if o is None or o.type != 'MESH':
                continue
            base = o.name.split(".")[0]
            if base in PARTS and not base.endswith("_LOD1"):
                self.meshes.append(o)
            else:
                o.hide_viewport = True              # değerlendirilmesin (hız)
        del names
        self.tag = tag
        self.fwd_bias = 0.8
        self.clear = CLEAR + EXTRA_CLEAR.get(tag, 0.0)
        self.cls = {}
        for o in self.meshes:
            gname = {g.index: g.name for g in o.vertex_groups}
            c = []
            for v in o.data.vertices:
                best, bw = "", 0.0
                for g in v.groups:
                    if g.weight > bw:
                        best, bw = gname.get(g.group, ""), g.weight
                s = best[len(P):] if best.startswith(P) else best
                k = ""
                for side in ("Left", "Right"):
                    if any(s.startswith(side + a) for a in ARM_KEYS):
                        k = side
                if not k and any(s.startswith(t) for t in TORSO_KEYS):
                    k = "T"
                c.append(k)
            self.cls[o.name] = np.array(c)

    def pose(self, bones, q):
        qq = apose.to_current(self.rig, bones, q[None].astype(np.float64))[0]
        for i, b in enumerate(bones):
            pb = self.rig.pose.bones.get(b)
            if pb is not None:
                pb.rotation_mode = 'QUATERNION'
                pb.rotation_quaternion = qq[i]
                pb.location = (0, 0, 0)

    def snapshot(self):
        """Gövde üçgenleri (BVH), köşe normalleri (Unity testi gibi üçgen içinde ara değerlenir) ve kol köşeleri."""
        dg = bpy.context.evaluated_depsgraph_get()
        tverts, tnrm, ttris, arm = [], [], [], {"Left": [], "Right": []}
        self.pinfo = []
        for o in self.meshes:
            ev = o.evaluated_get(dg)
            m = ev.to_mesh()
            n = len(m.vertices)
            co = np.empty(n * 3)
            nr = np.empty(n * 3)
            m.vertices.foreach_get("co", co)
            m.vertices.foreach_get("normal", nr)
            m.calc_loop_triangles()
            tri = np.empty(len(m.loop_triangles) * 3, np.int64)
            m.loop_triangles.foreach_get("vertices", tri)
            ev.to_mesh_clear()
            co, nr, tri = co.reshape(-1, 3), nr.reshape(-1, 3), tri.reshape(-1, 3)
            mw = np.array(o.matrix_world)
            co = co @ mw[:3, :3].T + mw[:3, 3]
            nr = nr @ np.linalg.inv(mw[:3, :3])
            nr /= np.maximum(np.linalg.norm(nr, axis=1, keepdims=True), 1e-9)
            cls = self.cls[o.name]
            if len(cls) != len(co):
                continue
            c = cls[tri]
            keep = ~(np.any((c == "Left") | (c == "Right"), 1) | np.all(c == "", 1))
            base = sum(len(v) for v in tverts)
            tverts.append(co)
            tnrm.append(nr)
            ttris.append(tri[keep] + base)
            tag = o.name.split(".")[0]
            self.pinfo.extend((tag, "".join(sorted(set(r)))) for r in c[keep])
            for side in arm:
                arm[side].append(co[cls == side])
        V = np.concatenate(tverts)
        self.N = np.concatenate(tnrm)
        self.T = np.concatenate(ttris)
        self.V = V
        bvh = BVHTree.FromPolygons(V.tolist(), self.T.tolist())
        return bvh, {s: np.concatenate(v) if v else np.zeros((0, 3)) for s, v in arm.items()}

    def normal_at(self, loc, ti):
        """Üçgen ti içinde loc noktasındaki ara değerli köşe normali."""
        a, b, c = self.V[self.T[ti]]
        v0, v1, v2 = b - a, c - a, np.asarray(loc) - a
        d00, d01, d11 = v0.dot(v0), v0.dot(v1), v1.dot(v1)
        d20, d21 = v2.dot(v0), v2.dot(v1)
        den = d00 * d11 - d01 * d01
        if den < 1e-18:
            w = np.array([1.0, 1.0, 1.0]) / 3
        else:
            v = (d11 * d20 - d01 * d21) / den
            u = (d00 * d21 - d01 * d20) / den
            w = np.clip(np.array([1.0 - v - u, v, u]), 0.0, 1.0)
        n = w @ self.N[self.T[ti]]
        L = np.linalg.norm(n)
        return Vector(n / L) if L > 1e-9 else None

    def needs(self, step=2):
        """{taraf: (itme vektörü, en derin mm)} o anki pozda."""
        bvh, arm = self.snapshot()
        mw = self.rig.matrix_world
        out = {}
        for side, pts in arm.items():
            E = np.array(mw @ self.rig.pose.bones[P + side + "ForeArm"].head)
            Wr = np.array(mw @ self.rig.pose.bones[P + side + "Hand"].head)
            ew = Wr - E
            best = Vector((0, 0, 0))
            deepest = 0.0
            self.where = getattr(self, "where", {})
            for p in pts[::step]:
                loc, _, pi, _ = bvh.find_nearest(Vector(p), 0.05)
                if loc is None:
                    continue
                nrm = self.normal_at(loc, pi)
                if nrm is None:
                    continue
                out_dir = loc - Vector((0.0, 0.0, loc.z))
                if nrm.dot(out_dir) <= 0.0:
                    continue
                sd = (Vector(p) - loc).dot(nrm)
                t = float(np.clip((p - E).dot(ew) / ew.dot(ew), 0.0, 1.0))
                if -sd > deepest:
                    deepest = -sd
                    self.where[side] = (tuple(np.round(p, 3)), round(t, 2), tuple(np.round(nrm, 2)),
                                        tuple(np.round(loc, 3)), self.pinfo[pi])
                need = self.clear - sd
                if need <= 0:
                    continue
                # yana itmek eli kadrajdan çıkarır: itme yönü öne (kameraya) eğilir
                d = (nrm + Vector((0.0, -self.fwd_bias, 0.0))).normalized()
                v = d * (need / max(d.dot(nrm), 0.35) / max(t, 0.4))
                if v.length > best.length:
                    best = v
            if best.length > 0.10:
                best = best.normalized() * 0.10
            out[side] = (best, deepest)
        return out


class Probe:
    """İki öğretmen birden: needs(q) -> {taraf: (en büyük itme, en derin m)}."""

    def __init__(self, blends, bones):
        self.bones = bones
        self.chars = [Character(b, os.path.splitext(os.path.basename(b))[0]) for b in blends]

    def needs(self, q, step=2):
        for c in self.chars:
            c.pose(self.bones, q)
        bpy.context.view_layer.update()
        out = {}
        for c in self.chars:
            for side, (v, d) in c.needs(step).items():
                ov, od = out.get(side, (Vector((0, 0, 0)), 0.0))
                out[side] = (v if v.length > ov.length else ov, max(d, od))
        return out

    def depth(self, q):
        """{öğretmen: en derin m} (rapor)."""
        for c in self.chars:
            c.pose(self.bones, q)
        bpy.context.view_layer.update()
        out = {}
        for c in self.chars:
            c.where = {}
            out[c.tag] = max(d for _, d in c.needs(1).values())
            if os.environ.get("PEN_DEBUG"):
                print("  PEN", c.tag, round(1000 * out[c.tag], 1), c.where)
        return out
