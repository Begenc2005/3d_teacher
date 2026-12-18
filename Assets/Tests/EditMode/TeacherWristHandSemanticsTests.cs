using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using NUnit.Framework;
using UmmanMekdep.Teacher.Demo;
using UmmanMekdep.Teacher.Editor;
using UmmanMekdep.Teacher.Tests.Probes;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.TestTools;
using T = UmmanMekdep.Teacher.Tests.TeacherAnimationTests;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 7d: ANLAMSAL EL TESTİ. Telefonda encourage'da el ters dönmüştü (el sırtı öğrenciye, parmaklar gövdeye,
    /// ön kol ~180° yanlış burulmuş); bilek açıları (fleks/sapma, TeacherWristRuntimeTests) bunu göremez: ters el de
    /// bilek sınırındadır. Bu test elin NEREYE BAKTIĞINI ölçer (<see cref="HandSemantics"/>): 12 klip × 2 öğretmen,
    /// telefondaki gibi çalışma anında (demo sahnesi oynatma kipinde, Animator + controller, GestureController
    /// geçişleri ve katman ağırlığı, GazeController, FaceMood, Blink, Viseme, ArmHelperBones, Android kalite seviyesi,
    /// 30 kare/sn), her jest demo düğmesindeki gibi (PlayGesture) dönüş geçişiyle birlikte her karede ölçülür.
    /// Sözleşmeler: klip başına <see cref="HandSemantics.ContractFor"/>; burulma (|·| ≤ 90°, ±180 atlaması yok,
    /// kareden kareye ≤ 15°) iki elde bütün karelerde.
    /// </summary>
    public class TeacherWristHandSemanticsTests
    {
        private const int Fps = 30;

        [OneTimeSetUp]
        public void Setup()
        {
            if (Application.isPlaying)
            {
                return;
            }
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
        }

        [UnityTest]
        [Timeout(1800000)]
        public IEnumerator AllClips_HandOrientationContracts_AtRuntime()
        {
            EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single);
            yield return new EnterPlayMode();
            var run = new RuntimeRun();
            yield return run.Measure();
            string report = run.Failures;
            yield return new ExitPlayMode();
            Assert.IsTrue(string.IsNullOrEmpty(report), "El yönü sözleşmeleri bozuldu:\n" + report);
        }

        /// <summary>Dinlenmede (idle) dirsek en az bu kadar bükük: altındaysa öğretmen henüz bağ pozundadır.</summary>
        public const float RestMinBend = 30f;

        /// <summary>
        /// Dinlenme pozunu kare sonunda (bütün LateUpdate'lerden sonra, klip örnekleriyle aynı anda) ölçer ve menteşeyi
        /// öğrenir. Yeni kurulan öğretmen ilk karelerde bağ pozunda kalabilir (ilk koşuda kadın: dirsek 14°, burulma
        /// −4°; dinlenme yanlış ölçülünce bütün idle kareleri "ana kare" sayılıyordu): iki dirsek de
        /// <see cref="RestMinBend"/>'den bükük ve 10 kare boyunca öyle kalınca ölçülür (en çok 120 sn beklenir).
        /// </summary>
        public static IEnumerator SettleRest(LateFrameHook hook, HandSemantics.Rig[] rigs, Camera cam,
            Dictionary<string, HandSemantics.Sample> rest)
        {
            int settled = 0;
            hook.Tick = () =>
            {
                if (rest.Count == rigs.Length)
                {
                    return;
                }
                bool bent = rigs.All(r => r.Measure(cam.transform.position, null).Bend >= RestMinBend);
                settled = bent ? settled + 1 : 0;
                if (settled < 10)
                {
                    return;
                }
                foreach (HandSemantics.Rig r in rigs)
                {
                    if (r.LearnHinge())
                    {
                        rest[r.Side] = r.Measure(cam.transform.position, null);
                    }
                }
            };
            // düzenleyici güncellemesi oyuncu karesiyle bire bir değil (yazılım GPU'da kare ~200 ms): süreyle bekle
            float t0 = Time.realtimeSinceStartup;
            while (rest.Count < rigs.Length && Time.realtimeSinceStartup - t0 < 120f)
            {
                yield return null;
            }
            hook.Tick = null;
        }

        private sealed class RuntimeRun
        {
            public string Failures;

            public IEnumerator Measure()
            {
                int quality = QualitySettings.GetQualityLevel();
                QualitySettings.SetQualityLevel(TeacherWristRuntimeTests.AndroidQualityLevel(), true);
                Time.captureFramerate = Fps;
                var failures = new List<string>();
                try
                {
                    var demo = Object.FindFirstObjectByType<TeacherPhoneDemo>();
                    Assert.IsNotNull(demo, "demo sahnesinde TeacherPhoneDemo yok");
                    for (int i = 0; i < 600 && !demo.Ready; i++)
                    {
                        yield return null;
                    }
                    Assert.IsTrue(demo.Ready, "demo hazır olmadı");
                    Camera cam = demo.teacherCamera;
                    Assert.IsNotNull(cam, "öğretmen kamerası yok");
                    foreach (string clip in TeacherNames.AllClips)
                    {
                        T.Log($"[El] sözleşme {clip}: {HandSemantics.DescribeClip(clip)}");
                    }

                    foreach (TeacherPhoneDemo.Gender g in new[] { TeacherPhoneDemo.Gender.Male, TeacherPhoneDemo.Gender.Female })
                    {
                        demo.Select(g, 0);
                        demo.PlayGesture(TeacherNames.IdleBreathe);
                        for (int i = 0; i < 20; i++)
                        {
                            yield return null;
                        }
                        GameObject go = demo.CurrentTeacher;
                        Assert.IsNotNull(go);
                        var animator = go.GetComponentInChildren<Animator>();
                        var gestures = go.GetComponentInChildren<GestureController>();
                        HandSemantics.Rig[] rigs = { HandSemantics.Rig.Bind(animator, true), HandSemantics.Rig.Bind(animator, false) };
                        foreach (HandSemantics.Rig r in rigs)
                        {
                            Assert.IsTrue(r.Complete, $"{g} {r.Side}: el kemikleri eksik");
                        }
                        var hook = go.AddComponent<LateFrameHook>();
                        var restSamples = new Dictionary<string, HandSemantics.Sample>();
                        yield return SettleRest(hook, rigs, cam, restSamples);
                        var rest = new Dictionary<string, Vector3>();
                        foreach (HandSemantics.Rig r in rigs)
                        {
                            Assert.IsTrue(restSamples.ContainsKey(r.Side),
                                $"{g} {r.Side}: dinlenme pozu oturmadı (dirsek {r.Measure(cam.transform.position, null).Bend:F0}° < " +
                                $"{RestMinBend}°: öğretmen bağ pozunda, Animator kareyi uygulamadı)");
                            HandSemantics.Sample s0 = restSamples[r.Side];
                            rest[r.Side] = go.transform.InverseTransformPoint(s0.C);
                            T.Log($"[El] {g} {r.Side} dinlenme: burulma {s0.Twist:F0}°, dirsek {s0.Bend:F0}°");
                        }
                        TeacherBoard board = Object.FindFirstObjectByType<TeacherBoard>();
                        foreach (string clip in TeacherNames.AllClips)
                        {
                            var tracks = rigs.ToDictionary(r => r.Side, r => new HandSemantics.Track { Side = r.Side, RestLocal = rest[r.Side] });
                            demo.PlayGesture(clip);
                            AnimationClip asset = TeacherAnimationSetup.LoadClip(clip);
                            Assert.IsNotNull(asset, clip + " klibi yüklenemedi");
                            int minFrames = Mathf.CeilToInt(asset.length * Fps) + 4;
                            int frame = 0;
                            hook.Tick = () =>
                            {
                                Vector3 cp = cam.transform.position;
                                Vector3? bp = board != null ? board.PointWorld : (Vector3?)null;
                                foreach (HandSemantics.Rig r in rigs)
                                {
                                    HandSemantics.Sample s = r.Measure(cp, bp);
                                    tracks[r.Side].Frames.Add(s);
                                    tracks[r.Side].LocalCenters.Add(go.transform.InverseTransformPoint(s.C));
                                }
                                frame++;
                            };
                            int tail = -1;
                            float t0 = Time.realtimeSinceStartup;
                            while (frame < 20 * Fps && Time.realtimeSinceStartup - t0 < 240f)
                            {
                                yield return null;
                                int f = frame;
                                bool done = clip == TeacherNames.IdleBreathe ? f >= minFrames : gestures.CurrentOneShot == null && f > 2;
                                if (done && tail < 0)
                                {
                                    tail = f + 15; // katmanın kapanışı (layerFadeTime 0,35 sn) da ölçülsün
                                }
                                if (tail >= 0 && f >= tail)
                                {
                                    break;
                                }
                            }
                            hook.Tick = null;
                            Assert.Greater(frame, 2, clip + ": kare sonu kancası çalışmadı");
                            foreach (HandSemantics.Track tr in tracks.Values)
                            {
                                HandSemantics.Report rep = HandSemantics.Check(g.ToString(), clip, tr);
                                T.Log("[El] " + rep.Summary);
                                foreach (string fail in rep.Failures)
                                {
                                    T.Log("[El] HATA " + fail);
                                }
                                if (rep.Failures.Count > 0)
                                {
                                    // tanı için kare kare: kare:burulma/dirsek/avuç·yukarı+kamera
                                    T.Log($"[El] KARELER {g} {clip} {tr.Side}: " + string.Join(" ",
                                        tr.Frames.Select((x, k) => $"{k}:{x.Twist:F0}/{x.Bend:F0}/{x.UpCam:F2}")));
                                }
                                failures.AddRange(rep.Failures);
                            }
                        }
                        Object.Destroy(hook);
                    }
                }
                finally
                {
                    Time.captureFramerate = 0;
                    QualitySettings.SetQualityLevel(quality, true);
                    Failures = string.Join("\n", failures);
                }
            }
        }

        /// <summary>
        /// Ölçünün işaretleri bilinen pozlarda doğru mu (klip örneklemesi, oynatma kipi yok): dinlenmede alttaki sol
        /// elin avucu yukarı (supinasyon +), üstteki sağ elin avucu aşağı-içe (pronasyon -); encourage ortasında sağ
        /// avuç yukarı-öğrenciye ve ön kol supinasyonda; el tipi iki elde doğru.
        /// </summary>
        [Test]
        public void KnownPoses_SignsAreRight()
        {
            WithMale((animator, rigs, cam) =>
            {
                T.SamplePose(animator, TeacherAnimationSetup.LoadClip(TeacherNames.IdleBreathe), 0f);
                HandSemantics.Sample l = rigs[0].Measure(cam, null), r = rigs[1].Measure(cam, null);
                T.Log($"[El] işaret denetimi dinlenme: sol burulma {l.Twist:F0}° avuç·yukarı {l.NUp:F2} el tipi {l.Handed:F2}; " +
                      $"sağ burulma {r.Twist:F0}° avuç·yukarı {r.NUp:F2} el tipi {r.Handed:F2}");
                Assert.Greater(l.Twist, 30f, "dinlenmede sol (alttaki) el supinasyonda ölçülmeli");
                Assert.Greater(l.NUp, 0.3f, "dinlenmede sol avuç yukarı ölçülmeli");
                Assert.Less(r.Twist, -10f, "dinlenmede sağ (üstteki) el pronasyonda ölçülmeli");
                Assert.Less(r.NUp, 0f, "dinlenmede sağ avuç aşağı ölçülmeli");
                Assert.Greater(l.Handed, 0f, "sol el tipi");
                Assert.Greater(r.Handed, 0f, "sağ el tipi");
                AnimationClip enc = TeacherAnimationSetup.LoadClip(TeacherNames.Encourage);
                T.SamplePose(animator, enc, 0.5f * enc.length);
                HandSemantics.Sample e = rigs[1].Measure(cam, null);
                T.Log($"[El] işaret denetimi encourage %50 sağ: burulma {e.Twist:F0}°, avuç·yukarı {e.NUp:F2}, avuç·kamera {e.NCam:F2}, " +
                      $"parmak·öğrenci (yatay) {e.FCamH:F2}, başparmak dışa+yukarı {e.ThumbOutUp:F2}");
                Assert.That(e.Twist, Is.InRange(30f, 90f), "encourage'da sağ ön kol supinasyonda olmalı");
                Assert.Greater(e.UpCam, HandSemantics.OpenUpCam, "encourage'da sağ avuç yukarı/öğrenciye");
                Assert.GreaterOrEqual(e.NUp, HandSemantics.OfferUp, "encourage'da sağ avuç yukarı");
                T.Log($"[El] işaret denetimi encourage %50 sağ açık el: parmak bükümü (MCP/PIP/DIP) {e.FlexText()}, kıvrım toplamı en çok " +
                      $"{e.CurlSum:F0}°, parmak ucu·kamera {e.FingerCam:F2}, bilek ekstansiyonu {e.WristExt:F0}°, dirsek {e.Elbow:F0}°, " +
                      $"uç ekseni varsayım sapması {e.TipAxisError:F1}°");
                Assert.Less(e.TipAxisError, 5f, "parmak ucu yönü: ara falanksın çocuğa giden yerel yönü temel eksene oturmalı");
                Assert.LessOrEqual(e.CurlSum, HandSemantics.OfferCurlSum, "encourage'da parmaklar neredeyse düz");
                Assert.GreaterOrEqual(e.FingerCam, HandSemantics.OfferFingerCam, "encourage'da parmak uçları öğrenciye");
                Assert.Greater(e.CurlSum, 0f, "parmak bükümü avuca doğru + ölçülmeli (dinlenme iskeleti hafif bükük)");
            });
        }

        /// <summary>
        /// Test gerçekten yakalıyor mu: encourage (düzeltilmiş klip) önce olduğu gibi ölçülür ve geçer; sonra sağ el ön
        /// kol ekseni çevresinde 180° çevrilir (telefondaki ters el): (a) bütün karelerde çevrilince avuç aşağı/gövdeye,
        /// parmaklar gövdeye ve burulma sınırı; (b) klibin ortasından itibaren çevrilince ayrıca ±180 atlaması yakalanmalı;
        /// (c) Faz 7d incelemesi: parmakların her eklemi avuca doğru 25° bükülünce (telefondaki "pençe" el) parmak kıvrımı
        /// yakalanmalı.
        /// </summary>
        [Test]
        public void BrokenHand_Rotated180_IsCaught()
        {
            WithMale((animator, rigs, cam) =>
            {
                HandSemantics.Rig right = rigs[1];
                T.SamplePose(animator, TeacherAnimationSetup.LoadClip(TeacherNames.IdleBreathe), 0f);
                Assert.IsTrue(right.LearnHinge());
                Vector3 restLocal = animator.transform.InverseTransformPoint(right.Measure(cam, null).C);
                AnimationClip enc = TeacherAnimationSetup.LoadClip(TeacherNames.Encourage);
                int n = Mathf.FloorToInt(enc.length * Fps + 1e-3f) + 1;

                HandSemantics.Report Run(string label, System.Func<int, float> flip, float curl = 0f)
                {
                    var tr = new HandSemantics.Track { Side = right.Side, RestLocal = restLocal };
                    for (int f = 0; f < n; f++)
                    {
                        T.SamplePose(animator, enc, Mathf.Min(f / (float)Fps, enc.length));
                        float deg = flip(f);
                        if (deg != 0f)
                        {
                            HandSemantics.TwistHand(right, deg);
                        }
                        if (curl != 0f)
                        {
                            HandSemantics.CurlFingers(right, curl);
                        }
                        HandSemantics.Sample s = right.Measure(cam, null);
                        tr.Frames.Add(s);
                        tr.LocalCenters.Add(animator.transform.InverseTransformPoint(s.C));
                    }
                    HandSemantics.Report rep = HandSemantics.Check("Male", TeacherNames.Encourage, tr);
                    T.Log($"[El] bozma denemesi {label}: {rep.Summary}");
                    foreach (string fail in rep.Failures)
                    {
                        T.Log($"[El] bozma denemesi {label} YAKALANDI: {fail}");
                    }
                    return rep;
                }

                HandSemantics.Report clean = Run("bozulmamış", f => 0f);
                Assert.IsEmpty(clean.Failures, "bozulmamış encourage sözleşmeyi geçmeli: " + string.Join("; ", clean.Failures));
                Assert.Greater(clean.GestureFrames, 10, "encourage'da ana kare bulunmalı");

                HandSemantics.Report all = Run("bütün karelerde 180°", f => 180f);
                string a = string.Join("\n", all.Failures);
                // ön kol ekseni çevresinde 180°: avuç aşağı döner (parmaklar öğrenciye kaldığından avucun kameraya
                // bileşeni kalabilir; o zaman genel "yukarı+kamera" değil, encourage'ın "avuç yukarı" koşulu yakalar)
                Assert.That(a.Contains("avuç yukarı/öğrenciye değil") || a.Contains("avuç yukarı değil"), Is.True,
                    "ters avuç yakalanmalı: " + a);
                StringAssert.Contains("ön kol burulması", a, "burulma sınırı yakalanmalı");

                HandSemantics.Report mid = Run("klibin ortasından itibaren 180°", f => f >= n / 2 ? 180f : 0f);
                StringAssert.Contains("±180 atlaması", string.Join("\n", mid.Failures), "±180 atlaması yakalanmalı");

                HandSemantics.Report claw = Run("parmak eklemleri 25° bükük (pençe)", f => 0f, 25f);
                StringAssert.Contains("pençe", string.Join("\n", claw.Failures), "pençe el yakalanmalı");
            });
        }

        private static void WithMale(System.Action<Animator, HandSemantics.Rig[], Vector3> body)
        {
            var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(TeacherAnimationSetup.MaleModelPath));
            try
            {
                var animator = go.GetComponent<Animator>();
                animator.runtimeAnimatorController = null;
                HandSemantics.Rig[] rigs = { HandSemantics.Rig.Bind(animator, true), HandSemantics.Rig.Bind(animator, false) };
                Assert.IsTrue(rigs.All(r => r.Complete), "el kemikleri eksik");
                // telefon kamerası öğretmenin önünde göz hizasında (yön omuzlardan: öğretmenin sağı x yukarı)
                Vector3 rightDir = (rigs[1].Upper.position - rigs[0].Upper.position).normalized;
                Vector3 fwd = Vector3.Cross(rightDir, Vector3.up).normalized;
                Vector3 head = animator.GetBoneTransform(HumanBodyBones.Head).position;
                Vector3 cam = new Vector3(head.x, head.y - 0.05f, head.z) + 2.2f * fwd;
                body(animator, rigs, cam);
            }
            finally
            {
                T.StopSampling();
                Object.DestroyImmediate(go);
            }
        }
    }
}
