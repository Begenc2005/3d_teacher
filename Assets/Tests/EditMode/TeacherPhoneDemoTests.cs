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

        [TestCase(1080f, 2400f)] // 20:9 telefon
        [TestCase(720f, 1280f)]  // 16:9 ucuz telefon
        [TestCase(1080f, 1920f)]
        public void Layout_TeacherTopRight_BoardLeft_ControlsBelow(float w, float h)
        {
            var safe = new Rect(0f, 0f, w, h);
            TeacherPhoneDemo.ComputeLayout(safe, 0.54f, 1.85f, 0.58f, out Rect window, out Rect board, out Rect controls);
            Assert.AreEqual(safe.xMax, window.xMax, 0.5f, "pencere sağ kenarda");
            Assert.AreEqual(safe.yMax, window.yMax, 0.5f, "pencere üstte");
            Assert.AreEqual(1.85f, window.height / window.width, 0.01f, "pencere ~1:1,85");
            Assert.LessOrEqual(board.xMax, window.xMin, "tahta pencerenin solunda");
            Assert.Greater(board.width, safe.width * 0.3f, "tahta alanı");
            Assert.LessOrEqual(controls.yMax, window.yMin, "düğmeler pencerenin altında");
            Assert.Greater(controls.height, safe.height * 0.3f, "düğmelere yer");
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
            Assert.IsInstanceOf<AnimatorOverrideController>(demo.femaleController, "kadın override controller atanmamış");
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
            // Faz 5c: kadın, kadın iskeletli kliplerin override controller'ını kullanır
            RuntimeAnimatorController controller =
                TeacherAnimationSetup.ControllerFor(TeacherPhoneDemoSetup.ModelPath(character, lod));
            Assert.IsNotNull(controller);
            if (character == "TeacherFemale")
            {
                Assert.IsInstanceOf<AnimatorOverrideController>(controller);
            }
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
