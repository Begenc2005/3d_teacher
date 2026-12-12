using System.Collections.Generic;
using System.IO;
using NUnit.Framework;
using UmmanMekdep.Teacher.Editor;
using UnityEditor;
using UnityEngine;
using T = UmmanMekdep.Teacher.Tests.TeacherAnimationTests;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 4b: kol-gövde içe geçmesi (Tools/blender/anim/check_clips.py ile aynı ölçü, Unity'nin kendi
    /// deri bağlamasıyla). Her klip, iki öğretmende 0,1 sn aralıkla örneklenir; LOD0 Body/Outfit/Headscarf
    /// pişirilir (kol yardımcı kemikleri dahil). Ön kol/el köşeleri (baskın kemik ForeArm*, Hand*) gövde
    /// yüzeyinin (baskın kemik Hips/Spine/Neck/Head; kol köşesi içermeyen üçgenler) en yakın dışa bakan
    /// noktasına göre işaretli uzaklıkla ölçülür. Eşik: 5 mm. Sonuçlar [İçeGeçme] satırlarıyla günlüğe yazılır.
    /// </summary>
    public class TeacherPenetrationTests
    {
        public const float LimitMeters = 0.005f;
        private const float SampleStep = 0.1f;
        private const float Cell = 0.04f;

        public static IEnumerable<string> Clips() => TeacherNames.AllClips;

        [OneTimeSetUp]
        public void Setup()
        {
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
        }

        [TestCaseSource(nameof(Clips))]
        public void Clip_ArmsStayOutsideBody(string name)
        {
            Assert.IsNotNull(TeacherAnimationSetup.LoadClip(name), name);
            var fails = new List<string>();
            foreach (string model in new[] { TeacherAnimationSetup.MaleModelPath, TeacherAnimationSetup.FemaleModelPath })
            {
                string who = Path.GetFileNameWithoutExtension(model).Replace("_LOD0", "");
                var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(model));
                AnimationClip clip = TeacherAnimationSetup.LoadClip(name, model);
                try
                {
                    var animator = go.GetComponent<Animator>();
                    animator.runtimeAnimatorController = null;
                    float worst = 0f, worstT = -1f;
                    string where = "";
                    int count = 0;
                    for (float t = 0f; t <= clip.length + 1e-4f; t += SampleStep)
                    {
                        T.SamplePose(animator, clip, Mathf.Min(t, clip.length));
                        ArmHelperBones.ApplyTo(go);
                        (float depth, int n) = Measure(go);
                        if (t < 1e-4f || depth > worst)
                        {
                            LastWorst += " | " + ArmPose(animator);
                        }
                        if (t < 1e-4f || Mathf.Abs(t - 0.5f) < 1e-3f || Mathf.Abs(t - 1.0f) < 1e-3f)
                        {
                            T.Log($"[İçeGeçmeKemik] {who} {name} t={t:0.0}: {ArmPose(animator)}");
                        }
                        count += n;
                        if (depth > worst)
                        {
                            worst = depth;
                            worstT = t;
                            where = LastWorst;
                        }
                    }
                    T.Log($"[İçeGeçme] {who} {name}: en derin {worst * 1000f:0.0} mm (t={worstT:0.0}), " +
                          $">{LimitMeters * 1000f:0} mm köşe-kare {count}; {where}");
                    if (worst > LimitMeters)
                    {
                        fails.Add($"{who} {name}: {worst * 1000f:0.0} mm (t={worstT:0.0} sn)");
                    }
                }
                finally
                {
                    T.StopSampling();
                    Object.DestroyImmediate(go);
                }
            }
            Assert.IsEmpty(fails, "Kol gövdeye 5 mm'den fazla giriyor: " + string.Join("; ", fails));
        }

        // ------------------------------------------------------------------ ölçüm

        private enum Kind : byte { None, Arm, Torso }

        internal static string LastWorst = "";

        /// <summary>Kol kemiklerinin kalça uzayındaki konumları (Blender FK ile karşılaştırma için).</summary>
        private static string ArmPose(Animator a)
        {
            Transform hips = a.GetBoneTransform(HumanBodyBones.Hips);
            var sb = new System.Text.StringBuilder();
            foreach (HumanBodyBones b in new[] { HumanBodyBones.LeftUpperArm, HumanBodyBones.LeftLowerArm,
                         HumanBodyBones.LeftHand, HumanBodyBones.RightLowerArm, HumanBodyBones.RightHand })
            {
                Transform t = a.GetBoneTransform(b);
                if (t != null && hips != null)
                {
                    Vector3 p = hips.InverseTransformPoint(t.position);
                    sb.Append($"{b}={p:F3} ");
                }
            }
            Transform root = a.transform;
            sb.Append($"hipsW={root.InverseTransformPoint(hips.position):F3} hipsR={(Quaternion.Inverse(root.rotation) * hips.rotation).eulerAngles:F0}");
            return sb.ToString();
        }

        private static Kind Classify(string bone)
        {
            if (string.IsNullOrEmpty(bone))
            {
                return Kind.None;
            }
            string s = bone.StartsWith(ArmHelperBones.Prefix) ? bone.Substring(ArmHelperBones.Prefix.Length) : bone;
            foreach (string side in new[] { "Left", "Right" })
            {
                if (s.StartsWith(side + "ForeArm") || s.StartsWith(side + "Hand"))
                {
                    return Kind.Arm;
                }
            }
            if (s.StartsWith("Spine") || s.StartsWith("Hips") || s.StartsWith("Neck") || s.StartsWith("Head"))
            {
                return Kind.Torso;
            }
            return Kind.None;
        }

        /// <summary>(en derin içe geçme m, eşiği aşan kol köşesi sayısı) o anki pozda.</summary>
        internal static (float, int) Measure(GameObject root)
        {
            var armP = new List<Vector3>();
            var armInfo = new List<string>();
            var triInfo = new List<string>();
            var triA = new List<Vector3>();
            var triB = new List<Vector3>();
            var triC = new List<Vector3>();
            var nA = new List<Vector3>();
            var nB = new List<Vector3>();
            var nC = new List<Vector3>();
            foreach (SkinnedMeshRenderer smr in root.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                string mname = smr.name;
                if (!(mname.StartsWith("Body") || mname.StartsWith("Outfit") || mname.StartsWith("Headscarf")))
                {
                    continue;
                }
                Mesh src = smr.sharedMesh;
                Transform[] bones = smr.bones;
                var kinds = new Kind[src.vertexCount];
                BoneWeight[] bw = src.boneWeights;
                for (int i = 0; i < kinds.Length; i++)
                {
                    int bi = bw[i].boneIndex0;
                    kinds[i] = bi >= 0 && bi < bones.Length && bones[bi] != null ? Classify(bones[bi].name) : Kind.None;
                }
                var baked = new Mesh();
                smr.BakeMesh(baked, true);
                // BakeMesh(useScale: true) ölçeği zaten uygular: yalnız konum + dönme (BakeSkinning ile aynı)
                Matrix4x4 m = Matrix4x4.TRS(smr.transform.position, smr.transform.rotation, Vector3.one);
                Vector3[] v = baked.vertices;
                Vector3[] nr = baked.normals;
                for (int i = 0; i < v.Length; i++)
                {
                    v[i] = m.MultiplyPoint3x4(v[i]);
                    nr[i] = m.MultiplyVector(nr[i]).normalized;
                    if (kinds[i] == Kind.Arm)
                    {
                        armP.Add(v[i]);
                        armInfo.Add(mname + ":" + bones[bw[i].boneIndex0].name);
                    }
                }
                int[] tris = baked.triangles;
                for (int t = 0; t < tris.Length; t += 3)
                {
                    int a = tris[t], b = tris[t + 1], c = tris[t + 2];
                    if (kinds[a] == Kind.Arm || kinds[b] == Kind.Arm || kinds[c] == Kind.Arm)
                    {
                        continue;
                    }
                    if (kinds[a] == Kind.None && kinds[b] == Kind.None && kinds[c] == Kind.None)
                    {
                        continue;
                    }
                    triA.Add(v[a]); triB.Add(v[b]); triC.Add(v[c]);
                    nA.Add(nr[a]); nB.Add(nr[b]); nC.Add(nr[c]);
                    triInfo.Add(mname + ":" + bones[bw[a].boneIndex0].name);
                }
                Object.DestroyImmediate(baked);
            }

            // üçgen ızgarası (4 cm hücre; üçgen AABB'sinin dokunduğu tüm hücreler)
            var grid = new Dictionary<Vector3Int, List<int>>();
            for (int i = 0; i < triA.Count; i++)
            {
                Vector3 lo = Vector3.Min(triA[i], Vector3.Min(triB[i], triC[i]));
                Vector3 hi = Vector3.Max(triA[i], Vector3.Max(triB[i], triC[i]));
                Vector3Int c0 = CellOf(lo), c1 = CellOf(hi);
                for (int x = c0.x; x <= c1.x; x++)
                for (int y = c0.y; y <= c1.y; y++)
                for (int z = c0.z; z <= c1.z; z++)
                {
                    var k = new Vector3Int(x, y, z);
                    if (!grid.TryGetValue(k, out List<int> l))
                    {
                        grid[k] = l = new List<int>();
                    }
                    l.Add(i);
                }
            }

            Vector3 origin = root.transform.position;
            float worst = 0f;
            int bad = 0;
            LastWorst = "";
            for (int ai = 0; ai < armP.Count; ai++)
            {
                Vector3 p = armP[ai];
                Vector3Int c = CellOf(p);
                float best = 0.04f * 0.04f;
                int bestT = -1;
                Vector3 bestQ = default, bestBary = default;
                for (int x = -1; x <= 1; x++)
                for (int y = -1; y <= 1; y++)
                for (int z = -1; z <= 1; z++)
                {
                    if (!grid.TryGetValue(new Vector3Int(c.x + x, c.y + y, c.z + z), out List<int> l))
                    {
                        continue;
                    }
                    foreach (int i in l)
                    {
                        Vector3 q = Closest(p, triA[i], triB[i], triC[i], out Vector3 bary);
                        float d = (q - p).sqrMagnitude;
                        if (d < best)
                        {
                            best = d;
                            bestT = i;
                            bestQ = q;
                            bestBary = bary;
                        }
                    }
                }
                if (bestT < 0)
                {
                    continue;
                }
                Vector3 n = (nA[bestT] * bestBary.x + nB[bestT] * bestBary.y + nC[bestT] * bestBary.z).normalized;
                // yalnız dışa bakan yüzeyler (yaka/cep içi yanlış alarm vermesin): dikey eksenden uzaklaşan normal
                Vector3 outward = bestQ - new Vector3(origin.x, bestQ.y, origin.z);
                if (Vector3.Dot(n, outward) <= 0f)
                {
                    continue;
                }
                float sd = Vector3.Dot(p - bestQ, n);
                if (sd < -LimitMeters)
                {
                    bad++;
                }
                if (-sd > worst)
                {
                    worst = -sd;
                    LastWorst = $"kol {armInfo[ai]} p={p:F3} yüzey {triInfo[bestT]} q={bestQ:F3} n={n:F2}";
                }
            }
            return (worst, bad);
        }

        private static Vector3Int CellOf(Vector3 p) =>
            new Vector3Int(Mathf.FloorToInt(p.x / Cell), Mathf.FloorToInt(p.y / Cell), Mathf.FloorToInt(p.z / Cell));

        /// <summary>Noktaya üçgen üzerindeki en yakın nokta (Ericson, Real-Time Collision Detection 5.1.5).</summary>
        private static Vector3 Closest(Vector3 p, Vector3 a, Vector3 b, Vector3 c, out Vector3 bary)
        {
            Vector3 ab = b - a, ac = c - a, ap = p - a;
            float d1 = Vector3.Dot(ab, ap), d2 = Vector3.Dot(ac, ap);
            if (d1 <= 0f && d2 <= 0f) { bary = new Vector3(1, 0, 0); return a; }
            Vector3 bp = p - b;
            float d3 = Vector3.Dot(ab, bp), d4 = Vector3.Dot(ac, bp);
            if (d3 >= 0f && d4 <= d3) { bary = new Vector3(0, 1, 0); return b; }
            float vc = d1 * d4 - d3 * d2;
            if (vc <= 0f && d1 >= 0f && d3 <= 0f)
            {
                float w = d1 / (d1 - d3);
                bary = new Vector3(1 - w, w, 0);
                return a + w * ab;
            }
            Vector3 cp = p - c;
            float d5 = Vector3.Dot(ab, cp), d6 = Vector3.Dot(ac, cp);
            if (d6 >= 0f && d5 <= d6) { bary = new Vector3(0, 0, 1); return c; }
            float vb = d5 * d2 - d1 * d6;
            if (vb <= 0f && d2 >= 0f && d6 <= 0f)
            {
                float w = d2 / (d2 - d6);
                bary = new Vector3(1 - w, 0, w);
                return a + w * ac;
            }
            float va = d3 * d6 - d5 * d4;
            if (va <= 0f && (d4 - d3) >= 0f && (d5 - d6) >= 0f)
            {
                float w = (d4 - d3) / ((d4 - d3) + (d5 - d6));
                bary = new Vector3(0, 1 - w, w);
                return b + w * (c - b);
            }
            float denom = 1f / (va + vb + vc);
            float vv = vb * denom, ww = vc * denom;
            bary = new Vector3(1 - vv - ww, vv, ww);
            return a + ab * vv + ac * ww;
        }
    }
}
