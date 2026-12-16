using System.Collections;
using System.Collections.Generic;
using NUnit.Framework;
using UmmanMekdep.Teacher.Demo;
using UmmanMekdep.Teacher.Editor;
using UmmanMekdep.Teacher.Tests.Probes;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.TestTools;
using T = UmmanMekdep.Teacher.Tests.TeacherAnimationTests;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 7c: bilek her karede insan sınırlarında, kol ağzı bileğe oturuyor; telefondaki gibi ÇALIŞMA ANINDA ölçülür:
    /// demo sahnesi oynatma kipinde açılır (TeacherPhoneDemo, Animator + controller, GestureController geçişleri ve katman
    /// ağırlığı, GazeController, FaceMood, Blink, Viseme, ArmHelperBones hepsi açık), kalite seviyesi Android'inki,
    /// kare süresi sabit 1/30 sn (Time.captureFramerate). İki öğretmen × 12 klip: her klip demo düğmesindeki gibi
    /// (PlayGesture) baştan sona ve dönüş geçişiyle birlikte her karede ölçülür (WristProbe).
    /// </summary>
    public class TeacherWristRuntimeTests
    {
        public const float MaxFlex = 60f;       // fleksiyon/ekstansiyon
        public const float MaxDeviation = 25f;  // radyal/ulnar
        public const float MaxHandTwist = 30f;  // el kemiğinde (en uçtaki ön kol burulma kemiğine göre)
        public const float MaxCuffGap = 0.015f; // kol ağzı ile bilek derisi arası açılma (bağlama pozuna göre), m
        private const int Fps = 30;

        private sealed class Stat
        {
            public float Flex, Dev, Twist, ForeTwist, Gap, Drift, Gap2;
            public string FlexAt = "", DevAt = "", TwistAt = "", GapAt = "";
            public float FlexMin = 999f, FlexMax = -999f, DevMin = 999f, DevMax = -999f;
            public int Frames;
        }

        [OneTimeSetUp]
        public void Setup()
        {
            if (Application.isPlaying)
            {
                return; // EnterPlayMode'daki etki alanı yeniden yüklemesinden sonra yeniden çağrılır: sahne açılamaz
            }
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
        }

        [UnityTest]
        [Timeout(1800000)]
        public IEnumerator AllClips_WristWithinHumanLimits_AtRuntime()
        {
            EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single);
            yield return new EnterPlayMode();
            // Ölçüm ayrı bir eş yordamda: EnterPlayMode'daki etki alanı yeniden yüklemesinde bu yineleyicinin
            // alanları geri yüklenir ama kapanış (lambda) nesneleri yüklenmez; kapanış yeniden yüklemeden sonra kurulmalı.
            var run = new RuntimeRun();
            yield return run.Measure();
            string report = run.Failures;
            yield return new ExitPlayMode();
            Assert.IsTrue(string.IsNullOrEmpty(report),
                $"Bilek sınırları (fleks ±{MaxFlex}°, sapma ±{MaxDeviation}°, el burulması ±{MaxHandTwist}°, " +
                $"kol ağzı ≤{MaxCuffGap * 1000f} mm) aşıldı:\n" + report);
        }

        private sealed class RuntimeRun
        {
            public string Failures;

            public IEnumerator Measure()
            {
                int quality = QualitySettings.GetQualityLevel();
                int android = AndroidQualityLevel();
                QualitySettings.SetQualityLevel(android, true);
                int skinBones = WristProbe.BonesFor(QualitySettings.skinWeights);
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
                    T.Log($"[Bilek] kalite seviyesi {QualitySettings.names[android]} (Android), deri kemik sayısı {skinBones}");

                    foreach (TeacherPhoneDemo.Gender g in new[] { TeacherPhoneDemo.Gender.Male, TeacherPhoneDemo.Gender.Female })
                    {
                        demo.Select(g, 0);
                        for (int i = 0; i < 5; i++)
                        {
                            yield return null;
                        }
                        GameObject go = demo.CurrentTeacher;
                        Assert.IsNotNull(go);
                        var gestures = go.GetComponentInChildren<GestureController>();
                        var probe = new WristProbe(go);
                        Assert.AreEqual(2, probe.SideCount, g + ": bilek kemikleri bulunamadı");
                        T.Log($"[Bilek] {g}: kol ağzı köşe sayısı {probe.CuffVertexCount}");
                        var hook = go.AddComponent<LateFrameHook>();
                        Assert.IsNotNull(hook, "kare sonu kancası eklenemedi");
                        foreach (string clip in TeacherNames.AllClips)
                        {
                            var stats = new Dictionary<string, Stat> { ["Left"] = new Stat(), ["Right"] = new Stat() };
                            demo.PlayGesture(clip);
                            AnimationClip asset = TeacherAnimationSetup.LoadClip(clip);
                            Assert.IsNotNull(asset, clip + " klibi yüklenemedi");
                            int minFrames = Mathf.CeilToInt(asset.length * Fps) + 4;
                            int frame = 0;
                            hook.Tick = () =>
                            {
                                foreach ((string side, WristProbe.Sample s) in probe.Measure(skinBones))
                                {
                                    Accumulate(stats[side], s, frame);
                                }
                                frame++;
                            };
                            int tail = -1;
                            // Düzenleyici güncellemesi (yield) oyuncu karesinden çok daha sık döner: sınır kare sayısı ve
                            // gerçek zamanla (CI yazılım çizimiyle ~7 kare/sn)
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
                            foreach (KeyValuePair<string, Stat> kv in stats)
                            {
                                Stat st = kv.Value;
                                string line = $"{g} {clip} {kv.Key}: {st.Frames} kare, fleks {st.FlexMin:F1}..{st.FlexMax:F1}° ({st.FlexAt}), " +
                                              $"sapma {st.DevMin:F1}..{st.DevMax:F1}° ({st.DevAt}), el burulması {st.Twist:F1}° ({st.TwistAt}), " +
                                              $"el-ön kol burulması {st.ForeTwist:F1}°, kol ağzı açılması {st.Gap * 1000f:F1} mm ({st.GapAt}), " +
                                              $"halka kayması {st.Drift * 1000f:F1} mm (2 kemikli deriyle açılma {st.Gap2 * 1000f:F1} mm)";
                                T.Log("[Bilek] " + line);
                                if (st.Flex > MaxFlex || st.Dev > MaxDeviation || st.Twist > MaxHandTwist || st.Gap > MaxCuffGap)
                                {
                                    failures.Add(line);
                                }
                            }
                        }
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

        private static void Accumulate(Stat st, WristProbe.Sample s, int f)
        {
            st.Frames++;
            st.FlexMin = Mathf.Min(st.FlexMin, s.Flex);
            st.FlexMax = Mathf.Max(st.FlexMax, s.Flex);
            st.DevMin = Mathf.Min(st.DevMin, s.Dev);
            st.DevMax = Mathf.Max(st.DevMax, s.Dev);
            if (Mathf.Abs(s.Flex) > st.Flex)
            {
                st.Flex = Mathf.Abs(s.Flex);
                st.FlexAt = "kare " + f;
            }
            if (Mathf.Abs(s.Dev) > st.Dev)
            {
                st.Dev = Mathf.Abs(s.Dev);
                st.DevAt = "kare " + f;
            }
            if (Mathf.Abs(s.Twist) > st.Twist)
            {
                st.Twist = Mathf.Abs(s.Twist);
                st.TwistAt = "kare " + f;
            }
            st.ForeTwist = Mathf.Max(st.ForeTwist, Mathf.Abs(s.ForeTwist));
            if (s.CuffGap > st.Gap)
            {
                st.Gap = s.CuffGap;
                st.GapAt = "kare " + f;
            }
            st.Drift = Mathf.Max(st.Drift, s.CuffDrift);
            st.Gap2 = Mathf.Max(st.Gap2, s.CuffGap2);
        }

        /// <summary>
        /// Faz 7c: telefonda bilekte kol ağzı köşeleri (el + ön kol burulma + başparmak kemiği) 2 kemikle derilince
        /// üçüncü kemik düşüyor, manşet bilekten ayrılıyordu: Android kalite seviyesi köşe başına 4 kemik kullanır
        /// (modeller ≤4 ağırlıkla dışa aktarılır).
        /// </summary>
        [Test]
        public void AndroidQuality_SkinsWithFourBones()
        {
            int before = QualitySettings.GetQualityLevel();
            try
            {
                QualitySettings.SetQualityLevel(AndroidQualityLevel(), false);
                Assert.GreaterOrEqual(WristProbe.BonesFor(QualitySettings.skinWeights), 4,
                    $"Android kalite seviyesi ({QualitySettings.names[AndroidQualityLevel()]}) köşe başına 4 kemikle derilmeli");
            }
            finally
            {
                QualitySettings.SetQualityLevel(before, false);
            }
        }

        /// <summary>Android'in varsayılan kalite seviyesi (ProjectSettings: m_PerPlatformDefaultQuality).</summary>
        internal static int AndroidQualityLevel()
        {
            string text = System.IO.File.ReadAllText("ProjectSettings/QualitySettings.asset");
            int i = text.IndexOf("m_PerPlatformDefaultQuality:", System.StringComparison.Ordinal);
            Assert.GreaterOrEqual(i, 0);
            int j = text.IndexOf("Android:", i, System.StringComparison.Ordinal);
            Assert.GreaterOrEqual(j, 0);
            int end = text.IndexOf('\n', j);
            return int.Parse(text.Substring(j + 8, end - j - 8).Trim());
        }
    }
}
