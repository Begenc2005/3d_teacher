"""Faz 5c — göz oturuşu ölçümü (Unity TeacherEyeTests ile aynı tanımlar), dinlenme pozunda.

blender -b Art/Characters/<Ad>/<Ad>.blend -P Tools/blender/eye_check.py -- <Ad>

Göz başına:
  iris_uv, iris_r_uv : Misc (LOD0) / SkinMisc (LOD1) dokusunda koyu diskin (iris + göz bebeği) merkezi ve
                       eşdeğer yarıçapı; TeacherEyeTests.Iris sabitleri buradan (iki öğretmende aynı yerleşim)
  cov                : (iris üstü - üst kapak kenarı) / iris çapı. Kapak kenarı: iris sütunundaki (merkezin
                       ±yarı yarıçapı) deri köşelerinde göz merkezini içeren en büyük düşey boşluğun üstü
  clear_mm           : kapak kenarındaki en öndeki köşenin göz yüzeyinin aynı noktasından önde olduğu mesafe
  ratio              : göz küresi çapı / yüz genişliği (göz hizası ±1 cm, göz merkezinin 3,5 cm önü)
Blender: -Y ileri, +Z yukarı. Unity'de aynı ölçüler baş kemiğinin bağlama uzayında alınır.
"""
import bpy, numpy as np, sys, json
who = sys.argv[sys.argv.index("--")+1]
rig = bpy.data.objects["Armature"]
res = {}
def tex(name):
    im = bpy.data.images.load("/home/user/3d_teacher/Assets/Characters/%s/Textures/%s" % (who, name))
    W, H = im.size
    return np.array(im.pixels[:]).reshape(H, W, 4)[:, :, :3].mean(2) * 255, W, H   # row 0 = v 0
def mesh(o):
    mw = np.array(o.matrix_world)
    co = np.array([v.co for v in o.data.vertices]) @ mw[:3,:3].T + mw[:3,3]
    uvl = o.data.uv_layers.active.data
    tris = []; tuv = []; mats = []
    o.data.calc_loop_triangles()
    for t in o.data.loop_triangles:
        tris.append(list(t.vertices)); tuv.append([list(uvl[l].uv) for l in t.loops]); mats.append(t.material_index)
    return co, np.array(tris), np.array(tuv), np.array(mats)
def bary_pts(uvq, co, tris, tuv):
    out = []
    for q in uvq:
        a, b, c = tuv[:,0], tuv[:,1], tuv[:,2]
        v0, v1, v2 = b-a, c-a, q-a
        d00=(v0*v0).sum(1); d01=(v0*v1).sum(1); d11=(v1*v1).sum(1); d20=(v2*v0).sum(1); d21=(v2*v1).sum(1)
        den = d00*d11-d01*d01; den[den==0]=1e-12
        v=(d11*d20-d01*d21)/den; w=(d00*d21-d01*d20)/den; u=1-v-w
        ok = (u>=-1e-6)&(v>=-1e-6)&(w>=-1e-6)
        if not ok.any(): out.append(None); continue
        i = np.argmax(ok)
        p = u[i]*co[tris[i,0]] + v[i]*co[tris[i,1]] + w[i]*co[tris[i,2]]
        out.append(p)
    return out
for suf, texname, skinmat in (("", "%s_LOD0_Misc_BaseColor.png", "_Skin"), ("_LOD1", "%s_LOD1_SkinMisc_BaseColor.png", "_SkinMisc")):
    img, W, H = tex(texname % who)
    eyes = bpy.data.objects["Eyes"+suf]; head = bpy.data.objects["Head"+suf]
    eco, etris, etuv, _ = mesh(eyes)
    hco, htris, htuv, hm = mesh(head)
    skinidx = [i for i, m in enumerate(head.data.materials) if m.name.endswith(skinmat)]
    skin = hco[np.unique(htris[np.isin(hm, skinidx)])]
    for side, bone in (("L","mixamorig:LeftEye"),("R","mixamorig:RightEye")):
        c = np.array(rig.matrix_world @ rig.data.bones[bone].head_local)
        sel = np.sign(eco[etris[:,0],0]) == np.sign(c[0])
        tr, tu = etris[sel], etuv[sel]
        uvall = tu.reshape(-1,2)
        lo, hi = uvall.min(0), uvall.max(0)
        x0,x1 = int(lo[0]*W), int(hi[0]*W)+1; y0,y1 = int(lo[1]*H), int(hi[1]*H)+1
        # koyu disk = iris + göz bebeği (parlaklık < 85)
        sub = img[y0:y1, x0:x1]
        dark = sub < 85
        ys, xs = np.nonzero(dark)
        # merkeze 0,09 UV'den yakın koyu pikseller (yinelemeli)
        cu = np.array([xs.mean(), ys.mean()])
        for _ in range(5):
            d = np.hypot(xs-cu[0], ys-cu[1]); k = d < 0.09*W
            cu = np.array([xs[k].mean(), ys[k].mean()])
        area = k.sum(); r_px = np.sqrt(area/np.pi)
        cuv = np.array([(x0+cu[0]+0.5)/W, (y0+cu[1]+0.5)/H]); ruv = r_px / W
        ang = np.linspace(0, 2*np.pi, 72, endpoint=False)
        ring = bary_pts([cuv + ruv*np.array([np.cos(a), np.sin(a)]) for a in ang], eco, tr, tu)
        ring = np.array([p for p in ring if p is not None])
        cen = bary_pts([cuv], eco, tr, tu)[0]
        top = ring[:,2].max(); bot = ring[:,2].min(); r3 = (top-bot)/2
        ev = eco[np.unique(tr)]
        diam = ev[:,0].max()-ev[:,0].min()
        # iris sütununda göz açıklığı
        rel = skin - cen
        col = skin[(np.abs(rel[:,0]) < 0.5*r3) & (skin[:,1] < c[1]) & (np.abs(rel[:,2]) < 3*r3)]
        zs = np.sort(col[:,2]); gaps = np.diff(zs)
        okg = (zs[:-1] < cen[2]+r3) & (zs[1:] > cen[2]-r3)
        i = np.argmax(np.where(okg, gaps, 0)); low, up = zs[i], zs[i+1]
        cov = (top - up)/(top-bot)
        # üst kapak kenarı köşeleri: [up, up + 1,5 mm]
        mv = col[(col[:,2] >= up-1e-6) & (col[:,2] < up+0.0015)]
        # kapak kenarı göz yüzeyinin önünde mi (aynı x, z)
        def eye_front(q):
            a,b,cc = ev_t[:,0], ev_t[:,1], ev_t[:,2]
            v0,v1,v2 = b-a, cc-a, q-a
            d00=(v0*v0).sum(1); d01=(v0*v1).sum(1); d11=(v1*v1).sum(1); d20=(v2*v0).sum(1); d21=(v2*v1).sum(1)
            den=d00*d11-d01*d01; den[den==0]=1e-12
            v=(d11*d20-d01*d21)/den; w=(d00*d21-d01*d20)/den; u=1-v-w
            ok=(u>=0)&(v>=0)&(w>=0)
            if not ok.any(): return None
            yy = u*eco[tr[:,0],1]+v*eco[tr[:,1],1]+w*eco[tr[:,2],1]
            return -yy[ok].min()
        ev_t = eco[tr][:,:,[0,2]]
        cl=[]
        for p in mv:
            f = eye_front(p[[0,2]])
            if f is not None: cl.append(-p[1]-f)
        band = skin[(np.abs(skin[:,2]-c[2]) < 0.01) & (skin[:,1] < c[1] + 0.035)]
        fw = band[:,0].max()-band[:,0].min()
        res[(suf or "_LOD0")+side] = dict(iris_uv=[round(float(x),5) for x in cuv], iris_r_uv=round(float(ruv),5),
            iris_r_mm=round(r3*1e3,2), cov=round(float(cov),3), lid_up_minus_cen_mm=round((up-cen[2])*1e3,2),
            eye_diam_mm=round(diam*1e3,2), face_w_mm=round(fw*1e3,1),
            ratio=round(diam/fw,4), clear_mm=[round(min(cl)*1e3,2), round(max(cl)*1e3,2), len(cl)], cen_minus_bone_mm=[round(x*1e3,2) for x in (cen-c)])
print("EYE4", who); [print("EYE4", k, json.dumps(v)) for k,v in res.items()]
