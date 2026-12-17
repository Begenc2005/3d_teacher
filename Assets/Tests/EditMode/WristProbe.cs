using System.Collections.Generic;
using UnityEngine;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 7c: bilek ölçümü (çalışma anındaki kemik dönüşlerinden; bağlama pozuna göre).
    ///  - Fleksiyon/ekstansiyon ve radyal/ulnar sapma geometrik: ön kol yönünün (dirsek→bilek) elin kendi çerçevesindeki
    ///    (bilek→orta parmak kökü = Y, serçe→işaret kökü = yan, ikisine dik = avuç/sırt) açısı, bağlama pozundakinden
    ///    farkı. Burulmanın nerede (ön kol/el) olduğundan bağımsızdır.
    ///  - Burulma: el kemiğinin kendi ekseni etrafında, en uçtaki ön kol kemiğine (ForeArmTwist yardımcısı; yoksa ön kol)
    ///    göre dönüşü (bağlama pozuna göre). "Ön kol" burulması (el ile ön kol arası) ayrıca raporlanır.
    ///  - Kol ağzı ayrılması: kıyafetin bilekteki ağız halkasının (bağlama pozunda bilek ekleminin 0-2,5 cm gerisi, 7 cm
    ///    içinde) her köşesinin en yakın bilek/el derisi köşesine (eklemin 5 cm gerisi..4 cm ötesi) uzaklığının bağlama
    ///    pozuna göre artışı; köşelerin %90'ı bu değerin altında kalır ("halka elden ayrılıp havada durmasın"). Ayrıca
    ///    manşet halkası merkezinin bilek ekleminden kayması. Köşeler telefondaki gibi kalite ayarındaki kemik sayısıyla
    ///    (en büyük k ağırlık, yeniden normalize) CPU'da derilenir: GPU derisiyle aynı kural.
    /// </summary>
    internal sealed class WristProbe
    {
        internal sealed class Sample
        {
            public float Flex, Dev, Twist, ForeTwist, CuffGap, CuffDrift, CuffGap2;
        }

        private sealed class SkinSet
        {
            public SkinnedMeshRenderer Smr;
            public int[] Verts;
            public Vector3[] V;
            public BoneWeight1[] Weights;
            public int[] Start, Count;
        }

        private sealed class Side
        {
            public string Name;
            public Transform Fore, Twist, Hand, Mid, Index, Pinky;
            public Quaternion RestTwistHand, RestForeHand;
            public float Flex0, Dev0, Drift0;
            public readonly List<SkinSet> Cuff = new List<SkinSet>();
            public readonly List<SkinSet> Skin = new List<SkinSet>();
            public readonly List<SkinSet> Mouth = new List<SkinSet>();
            public float[] MouthD0;
        }

        private readonly List<Side> _sides = new List<Side>();
        private readonly Dictionary<Transform, Matrix4x4> _bind = new Dictionary<Transform, Matrix4x4>();

        public int SideCount => _sides.Count;
        public int CuffVertexCount { get; private set; }

        public WristProbe(GameObject root)
        {
            var animator = root.GetComponentInChildren<Animator>();
            foreach (SkinnedMeshRenderer smr in root.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                Mesh mesh = smr.sharedMesh;
                if (mesh == null || smr.bones == null)
                {
                    continue;
                }
                Matrix4x4[] bp = mesh.bindposes;
                for (int i = 0; i < smr.bones.Length && i < bp.Length; i++)
                {
                    if (smr.bones[i] != null && !_bind.ContainsKey(smr.bones[i]))
                    {
                        _bind[smr.bones[i]] = smr.transform.localToWorldMatrix * bp[i].inverse;
                    }
                }
            }
            foreach (string side in new[] { "Left", "Right" })
            {
                var s = new Side
                {
                    Name = side,
                    Fore = animator.GetBoneTransform(side == "Left" ? HumanBodyBones.LeftLowerArm : HumanBodyBones.RightLowerArm),
                    Hand = animator.GetBoneTransform(side == "Left" ? HumanBodyBones.LeftHand : HumanBodyBones.RightHand),
                    Mid = animator.GetBoneTransform(side == "Left" ? HumanBodyBones.LeftMiddleProximal : HumanBodyBones.RightMiddleProximal),
                    Index = animator.GetBoneTransform(side == "Left" ? HumanBodyBones.LeftIndexProximal : HumanBodyBones.RightIndexProximal),
                    Pinky = animator.GetBoneTransform(side == "Left" ? HumanBodyBones.LeftLittleProximal : HumanBodyBones.RightLittleProximal),
                };
                if (s.Fore == null || s.Hand == null || s.Mid == null || s.Index == null || s.Pinky == null)
                {
                    continue;
                }
                s.Twist = FindChild(root.transform, ArmHelperBones.Prefix + side + "ForeArmTwist") ?? s.Fore;
                s.RestTwistHand = Quaternion.Inverse(BindRot(s.Twist)) * BindRot(s.Hand);
                s.RestForeHand = Quaternion.Inverse(BindRot(s.Fore)) * BindRot(s.Hand);
                (s.Flex0, s.Dev0) = Angles(side, BindPos(s.Fore), BindPos(s.Hand), BindPos(s.Mid), BindPos(s.Index), BindPos(s.Pinky));
                CollectCuff(root, s);
                _sides.Add(s);
            }
            foreach (Side s in _sides)
            {
                Vector3 wrist = BindPos(s.Hand);
                Vector3 c = Centroid(s.Cuff, null, 0);
                s.Drift0 = (c - wrist).magnitude;
                s.MouthD0 = NearestDistances(Positions(s.Mouth, null, 0), Positions(s.Skin, null, 0));
            }
        }

        private static Transform FindChild(Transform root, string name)
        {
            foreach (Transform t in root.GetComponentsInChildren<Transform>(true))
            {
                if (t.name == name)
                {
                    return t;
                }
            }
            return null;
        }

        private Quaternion BindRot(Transform t)
        {
            if (_bind.TryGetValue(t, out Matrix4x4 m))
            {
                return Quaternion.LookRotation(m.GetColumn(2), m.GetColumn(1));
            }
            return t.rotation;
        }

        private Vector3 BindPos(Transform t) => _bind.TryGetValue(t, out Matrix4x4 m) ? (Vector3)m.GetColumn(3) : t.position;

        /// <summary>(fleksiyon, sapma) derece: ön kol yönünün elin çerçevesindeki açıları. Sol el aynalanır.</summary>
        internal static (float flex, float dev) Angles(string side, Vector3 fore, Vector3 hand, Vector3 mid, Vector3 index, Vector3 pinky)
        {
            Vector3 y = (mid - hand).normalized;
            Vector3 a = Vector3.ProjectOnPlane(index - pinky, y).normalized;
            Vector3 n = side == "Left" ? Vector3.Cross(a, y) : Vector3.Cross(y, a);
            Vector3 f = (hand - fore).normalized;
            float fy = Vector3.Dot(f, y);
            return (Mathf.Atan2(Vector3.Dot(f, n), fy) * Mathf.Rad2Deg, Mathf.Atan2(Vector3.Dot(f, a), fy) * Mathf.Rad2Deg);
        }

        private void CollectCuff(GameObject root, Side s)
        {
            Vector3 wrist = BindPos(s.Hand);
            Vector3 dir = (wrist - BindPos(s.Fore)).normalized;
            foreach (SkinnedMeshRenderer smr in root.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                Mesh mesh = smr.sharedMesh;
                if (mesh == null || !smr.gameObject.activeInHierarchy)
                {
                    continue;
                }
                bool cloth = false, skin = false;
                foreach (Material m in smr.sharedMaterials)
                {
                    if (m == null)
                    {
                        continue;
                    }
                    cloth |= m.name.Contains("Cloth");
                    skin |= m.name.Contains("_Skin");
                }
                if (!cloth && !skin)
                {
                    continue;
                }
                Vector3[] v = mesh.vertices;
                Matrix4x4 l2w = smr.transform.localToWorldMatrix;
                var cuff = new List<int>();
                var mouth = new List<int>();
                var hand = new List<int>();
                for (int i = 0; i < v.Length; i++)
                {
                    Vector3 p = l2w.MultiplyPoint3x4(v[i]);
                    Vector3 d = p - wrist;
                    float along = Vector3.Dot(d, dir);
                    float radial = (d - along * dir).magnitude;
                    if (cloth && along > -0.06f && along < 0.0f && radial < 0.07f)
                    {
                        cuff.Add(i);
                        if (along > -0.025f)
                        {
                            mouth.Add(i);
                        }
                    }
                    else if (skin && along > -0.05f && along < 0.04f && radial < 0.06f)
                    {
                        hand.Add(i);
                    }
                }
                if (cuff.Count > 0)
                {
                    s.Cuff.Add(MakeSet(smr, mesh, v, cuff));
                    CuffVertexCount += cuff.Count;
                }
                if (mouth.Count > 0)
                {
                    s.Mouth.Add(MakeSet(smr, mesh, v, mouth));
                }
                if (hand.Count > 0)
                {
                    s.Skin.Add(MakeSet(smr, mesh, v, hand));
                }
            }
        }

        private static SkinSet MakeSet(SkinnedMeshRenderer smr, Mesh mesh, Vector3[] v, List<int> verts)
        {
            var bpv = mesh.GetBonesPerVertex();
            var all = mesh.GetAllBoneWeights();
            var start = new int[v.Length];
            int acc = 0;
            for (int i = 0; i < v.Length; i++)
            {
                start[i] = acc;
                acc += bpv[i];
            }
            var set = new SkinSet { Smr = smr, Verts = verts.ToArray(), V = new Vector3[verts.Count], Start = new int[verts.Count], Count = new int[verts.Count] };
            set.Weights = all.ToArray();
            for (int j = 0; j < verts.Count; j++)
            {
                set.V[j] = v[verts[j]];
                set.Start[j] = start[verts[j]];
                set.Count[j] = bpv[verts[j]];
            }
            return set;
        }

        /// <summary>Kümelerin merkezi; matrices null ise bağlama pozu, değilse en büyük k ağırlıkla derilmiş.</summary>
        private static Vector3 Centroid(List<SkinSet> sets, Dictionary<SkinnedMeshRenderer, Matrix4x4[]> matrices, int k)
        {
            List<Vector3> pts = Positions(sets, matrices, k);
            Vector3 sum = Vector3.zero;
            foreach (Vector3 p in pts)
            {
                sum += p;
            }
            return pts.Count > 0 ? sum / pts.Count : Vector3.zero;
        }

        /// <summary>Köşe konumları; matrices null ise bağlama pozu, değilse en büyük k ağırlıkla derilmiş.</summary>
        private static List<Vector3> Positions(List<SkinSet> sets, Dictionary<SkinnedMeshRenderer, Matrix4x4[]> matrices, int k)
        {
            var output = new List<Vector3>();
            foreach (SkinSet s in sets)
            {
                Matrix4x4 l2w = s.Smr.transform.localToWorldMatrix;
                Matrix4x4[] m = matrices != null ? matrices[s.Smr] : null;
                for (int j = 0; j < s.Verts.Length; j++)
                {
                    if (m == null)
                    {
                        output.Add(l2w.MultiplyPoint3x4(s.V[j]));
                        continue;
                    }
                    int c = Mathf.Min(s.Count[j], k);
                    float wsum = 0f;
                    Vector3 p = Vector3.zero;
                    for (int b = 0; b < c; b++) // Unity ağırlıkları köşe başına büyükten küçüğe sıralı tutar
                    {
                        BoneWeight1 bw = s.Weights[s.Start[j] + b];
                        p += bw.weight * m[bw.boneIndex].MultiplyPoint3x4(s.V[j]);
                        wsum += bw.weight;
                    }
                    output.Add(wsum > 1e-6f ? p / wsum : l2w.MultiplyPoint3x4(s.V[j]));
                }
            }
            return output;
        }

        private static float[] NearestDistances(List<Vector3> from, List<Vector3> to)
        {
            var d = new float[from.Count];
            for (int i = 0; i < from.Count; i++)
            {
                float best = float.MaxValue;
                foreach (Vector3 q in to)
                {
                    best = Mathf.Min(best, (from[i] - q).sqrMagnitude);
                }
                d[i] = to.Count > 0 ? Mathf.Sqrt(best) : 0f;
            }
            return d;
        }

        /// <summary>Ağız halkası köşelerinin en yakın deriye uzaklık artışının %90'lık değeri (m).</summary>
        private static float MouthSeparation(Side s, Dictionary<SkinnedMeshRenderer, Matrix4x4[]> matrices, int k)
        {
            float[] d = NearestDistances(Positions(s.Mouth, matrices, k), Positions(s.Skin, matrices, k));
            if (d.Length == 0)
            {
                return 0f;
            }
            for (int i = 0; i < d.Length; i++)
            {
                d[i] -= s.MouthD0[i];
            }
            System.Array.Sort(d);
            return d[Mathf.Clamp(Mathf.CeilToInt(0.9f * d.Length) - 1, 0, d.Length - 1)];
        }

        /// <summary>Kalite ayarındaki deri kemik sayısı (telefonun kalite seviyesinde ölçmek için).</summary>
        internal static int BonesFor(SkinWeights w) =>
            w == SkinWeights.OneBone ? 1 : w == SkinWeights.TwoBones ? 2 : w == SkinWeights.FourBones ? 4 : 255;

        /// <summary>Şu anki poz: her kol için (Left, Right) ölçüm.</summary>
        public List<(string side, Sample s)> Measure(int skinBones)
        {
            var matrices = new Dictionary<SkinnedMeshRenderer, Matrix4x4[]>();
            var output = new List<(string, Sample)>();
            foreach (Side s in _sides)
            {
                var sets = new List<SkinSet>(s.Cuff);
                sets.AddRange(s.Skin);
                sets.AddRange(s.Mouth);
                foreach (SkinSet set in sets)
                {
                    if (!matrices.ContainsKey(set.Smr))
                    {
                        Transform[] bones = set.Smr.bones;
                        Matrix4x4[] bp = set.Smr.sharedMesh.bindposes;
                        var m = new Matrix4x4[bones.Length];
                        for (int i = 0; i < bones.Length; i++)
                        {
                            m[i] = bones[i] != null ? bones[i].localToWorldMatrix * bp[i] : set.Smr.transform.localToWorldMatrix;
                        }
                        matrices[set.Smr] = m;
                    }
                }
                (float flex, float dev) = Angles(s.Name, s.Fore.position, s.Hand.position, s.Mid.position, s.Index.position, s.Pinky.position);
                Quaternion dt = Quaternion.Inverse(s.RestTwistHand) * (Quaternion.Inverse(s.Twist.rotation) * s.Hand.rotation);
                Quaternion df = Quaternion.Inverse(s.RestForeHand) * (Quaternion.Inverse(s.Fore.rotation) * s.Hand.rotation);
                var r = new Sample
                {
                    Flex = Mathf.DeltaAngle(s.Flex0, flex),
                    Dev = Mathf.DeltaAngle(s.Dev0, dev),
                    Twist = ArmHelperBones.TwistAngle(dt, Vector3.up),
                    ForeTwist = ArmHelperBones.TwistAngle(df, Vector3.up),
                };
                if (s.Mouth.Count > 0 && s.Skin.Count > 0)
                {
                    r.CuffGap = MouthSeparation(s, matrices, skinBones);
                    r.CuffDrift = (Centroid(s.Cuff, matrices, skinBones) - s.Hand.position).magnitude - s.Drift0;
                    // karşılaştırma: Faz 7b'ye kadarki Android ayarı (2 kemik)
                    r.CuffGap2 = MouthSeparation(s, matrices, 2);
                }
                output.Add((s.Name, r));
            }
            return output;
        }
    }
}
