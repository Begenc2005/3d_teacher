using System.Collections.Generic;
using UnityEngine;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 7c: kol ağzı (ceket kolu / elbise kolu ağzı), astar ve gömlek manşeti ölçümü.
    ///  - Kol ağzı halkası: kıyafet ağında (astar/manşet yamalarına eşlenen üçgenler hariç) ön kol/el ağırlıklı, bileğe
    ///    9 cm'den yakın sınır halkalarının en genişi (düğme halkaları küçük). Erkekte astar ve manşet köşeleri kumaş
    ///    atlasındaki iki düz renk yamasından tanınır (Tools/blender/sleeve_patches.py ile aynı UV dikdörtgenleri).
    ///  - Bileğe bağlılık: halka, astar ve manşet köşelerinin bileğe (en uçtaki ön kol kemiği = ForeArmTwist yardımcısı,
    ///    bilek eklemi çerçevesi) katı bağlı olsalardı bulunacakları yerden uzaklığı; "manşet bilekle birlikte hareket
    ///    eder, havada kalmaz".
    ///  - Kol içinde kalma: astar/manşet köşeleri kol ağzı düzleminin önüne geçmez ve düzleme izdüşümleri halkanın
    ///    içinde kalır ("ceket kolunun dışına taşmaz").
    /// Köşeler telefondaki gibi kalite ayarındaki kemik sayısıyla CPU'da derilenir (WristProbe ile aynı kural).
    /// </summary>
    internal sealed class SleeveProbe
    {
        // sleeve_patches.py: (u0, v0, u1, v1)
        internal static readonly Rect PatchLining = Rect.MinMaxRect(0.915f, 0.645f, 0.955f, 0.685f);
        internal static readonly Rect PatchShirt = Rect.MinMaxRect(0.915f, 0.585f, 0.955f, 0.625f);

        internal sealed class Sample
        {
            public float Drift;      // m, en kötü köşe
            public float Outside;    // m, halkanın dışına taşma (izdüşüm)
            public float Ahead;      // m, kol ağzı düzleminin önüne geçme
            public string DriftWhat = "";
        }

        internal sealed class Side
        {
            public string Name;
            public Transform Fore, Hand, Twist;
            public Matrix4x4 TwistBind;
            public int[] Mouth;          // sıralı halka (temsilci köşeler)
            public int[] Inner;          // astar + manşet
            public bool[] OnMouth;       // Inner'da kol ağzı halkasıyla çakışan (astarın dış kenarı): taşma ölçülmez
            public int[] Attached;       // halka + astar + manşet
            public Vector3[] AttachedBind;
            public int LiningCount, ShirtCount;
            public float MouthRadius;
        }

        private readonly SkinnedMeshRenderer _smr;
        private readonly Vector3[] _v;
        private readonly BoneWeight1[] _w;
        private readonly int[] _start, _count;
        private readonly List<Side> _sides = new List<Side>();

        public IReadOnlyList<Side> Sides => _sides;
        public SkinnedMeshRenderer Renderer => _smr;

        public SleeveProbe(GameObject root)
        {
            var animator = root.GetComponentInChildren<Animator>();
            foreach (SkinnedMeshRenderer s in root.GetComponentsInChildren<SkinnedMeshRenderer>(false))
            {
                if (s.name.StartsWith("Outfit") && s.sharedMesh != null && s.gameObject.activeInHierarchy)
                {
                    _smr = s;
                    break;
                }
            }
            if (_smr == null)
            {
                return;
            }
            Mesh mesh = _smr.sharedMesh;
            _v = mesh.vertices;
            Vector2[] uv = mesh.uv;
            int[] tris = mesh.triangles;
            var bpv = mesh.GetBonesPerVertex();
            _w = mesh.GetAllBoneWeights().ToArray();
            _start = new int[_v.Length];
            _count = new int[_v.Length];
            int acc = 0;
            for (int i = 0; i < _v.Length; i++)
            {
                _start[i] = acc;
                _count[i] = bpv[i];
                acc += bpv[i];
            }
            Matrix4x4 l2w = _smr.transform.localToWorldMatrix;
            Transform[] bones = _smr.bones;
            Matrix4x4[] bp = mesh.bindposes;

            // konumla birleştirilmiş köşeler (UV dikişlerinde bölünen köşeler aynı)
            var weld = new int[_v.Length];
            var key = new Dictionary<Vector3Int, int>();
            var rep = new List<int>();
            for (int i = 0; i < _v.Length; i++)
            {
                Vector3Int k = Vector3Int.RoundToInt(_v[i] * 10000f);
                if (!key.TryGetValue(k, out int id))
                {
                    id = rep.Count;
                    key[k] = id;
                    rep.Add(i);
                }
                weld[i] = id;
            }
            bool InPatch(int i, Rect r) => uv != null && uv.Length > i && r.Contains(uv[i]);
            var edgeCount = new Dictionary<long, int>();
            for (int t = 0; t < tris.Length; t += 3)
            {
                int a = tris[t], b = tris[t + 1], c = tris[t + 2];
                bool patch = (InPatch(a, PatchLining) || InPatch(a, PatchShirt)) &&
                             (InPatch(b, PatchLining) || InPatch(b, PatchShirt)) &&
                             (InPatch(c, PatchLining) || InPatch(c, PatchShirt));
                if (patch)
                {
                    continue;
                }
                foreach ((int p, int q) in new[] { (a, b), (b, c), (c, a) })
                {
                    int x = weld[p], y = weld[q];
                    long e = x < y ? ((long)x << 32) | (uint)y : ((long)y << 32) | (uint)x;
                    edgeCount[e] = edgeCount.TryGetValue(e, out int n) ? n + 1 : 1;
                }
            }

            foreach (string side in new[] { "Left", "Right" })
            {
                Transform fore = animator.GetBoneTransform(side == "Left" ? HumanBodyBones.LeftLowerArm : HumanBodyBones.RightLowerArm);
                Transform hand = animator.GetBoneTransform(side == "Left" ? HumanBodyBones.LeftHand : HumanBodyBones.RightHand);
                if (fore == null || hand == null)
                {
                    continue;
                }
                int foreIdx = System.Array.IndexOf(bones, fore), handIdx = System.Array.IndexOf(bones, hand);
                if (foreIdx < 0 || handIdx < 0)
                {
                    continue;
                }
                Vector3 E = (l2w * bp[foreIdx].inverse).GetColumn(3);
                Vector3 W = (l2w * bp[handIdx].inverse).GetColumn(3);
                Vector3 dir = (W - E).normalized;
                var armBones = new HashSet<int>();
                for (int i = 0; i < bones.Length; i++)
                {
                    if (bones[i] == null)
                    {
                        continue;
                    }
                    string n = bones[i].name.StartsWith(ArmHelperBones.Prefix) ? bones[i].name.Substring(ArmHelperBones.Prefix.Length) : bones[i].name;
                    if (n.StartsWith(side + "ForeArm") || n.StartsWith(side + "Hand"))
                    {
                        armBones.Add(i);
                    }
                }
                bool Arm(int i)
                {
                    float s = 0f;
                    for (int b = 0; b < _count[i]; b++)
                    {
                        BoneWeight1 bw = _w[_start[i] + b];
                        if (armBones.Contains(bw.boneIndex))
                        {
                            s += bw.weight;
                        }
                    }
                    return s > 0.5f;
                }
                bool Near(int i) => (l2w.MultiplyPoint3x4(_v[i]) - W).magnitude < 0.09f;

                // sınır kenarları -> halkalar
                var adj = new Dictionary<int, List<int>>();
                foreach (KeyValuePair<long, int> kv in edgeCount)
                {
                    if (kv.Value != 1)
                    {
                        continue;
                    }
                    int x = (int)(kv.Key >> 32), y = (int)(kv.Key & 0xffffffff);
                    if (!(Arm(rep[x]) && Arm(rep[y]) && Near(rep[x]) && Near(rep[y])))
                    {
                        continue;
                    }
                    if (!adj.ContainsKey(x))
                    {
                        adj[x] = new List<int>();
                    }
                    if (!adj.ContainsKey(y))
                    {
                        adj[y] = new List<int>();
                    }
                    adj[x].Add(y);
                    adj[y].Add(x);
                }
                var seen = new HashSet<int>();
                List<int> best = null;
                float bestR = 0f;
                foreach (int v0 in adj.Keys)
                {
                    if (seen.Contains(v0))
                    {
                        continue;
                    }
                    var loop = new List<int> { v0 };
                    seen.Add(v0);
                    int prev = -1, cur = v0;
                    while (true)
                    {
                        int next = -1;
                        foreach (int o in adj[cur])
                        {
                            if (o != prev && !seen.Contains(o))
                            {
                                next = o;
                                break;
                            }
                        }
                        if (next < 0)
                        {
                            break;
                        }
                        seen.Add(next);
                        loop.Add(next);
                        prev = cur;
                        cur = next;
                    }
                    if (loop.Count < 12)
                    {
                        continue;
                    }
                    Vector3 o0 = Vector3.zero;
                    foreach (int id in loop)
                    {
                        o0 += l2w.MultiplyPoint3x4(_v[rep[id]]);
                    }
                    o0 /= loop.Count;
                    float r = 0f;
                    foreach (int id in loop)
                    {
                        r += Vector3.ProjectOnPlane(l2w.MultiplyPoint3x4(_v[rep[id]]) - o0, dir).magnitude;
                    }
                    r /= loop.Count;
                    if (r > bestR)
                    {
                        bestR = r;
                        best = loop;
                    }
                }
                if (best == null)
                {
                    continue;
                }
                var sd = new Side { Name = side, Fore = fore, Hand = hand, MouthRadius = bestR };
                sd.Mouth = best.ConvertAll(id => rep[id]).ToArray();
                var inner = new List<int>();
                for (int i = 0; i < _v.Length; i++)
                {
                    if (!Near(i) || !Arm(i))
                    {
                        continue;
                    }
                    if (InPatch(i, PatchLining))
                    {
                        inner.Add(i);
                        sd.LiningCount++;
                    }
                    else if (InPatch(i, PatchShirt))
                    {
                        inner.Add(i);
                        sd.ShirtCount++;
                    }
                }
                sd.Inner = inner.ToArray();
                sd.OnMouth = new bool[sd.Inner.Length];
                for (int j = 0; j < sd.Inner.Length; j++)
                {
                    foreach (int m in sd.Mouth)
                    {
                        if ((_v[m] - _v[sd.Inner[j]]).sqrMagnitude < 1e-6f)
                        {
                            sd.OnMouth[j] = true;
                            break;
                        }
                    }
                }
                var att = new List<int>(sd.Mouth);
                att.AddRange(inner);
                sd.Attached = att.ToArray();
                sd.AttachedBind = new Vector3[sd.Attached.Length];
                for (int j = 0; j < sd.Attached.Length; j++)
                {
                    sd.AttachedBind[j] = l2w.MultiplyPoint3x4(_v[sd.Attached[j]]);
                }
                Transform twist = null;
                foreach (Transform t in root.GetComponentsInChildren<Transform>(true))
                {
                    if (t.name == ArmHelperBones.Prefix + side + "ForeArmTwist")
                    {
                        twist = t;
                        break;
                    }
                }
                sd.Twist = twist != null ? twist : fore;
                int ti = System.Array.IndexOf(bones, sd.Twist);
                sd.TwistBind = ti >= 0 ? l2w * bp[ti].inverse : sd.Twist.localToWorldMatrix;
                _sides.Add(sd);
            }
        }

        /// <summary>Şu anki pozda (en büyük k ağırlıkla) köşelerin dünya konumları.</summary>
        internal Vector3[] Pose(int[] verts, int k)
        {
            Transform[] bones = _smr.bones;
            Matrix4x4[] bp = _smr.sharedMesh.bindposes;
            var m = new Matrix4x4[bones.Length];
            for (int i = 0; i < bones.Length; i++)
            {
                m[i] = bones[i] != null ? bones[i].localToWorldMatrix * bp[i] : _smr.transform.localToWorldMatrix;
            }
            var output = new Vector3[verts.Length];
            for (int j = 0; j < verts.Length; j++)
            {
                int i = verts[j];
                int c = Mathf.Min(_count[i], k);
                float ws = 0f;
                Vector3 p = Vector3.zero;
                for (int b = 0; b < c; b++)
                {
                    BoneWeight1 bw = _w[_start[i] + b];
                    p += bw.weight * m[bw.boneIndex].MultiplyPoint3x4(_v[i]);
                    ws += bw.weight;
                }
                output[j] = ws > 1e-6f ? p / ws : _smr.transform.localToWorldMatrix.MultiplyPoint3x4(_v[i]);
            }
            return output;
        }

        /// <summary>Halkanın (Newell) normali, ele doğru.</summary>
        internal static (Vector3 o, Vector3 n) Plane(Vector3[] ring, Vector3 towardHand)
        {
            Vector3 o = Vector3.zero, n = Vector3.zero;
            for (int i = 0; i < ring.Length; i++)
            {
                o += ring[i];
                n += Vector3.Cross(ring[i], ring[(i + 1) % ring.Length]);
            }
            o /= ring.Length;
            n = n.normalized;
            if (Vector3.Dot(n, towardHand) < 0f)
            {
                n = -n;
            }
            return (o, n);
        }

        public List<(Side side, Sample s)> Measure(int skinBones)
        {
            var output = new List<(Side, Sample)>();
            foreach (Side sd in _sides)
            {
                var r = new Sample();
                Vector3[] att = Pose(sd.Attached, skinBones);
                Matrix4x4 carry = sd.Twist.localToWorldMatrix * sd.TwistBind.inverse;
                for (int j = 0; j < att.Length; j++)
                {
                    float d = (att[j] - carry.MultiplyPoint3x4(sd.AttachedBind[j])).magnitude;
                    if (d > r.Drift)
                    {
                        r.Drift = d;
                        r.DriftWhat = j < sd.Mouth.Length ? "kol ağzı" : "astar/manşet";
                    }
                }
                if (sd.Inner.Length > 0)
                {
                    var ring = new Vector3[sd.Mouth.Length];
                    System.Array.Copy(att, ring, ring.Length);
                    (Vector3 o, Vector3 n) = Plane(ring, sd.Hand.position - sd.Fore.position);
                    Vector3 u = Vector3.ProjectOnPlane(ring[0] - o, n).normalized;
                    Vector3 w = Vector3.Cross(n, u);
                    var poly = new Vector2[ring.Length];
                    for (int i = 0; i < ring.Length; i++)
                    {
                        Vector3 d = ring[i] - o;
                        poly[i] = new Vector2(Vector3.Dot(d, u), Vector3.Dot(d, w));
                    }
                    for (int j = sd.Mouth.Length; j < att.Length; j++)
                    {
                        if (sd.OnMouth[j - sd.Mouth.Length])
                        {
                            continue;
                        }
                        Vector3 d = att[j] - o;
                        r.Ahead = Mathf.Max(r.Ahead, Vector3.Dot(d, n));
                        var p = new Vector2(Vector3.Dot(d, u), Vector3.Dot(d, w));
                        if (!Inside(poly, p))
                        {
                            r.Outside = Mathf.Max(r.Outside, EdgeDistance(poly, p));
                        }
                    }
                }
                output.Add((sd, r));
            }
            return output;
        }

        internal static bool Inside(Vector2[] poly, Vector2 p)
        {
            bool c = false;
            for (int i = 0, j = poly.Length - 1; i < poly.Length; j = i++)
            {
                if ((poly[i].y > p.y) != (poly[j].y > p.y) &&
                    p.x < (poly[j].x - poly[i].x) * (p.y - poly[i].y) / (poly[j].y - poly[i].y) + poly[i].x)
                {
                    c = !c;
                }
            }
            return c;
        }

        internal static float EdgeDistance(Vector2[] poly, Vector2 p)
        {
            float best = float.MaxValue;
            for (int i = 0, j = poly.Length - 1; i < poly.Length; j = i++)
            {
                Vector2 a = poly[j], b = poly[i], ab = b - a;
                float t = Mathf.Clamp01(Vector2.Dot(p - a, ab) / Mathf.Max(ab.sqrMagnitude, 1e-12f));
                best = Mathf.Min(best, (a + t * ab - p).magnitude);
            }
            return best;
        }
    }
}
