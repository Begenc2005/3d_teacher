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
    /// Faz 4e: "garson tepsisi" denetimi. Karın önünde tek başına, avucu yukarı dönük ve hareketsiz duran el
    /// yapay görünür. Her klip iki öğretmende 30 kare/sn örneklenir. Bir el için uyarı koşulları:
    /// - avuç normali yataydan 60°'den fazla yukarı bakıyor;
    /// - avuç merkezi karın hizasında (kalça - 5 cm .. UpperChest);
    /// - öbür elden ayrı (avuç merkezleri arası > 10 cm; dinlenmedeki üst üste birleşik eller muaf: orada
    ///   alttaki elin avucu üstteki eli taşır, merkezler 5-8 cm arası);
    /// - hareketsiz (avuç merkezinin hızı &lt; 0,15 m/sn).
    /// Bu durum 0,3 sn'den uzun sürerse test başarısız olur.
    /// Avuç normali kemik eksenlerinden değil el ağından ölçülür: bağlama pozunda el kemiğine ağırlığı > 0,9
    /// köşelerin en ince ekseni (PCA), elin eklem çerçevesinde saklanır (f: bilek -> orta parmak kökü, a: serçe ->
    /// işaret kökü, u = f x a; işaret avuç içine, parmak kıvrımı yönüne). Blender tarafındaki koruma
    /// (build_clips.palm_guard) aynı ölçüyü 52°'de uygular.
    /// </summary>
    public class TeacherPalmTests
    {
        public const float MaxElevation = 60f;
        public const float MaxSeconds = 0.3f;
        private const float Fps = 30f;
        private const float Apart = 0.10f;
        private const float StillSpeed = 0.15f;

        public static IEnumerable<string> Clips() => TeacherNames.AllClips;

        [OneTimeSetUp]
        public void Setup()
        {
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
        }

        private sealed class Hand
        {
            public string Side;
            public Transform Wrist, Index, Middle, Pinky;
            public Vector3 NormalF; // eklem çerçevesinde avuç normali
        }

        [TestCaseSource(nameof(Clips))]
        public void Clip_NoLonePalmUpHandAtBelly(string name)
        {
            AnimationClip clip = TeacherAnimationSetup.LoadClip(name);
            Assert.IsNotNull(clip, name);
            var fails = new List<string>();
            foreach (string model in new[] { TeacherAnimationSetup.MaleModelPath, TeacherAnimationSetup.FemaleModelPath })
            {
                string who = Path.GetFileNameWithoutExtension(model).Replace("_LOD0", "");
                var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(model));
                try
                {
                    var animator = go.GetComponent<Animator>();
                    animator.runtimeAnimatorController = null;
                    Hand[] hands = { BindHand(animator, "Left"), BindHand(animator, "Right") };
                    Transform hips = animator.GetBoneTransform(HumanBodyBones.Hips);
                    Transform chest = animator.GetBoneTransform(HumanBodyBones.UpperChest) ??
                                      animator.GetBoneTransform(HumanBodyBones.Chest);
                    int n = Mathf.FloorToInt(clip.length * Fps + 1e-3f) + 1;
                    var center = new Vector3[2, n];
                    var elev = new float[2, n];
                    var belly = new bool[2, n];
                    for (int f = 0; f < n; f++)
                    {
                        T.SamplePose(animator, clip, Mathf.Min(f / Fps, clip.length));
                        for (int k = 0; k < 2; k++)
                        {
                            (Vector3 c, Vector3 nrm) = Palm(hands[k]);
                            center[k, f] = c;
                            elev[k, f] = Mathf.Asin(Mathf.Clamp(nrm.y, -1f, 1f)) * Mathf.Rad2Deg;
                            belly[k, f] = c.y > hips.position.y - 0.05f && c.y < chest.position.y;
                        }
                    }
                    var parts = new List<string>();
                    for (int k = 0; k < 2; k++)
                    {
                        int run = 0, best = 0, end = -1;
                        float max = -90f;
                        for (int f = 0; f < n; f++)
                        {
                            max = Mathf.Max(max, elev[k, f]);
                            int a = Mathf.Max(0, f - 1), b = Mathf.Min(n - 1, f + 1);
                            float speed = b > a ? (center[k, b] - center[k, a]).magnitude * Fps / (b - a) : 0f;
                            bool apart = (center[k, f] - center[1 - k, f]).magnitude > Apart;
                            bool tray = elev[k, f] > MaxElevation && belly[k, f] && apart && speed < StillSpeed;
                            run = tray ? run + 1 : 0;
                            if (run > best)
                            {
                                best = run;
                                end = f;
                            }
                        }
                        float seconds = best / Fps;
                        parts.Add($"{hands[k].Side} avuç en çok {max:0}°, tepsi {seconds:0.00} sn" +
                                  (best > 0 ? $" (kare {end - best + 1}-{end})" : ""));
                        if (seconds > MaxSeconds)
                        {
                            fails.Add($"{who} {name} {hands[k].Side}: {seconds:0.00} sn (kare {end - best + 1}-{end})");
                        }
                    }
                    T.Log($"[Avuç] {who} {name}: " + string.Join(" | ", parts));
                }
                finally
                {
                    T.StopSampling();
                    Object.DestroyImmediate(go);
                }
            }
            Assert.IsEmpty(fails, "Karın önünde tek başına avuç yukarı duran el (garson tepsisi): " + string.Join("; ", fails));
        }

        /// <summary>
        /// Ölçünün işareti doğru mu: point_board'da sağ el avuç yukarı tahtayı sunar (Faz 4b), dinlenmede üstteki
        /// sağ elin avucu aşağı bakar.
        /// </summary>
        [Test]
        public void PalmNormalSignMatchesKnownPoses()
        {
            var go = (GameObject)PrefabUtility.InstantiatePrefab(
                AssetDatabase.LoadAssetAtPath<GameObject>(TeacherAnimationSetup.MaleModelPath));
            try
            {
                var animator = go.GetComponent<Animator>();
                animator.runtimeAnimatorController = null;
                Hand right = BindHand(animator, "Right");
                AnimationClip point = TeacherAnimationSetup.LoadClip(TeacherNames.PointBoard);
                float best = -90f;
                for (float t = 0.8f; t <= 2.2f; t += 0.2f)
                {
                    T.SamplePose(animator, point, t);
                    best = Mathf.Max(best, Mathf.Asin(Palm(right).normal.y) * Mathf.Rad2Deg);
                }
                T.SamplePose(animator, TeacherAnimationSetup.LoadClip(TeacherNames.IdleBreathe), 0f);
                float rest = Mathf.Asin(Palm(right).normal.y) * Mathf.Rad2Deg;
                T.Log($"[Avuç] işaret denetimi: point_board sağ avuç en çok {best:0}°, dinlenmede sağ (üstteki) el {rest:0}°");
                Assert.Greater(best, 30f, "point_board sunum eli avuç yukarı ölçülmeli");
                Assert.Less(rest, 0f, "dinlenmede üstteki elin avucu aşağı ölçülmeli");
            }
            finally
            {
                T.StopSampling();
                Object.DestroyImmediate(go);
            }
        }

        private static (Vector3 center, Vector3 normal) Palm(Hand h)
        {
            Vector3 wr = h.Wrist.position, md = h.Middle.position;
            (Vector3 f, Vector3 a, Vector3 u) = Frame(wr, h.Index.position, md, h.Pinky.position);
            Vector3 n = (h.NormalF.x * f + h.NormalF.y * a + h.NormalF.z * u).normalized;
            return (0.5f * (wr + md), n);
        }

        private static (Vector3, Vector3, Vector3) Frame(Vector3 wr, Vector3 ix, Vector3 md, Vector3 pk)
        {
            Vector3 f = (md - wr).normalized;
            Vector3 a = ix - pk;
            a = (a - f * Vector3.Dot(a, f)).normalized;
            return (f, a, Vector3.Cross(f, a));
        }

        /// <summary>Bağlama pozunda el ağından avuç normali (eklem çerçevesinde).</summary>
        private static Hand BindHand(Animator animator, string side)
        {
            bool left = side == "Left";
            var h = new Hand
            {
                Side = side,
                Wrist = animator.GetBoneTransform(left ? HumanBodyBones.LeftHand : HumanBodyBones.RightHand),
                Index = animator.GetBoneTransform(left ? HumanBodyBones.LeftIndexProximal : HumanBodyBones.RightIndexProximal),
                Middle = animator.GetBoneTransform(left ? HumanBodyBones.LeftMiddleProximal : HumanBodyBones.RightMiddleProximal),
                Pinky = animator.GetBoneTransform(left ? HumanBodyBones.LeftLittleProximal : HumanBodyBones.RightLittleProximal),
            };
            Transform distal = animator.GetBoneTransform(left ? HumanBodyBones.LeftMiddleDistal : HumanBodyBones.RightMiddleDistal);
            Assert.IsNotNull(h.Wrist, side + " el");
            Assert.IsNotNull(h.Index, side + " işaret");
            Assert.IsNotNull(h.Middle, side + " orta");
            Assert.IsNotNull(h.Pinky, side + " serçe");
            Assert.IsNotNull(distal, side + " orta parmak ucu");

            SkinnedMeshRenderer body = null;
            foreach (SkinnedMeshRenderer smr in animator.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (smr.sharedMesh != null && System.Array.IndexOf(smr.bones, h.Wrist) >= 0 &&
                    (body == null || smr.name.StartsWith("Body")))
                {
                    body = smr;
                }
            }
            Assert.IsNotNull(body, side + ": el kemiğine bağlı ağ yok");
            Mesh mesh = body.sharedMesh;
            Transform[] bones = body.bones;
            Matrix4x4[] binds = mesh.bindposes;
            Vector3 J(Transform t) => binds[System.Array.IndexOf(bones, t)].inverse.GetColumn(3);
            int wi = System.Array.IndexOf(bones, h.Wrist);
            Vector3[] verts = mesh.vertices;
            BoneWeight[] weights = mesh.boneWeights;
            var pts = new List<Vector3>();
            for (int i = 0; i < verts.Length; i++)
            {
                BoneWeight w = weights[i];
                if ((w.boneIndex0 == wi && w.weight0 > 0.9f) || (w.boneIndex1 == wi && w.weight1 > 0.9f))
                {
                    pts.Add(verts[i]);
                }
            }
            Assert.Greater(pts.Count, 10, side + ": el köşesi bulunamadı");
            Vector3 n = ThinnestAxis(pts);
            Vector3 wr = J(h.Wrist), ix = J(h.Index), md = J(h.Middle), pk = J(h.Pinky), m3 = J(distal);
            (Vector3 f, Vector3 a, Vector3 u) = Frame(wr, ix, md, pk);
            Vector3 curl = (m3 - md) - f * Vector3.Dot(m3 - md, f);
            if (Vector3.Dot(curl, n) < 0f)
            {
                n = -n;
            }
            h.NormalF = new Vector3(Vector3.Dot(n, f), Vector3.Dot(n, a), Vector3.Dot(n, u));
            T.Log($"[Avuç] {animator.name} {side}: {pts.Count} köşe, normal (f, a, u) = {h.NormalF:F3}");
            return h;
        }

        /// <summary>Nokta bulutunun en ince ekseni (kovaryansın en küçük özdeğerinin özvektörü; Jacobi).</summary>
        internal static Vector3 ThinnestAxis(List<Vector3> pts)
        {
            Vector3 c = Vector3.zero;
            foreach (Vector3 p in pts)
            {
                c += p;
            }
            c /= pts.Count;
            var m = new double[3, 3];
            foreach (Vector3 p in pts)
            {
                Vector3 d = p - c;
                for (int i = 0; i < 3; i++)
                {
                    for (int j = 0; j < 3; j++)
                    {
                        m[i, j] += d[i] * d[j];
                    }
                }
            }
            var v = new double[3, 3] { { 1, 0, 0 }, { 0, 1, 0 }, { 0, 0, 1 } };
            for (int sweep = 0; sweep < 50; sweep++)
            {
                double off = m[0, 1] * m[0, 1] + m[0, 2] * m[0, 2] + m[1, 2] * m[1, 2];
                if (off < 1e-24)
                {
                    break;
                }
                for (int p = 0; p < 2; p++)
                {
                    for (int q = p + 1; q < 3; q++)
                    {
                        if (System.Math.Abs(m[p, q]) < 1e-30)
                        {
                            continue;
                        }
                        double theta = 0.5 * System.Math.Atan2(2 * m[p, q], m[q, q] - m[p, p]);
                        double cs = System.Math.Cos(theta), sn = System.Math.Sin(theta);
                        for (int k = 0; k < 3; k++)
                        {
                            double mkp = m[k, p], mkq = m[k, q];
                            m[k, p] = cs * mkp - sn * mkq;
                            m[k, q] = sn * mkp + cs * mkq;
                        }
                        for (int k = 0; k < 3; k++)
                        {
                            double mpk = m[p, k], mqk = m[q, k];
                            m[p, k] = cs * mpk - sn * mqk;
                            m[q, k] = sn * mpk + cs * mqk;
                        }
                        for (int k = 0; k < 3; k++)
                        {
                            double vkp = v[k, p], vkq = v[k, q];
                            v[k, p] = cs * vkp - sn * vkq;
                            v[k, q] = sn * vkp + cs * vkq;
                        }
                    }
                }
            }
            int min = 0;
            for (int i = 1; i < 3; i++)
            {
                if (m[i, i] < m[min, min])
                {
                    min = i;
                }
            }
            return new Vector3((float)v[0, min], (float)v[1, min], (float)v[2, min]).normalized;
        }
    }
}
