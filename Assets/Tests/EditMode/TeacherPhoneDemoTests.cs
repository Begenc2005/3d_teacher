using System.Linq;
using NUnit.Framework;
using UmmanMekdep.Teacher.Demo;
using UmmanMekdep.Teacher.Editor;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>Telefon demosu: kadraj yerleşimi (kılavuz bölüm 7), sahne bağlantıları, çalışırken kurulan öğretmen.</summary>
    public class TeacherPhoneDemoTests
    {
        [OneTimeSetUp]
        public void Setup()
        {
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
        }

        /// <summary>Faz 7: arayüz İngilizce, bütün metinler tek tabloda; eksik dil/anahtar İngilizceye düşer.</summary>
        [Test]
        public void UiStrings_EnglishTableComplete_FallbackWorks()
        {
            var keys = (UiStrings.Key[])System.Enum.GetValues(typeof(UiStrings.Key));
            CollectionAssert.AreEquivalent(keys, UiStrings.KeysOf(UiStrings.English), "İngilizce tablo eksiksiz");
            string saved = UiStrings.Language;
            try
            {
                UiStrings.Language = UiStrings.English;
                foreach (UiStrings.Key k in keys)
                {
                    string s = UiStrings.Get(k);
                    Assert.IsFalse(string.IsNullOrWhiteSpace(s), k.ToString());
                    Assert.IsFalse(s.IndexOfAny("çğıöşüÇĞİÖŞÜňýžäÄŇÝŽ".ToCharArray()) >= 0, k + ": İngilizce metinde Türkçe/Türkmence harf: " + s);
                }
                Assert.AreEqual("Male teacher", UiStrings.Get(UiStrings.Key.MaleTeacher));
                Assert.AreEqual("Female teacher", UiStrings.Get(UiStrings.Key.FemaleTeacher));
                Assert.AreEqual("LOD1 (light)", UiStrings.Get(UiStrings.Key.Lod1));
                Assert.AreEqual("Target 60 FPS", UiStrings.Format(UiStrings.Key.TargetFps, 60));
                Assert.AreEqual("Sample sentence (TK + RU)", UiStrings.Get(UiStrings.Key.SampleSentence));
                Assert.AreEqual("Board", UiStrings.Get(UiStrings.Key.Board));
                Assert.AreEqual("Gesture: greet", UiStrings.Format(UiStrings.Key.Gesture, "greet"));
                StringAssert.Contains("longest frame 33 ms", UiStrings.Format(UiStrings.Key.FpsLine, 59.9f, 33f));
                StringAssert.StartsWith("target 30", UiStrings.Format(UiStrings.Key.TargetLine, 30, 1, 43f));

                // Türkmence tablo henüz yok: İngilizceye düşer; eklenince o kullanılır
                UiStrings.Language = UiStrings.Turkmen;
                Assert.AreEqual("Board", UiStrings.Get(UiStrings.Key.Board));
                UiStrings.SetTable(UiStrings.Turkmen, new System.Collections.Generic.Dictionary<UiStrings.Key, string>
                {
                    [UiStrings.Key.Board] = "Tagta",
                });
                Assert.AreEqual("Tagta", UiStrings.Get(UiStrings.Key.Board));
                Assert.AreEqual("Male teacher", UiStrings.Get(UiStrings.Key.MaleTeacher), "eksik anahtar İngilizceye düşer");
            }
            finally
            {
                UiStrings.SetTable(UiStrings.Turkmen, new System.Collections.Generic.Dictionary<UiStrings.Key, string>());
                UiStrings.Language = saved;
            }
        }

        /// <summary>Faz 7: düşük uç cihaz algısı ve uyarlamalı 30 FPS kararı.</summary>
        [Test]
        public void FrameRate_LowEndAndAdaptiveDrop()
        {
            Assert.IsTrue(TeacherPhoneDemo.IsLowEndDevice(2048, 8), "2 GB bellek");
            Assert.IsTrue(TeacherPhoneDemo.IsLowEndDevice(6144, 4), "4 çekirdek");
            Assert.IsFalse(TeacherPhoneDemo.IsLowEndDevice(6144, 8));
            Assert.IsTrue(TeacherPhoneDemo.ShouldDropTo30(60, 42f, 50f, false));
            Assert.IsFalse(TeacherPhoneDemo.ShouldDropTo30(60, 42f, 50f, true), "kullanıcı elle seçtiyse dokunma");
            Assert.IsFalse(TeacherPhoneDemo.ShouldDropTo30(60, 58f, 50f, false));
            Assert.IsFalse(TeacherPhoneDemo.ShouldDropTo30(30, 25f, 50f, false));
            Assert.AreEqual(0.0427f, VisemeDriver.LatencyFromBuffers(512, 4, 48000), 1e-3f, "512x4 @48 kHz ≈ 43 ms");
            Assert.AreEqual(0.15f, VisemeDriver.LatencyFromBuffers(4096, 4, 48000), 1e-4f, "üst sınır");
            Assert.AreEqual(0f, VisemeDriver.LatencyFromBuffers(0, 4, 48000));
        }

        [Test]
        public void DemoScene_HasClassroomBoard()
        {
            Scene scene = EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single);
            TeacherBoard board = scene.GetRootGameObjects().SelectMany(g => g.GetComponentsInChildren<TeacherBoard>(true)).FirstOrDefault();
            Assert.IsNotNull(board, "demo sahnesinde 3D tahta yok");
            GameObject teacher = scene.GetRootGameObjects().First(g => g.name == "Teacher");
            Vector3 local = teacher.transform.InverseTransformPoint(board.PointWorld);
            Assert.Greater(local.x, 0.3f, "tahta öğretmenin sağında (ekranda solda)");
            Assert.Less(local.z, 0f, "tahta öğretmenin hafif arkasında");
            Assert.IsNotNull(board.transform.Find("Surface"));
            Assert.IsNull(board.GetComponentInChildren<Collider>(), "tahtada çarpıştırıcı olmamalı");
            Renderer surface = board.transform.Find("Surface").GetComponent<Renderer>();
            Assert.IsNotNull(surface.sharedMaterial);
            Color c = surface.sharedMaterial.GetColor("_BaseColor");
            Assert.Less(Mathf.Abs(c.r - TeacherBoard.SurfaceColor.r) + Mathf.Abs(c.g - TeacherBoard.SurfaceColor.g) +
                        Mathf.Abs(c.b - TeacherBoard.SurfaceColor.b), 0.01f, "tahta yüzeyi yeşil (Faz 6 paneliyle aynı renk)");
        }

        [Test]
        public void DemoScene_HasPhoneDemoWithAllModels()
        {
            Scene scene = EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single);
            TeacherPhoneDemo demo = scene.GetRootGameObjects().SelectMany(g => g.GetComponentsInChildren<TeacherPhoneDemo>(true)).FirstOrDefault();
            Assert.IsNotNull(demo, "Phone Demo yok");
            Assert.IsNotNull(demo.maleLod0);
            Assert.IsNotNull(demo.maleLod1);
            Assert.IsNotNull(demo.femaleLod0);
            Assert.IsNotNull(demo.femaleLod1);
            Assert.IsNotNull(demo.controller);
            Assert.IsNotNull(demo.teacherCamera);
            Assert.IsNotNull(demo.initialTeacher);
            Assert.IsNotNull(demo.teacherCamera.GetComponent<TeacherFraming>());
            CollectionAssert.AreEqual(new[] { "TeacherPackets/salam_tk.json", "TeacherPackets/privet_ru.json" }, demo.samplePackets);
            Assert.AreEqual(ProjectSetup.DemoScenePath, EditorBuildSettings.scenes.First(s => s.enabled).path, "APK açılış sahnesi");
        }

        [TestCase("TeacherMale", 1)]
        [TestCase("TeacherFemale", 0)]
        public void RigBuilder_BuildsCompleteTeacher(string character, int lod)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(TeacherPhoneDemoSetup.ModelPath(character, lod));
            var controller = AssetDatabase.LoadAssetAtPath<RuntimeAnimatorController>(TeacherAnimationSetup.ControllerPath);
            GameObject rig = TeacherRigBuilder.Build(prefab, controller);
            try
            {
                Assert.IsNotNull(rig.GetComponent<AudioSource>());
                Assert.IsNotNull(rig.GetComponent<VisemeDriver>());
                Assert.IsNotNull(rig.GetComponent<BlinkController>());
                Assert.IsNotNull(rig.GetComponent<GazeController>());
                Assert.IsNotNull(rig.GetComponent<GestureController>());
                Assert.IsNotNull(rig.GetComponent<FaceMoodController>());
                Assert.IsNotNull(rig.GetComponent<TeacherPacketPlayer>());
                var animator = rig.GetComponentInChildren<Animator>();
                Assert.AreSame(controller, animator.runtimeAnimatorController);
                Assert.IsTrue(animator.isHuman);
                int tris = TeacherRigBuilder.TriangleCount(rig);
                Assert.LessOrEqual(tris, lod == 0 ? 25000 : 10000, "üçgen bütçesi");
                Assert.Greater(tris, 1000);
            }
            finally
            {
                Object.DestroyImmediate(rig);
            }
        }
    }
}
