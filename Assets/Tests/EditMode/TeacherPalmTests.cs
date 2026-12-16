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
    /// Avuç normali elin eklem çerçevesinde sabit bir yöndür (f: bilek -> orta parmak kökü, a: serçe -> işaret
    /// kökü (f'ye dik), u = f x a): Blender'da bağlama pozunda el ağından bir kez ölçülür
    /// (Tools/blender/anim/palm_normals.py, clips_spec.PALM_NF) ve buraya aynen yazılır; Blender'daki koruma
    /// (build_clips.palm_guard) aynı yönü 52°'de uygular. Unity'de yeniden ölçülmez: el köşe bulutunun en küçük
    /// iki ekseni neredeyse eşit (tekil değerler ~0,104 / 0,096), dikiş köşelerindeki küçük fark en ince ekseni
    /// 20°'ye kadar çevirebiliyor. Unity sol elli koordinat sistemi: FBX X ekseni aynalanır, çapraz çarpım
    /// yüzünden u bileşeninin işareti değişir.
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
        /// Ölçünün işareti doğru mu: point_board'da sağ elin avucu tahtaya (öğretmenin arkasına, -Z) döner (Faz 7b:
        /// el tahtanın 18 cm önünde, avuç tahtaya dönük; Faz 4b'deki avuç yukarı sunum tahtaya uzanıyordu), dinlenmede
        /// üstteki sağ elin avucu aşağı bakar.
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
                    best = Mathf.Max(best, Mathf.Asin(-Palm(right).normal.z) * Mathf.Rad2Deg);
                }
                T.SamplePose(animator, TeacherAnimationSetup.LoadClip(TeacherNames.IdleBreathe), 0f);
                float rest = Mathf.Asin(Palm(right).normal.y) * Mathf.Rad2Deg;
                T.Log($"[Avuç] işaret denetimi: point_board sağ avuç tahtaya en çok {best:0}°, dinlenmede sağ (üstteki) el {rest:0}°");
                Assert.Greater(best, 30f, "point_board'da sağ avuç tahtaya dönük ölçülmeli");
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

        /// <summary>clips_spec.PALM_NF (Blender, sağ elli) -> Unity eklem çerçevesi (u işareti ters).</summary>
        private static readonly Dictionary<string, Vector3> PalmNormals = new Dictionary<string, Vector3>
        {
            { "male Left", new Vector3(-0.349f, 0.314f, -0.883f) },
            { "male Right", new Vector3(-0.165f, 0.178f, 0.970f) },
            { "female Left", new Vector3(-0.470f, 0.427f, -0.773f) },
            { "female Right", new Vector3(-0.122f, 0.130f, 0.984f) },
        };

        /// <summary>El eklemleri ve o öğretmenin avuç normali (eklem çerçevesinde).</summary>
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
            Assert.IsNotNull(h.Wrist, side + " el");
            Assert.IsNotNull(h.Index, side + " işaret");
            Assert.IsNotNull(h.Middle, side + " orta");
            Assert.IsNotNull(h.Pinky, side + " serçe");
            string who = animator.name.Contains("Female") ? "female" : "male";
            h.NormalF = PalmNormals[who + " " + side];
            return h;
        }
    }
}
