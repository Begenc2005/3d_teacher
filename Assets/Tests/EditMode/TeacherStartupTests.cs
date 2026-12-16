using System.Collections;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text.RegularExpressions;
using NUnit.Framework;
using UmmanMekdep.Teacher.Demo;
using UmmanMekdep.Teacher.Editor;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using T = UmmanMekdep.Teacher.Tests.TeacherAnimationTests;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 7b: açılış kilitlenmesin. Faz 7a APK'sı telefonda koyu gri ekranda kalıyordu: TeacherPhoneDemo.Prewarm'daki
    /// Shader.WarmupAllShaders() mobilde URP'nin bütün varyantlarını ana iş parçacığında derlemeye kalkıyordu.
    /// (1) Projede bu çağrı yok; (2) demo yalnız kullanılan varyantların koleksiyonunu kademeli ısıtır;
    /// (3) Start() ve ilk kareler (Update + ısınma adımı) 100 ms'yi aşan eşzamanlı iş yapmaz, ilk karede "Loading…"
    /// ekranı açıktır, ısınma bütçesi (1 sn) aşılmaz ve sonunda ekran kalkar. Düzenleyicide kareler elle (yansıma ile
    /// Update + eşyordamın MoveNext'i) ilerletilir; cihaz süresi değil, işin kare başına bölünüşü denetlenir.
    /// </summary>
    public class TeacherStartupTests
    {
        private const double FrameBudgetMs = 100.0;
        private const BindingFlags Any = BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public;

        [OneTimeSetUp]
        public void Setup()
        {
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
        }

        [Test]
        public void Project_DoesNotCallWarmupAllShaders()
        {
            var call = new Regex(@"\b" + "Warmup" + "AllShaders" + @"\s*\(");
            var lineComment = new Regex(@"//.*$", RegexOptions.Multiline);
            var blockComment = new Regex(@"/\*.*?\*/", RegexOptions.Singleline);
            var literal = new Regex(@"""(?:\\.|[^""\\\n])*"""); // dize sabitleri (çağrı değil)
            var hits = Directory.GetFiles("Assets", "*.cs", SearchOption.AllDirectories)
                .Where(f => call.IsMatch(lineComment.Replace(literal.Replace(blockComment.Replace(File.ReadAllText(f), ""), "\"\""), "")))
                .ToList();
            Assert.IsEmpty(hits, "Shader." + "Warmup" + "AllShaders() mobilde açılışı kilitler: " + string.Join(", ", hits));
        }

        [Test]
        public void DemoScene_HasSmallShaderVariantCollection()
        {
            Scene scene = EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single);
            TeacherPhoneDemo demo = scene.GetRootGameObjects().SelectMany(g => g.GetComponentsInChildren<TeacherPhoneDemo>(true)).First();
            Assert.IsNotNull(demo.shaderVariants, "ısınma koleksiyonu bağlı değil");
            int n = demo.shaderVariants.variantCount;
            T.Log($"[Açılış] ısınma koleksiyonu: {demo.shaderVariants.shaderCount} gölgelendirici, {n} varyant; bütçe {demo.warmupBudget:0.0} sn, " +
                  $"kare başına {demo.warmupVariantsPerFrame}");
            Assert.Greater(n, 0);
            Assert.LessOrEqual(n, 600, "koleksiyon yalnız kullanılan malzemelerin varyantlarını içermeli");
            Assert.LessOrEqual(demo.warmupBudget, 1f);
        }

        [Test]
        public void Startup_ShowsLoading_NoLongSyncWork_WarmupWithinBudget()
        {
            LogAssert.ignoreFailingMessages = true; // düzenleyicide eşyordam/ekran uyarıları
            try
            {
                Run(timed: false); // ilk çalıştırma: JIT ve yazı tipi önbellekleri (ölçülmez)
                Run(timed: true);
            }
            finally
            {
                LogAssert.ignoreFailingMessages = false;
            }
        }

        private static void Run(bool timed)
        {
            Scene scene = EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single);
            TeacherPhoneDemo demo = scene.GetRootGameObjects().SelectMany(g => g.GetComponentsInChildren<TeacherPhoneDemo>(true)).First();
            System.Type type = typeof(TeacherPhoneDemo);
            MethodInfo awake = type.GetMethod("Awake", Any), start = type.GetMethod("Start", Any);
            MethodInfo update = type.GetMethod("Update", Any), prewarm = type.GetMethod("Prewarm", Any);
            Assert.IsNotNull(start);
            Assert.IsNotNull(prewarm);

            // Düzenleyici bir varyantı ilk kullanımda derler (yüzlerce ms; cihazda varyantlar APK'da derlenmiş gelir ve
            // ısınma yalnız GPU programını oluşturur). Ölçülen çalıştırmada derleme önbelleği önceden doldurulur ve demo
            // ısınmamış bir kopya ile başlar: kare başına ölçülen iş, cihazdaki gibi bizim kodumuz + program oluşturma.
            ShaderVariantCollection clone = null;
            if (timed && demo.shaderVariants != null)
            {
                demo.shaderVariants.WarmUp();
                clone = Object.Instantiate(demo.shaderVariants);
                demo.shaderVariants = clone;
            }
            try
            {
                Measure(demo, timed, awake, start, update, prewarm);
            }
            finally
            {
                if (clone != null)
                {
                    Object.DestroyImmediate(clone);
                }
            }
        }

        private static void Measure(TeacherPhoneDemo demo, bool timed, MethodInfo awake, MethodInfo start, MethodInfo update, MethodInfo prewarm)
        {
            var sw = Stopwatch.StartNew();
            awake?.Invoke(demo, null);
            try
            {
                start.Invoke(demo, null);
            }
            catch (TargetInvocationException e) when (e.InnerException != null &&
                                                    e.InnerException.Message.Contains("oroutine"))
            {
                // düzenleyicide StartCoroutine reddedilirse: Start'ın geri kalanı zaten bitti
            }
            double startMs = sw.Elapsed.TotalMilliseconds;

            GameObject loading = GameObject.Find("Loading");
            Assert.IsNotNull(loading, "ilk karede Loading ekranı yok");
            Assert.IsTrue(loading.activeInHierarchy, "ilk karede Loading ekranı görünür olmalı");
            Assert.IsFalse(demo.Ready);

            var it = (IEnumerator)prewarm.Invoke(demo, null);
            double worst = 0, worstAll = 0;
            int frames = 0, worstFrame = 0;
            var total = Stopwatch.StartNew();
            while (!demo.Ready && frames < 5000)
            {
                sw.Restart();
                update?.Invoke(demo, null);
                bool more = it.MoveNext();
                double ms = sw.Elapsed.TotalMilliseconds;
                frames++;
                if (frames <= 3)
                {
                    worst = System.Math.Max(worst, ms);
                }
                if (ms > worstAll)
                {
                    worstAll = ms;
                    worstFrame = frames;
                }
                if (!more)
                {
                    break;
                }
            }
            double warmMs = total.Elapsed.TotalMilliseconds;
            if (timed)
            {
                T.Log($"[Açılış] Start {startMs:0.0} ms; ilk 3 kare en uzun {worst:0.0} ms, bütün kareler en uzun {worstAll:0.0} ms (kare {worstFrame}); ısınma {frames} kare, {warmMs:0} ms " +
                      $"({demo.shaderVariants?.warmedUpVariantCount ?? 0}/{demo.shaderVariants?.variantCount ?? 0} varyant)");
                Assert.Less(startMs, FrameBudgetMs, $"Start() {startMs:0.0} ms");
                Assert.Less(worstAll, FrameBudgetMs, $"kare {worstFrame}: {worstAll:0.0} ms eşzamanlı iş");
                Assert.IsTrue(demo.Ready, "ısınma bitmedi");
                Assert.LessOrEqual(warmMs, 1000.0 * demo.warmupBudget + FrameBudgetMs, "ısınma bütçesi aşıldı");
                Assert.IsFalse(loading.activeInHierarchy, "ısınmadan sonra Loading ekranı kalkmalı");
            }
        }
    }
}
