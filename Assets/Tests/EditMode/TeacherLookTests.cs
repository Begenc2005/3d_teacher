using System.IO;
using System.Linq;
using NUnit.Framework;
using UmmanMekdep.Teacher.Demo;
using UmmanMekdep.Teacher.Editor;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Görünüm ayarları (Faz 3): renk uzayı, doku içe aktarma, cilt gölgelendiricisi, URP (HDR, yumuşak gölge),
    /// demo sahnesinin stüdyo ışığı ve ortam SH'si.
    /// </summary>
    public class TeacherLookTests
    {
        [OneTimeSetUp]
        public void Setup()
        {
            ProjectSetup.EnsureUrp();
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
        }

        [Test]
        public void Player_UsesLinearColorSpace()
        {
            Assert.AreEqual(ColorSpace.Linear, PlayerSettings.colorSpace);
        }

        [Test]
        public void Textures_DataMapsAreNotSrgb()
        {
            string[] guids = AssetDatabase.FindAssets("t:Texture2D", new[] { "Assets/Characters" });
            Assert.Greater(guids.Length, 0);
            foreach (string guid in guids)
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                var ti = (TextureImporter)AssetImporter.GetAtPath(path);
                string n = Path.GetFileNameWithoutExtension(path);
                if (n.EndsWith("_Normal"))
                {
                    Assert.AreEqual(TextureImporterType.NormalMap, ti.textureType, path);
                    Assert.IsFalse(ti.sRGBTexture, path + " sRGB açık");
                }
                else if (n.EndsWith("_MetallicSmoothness"))
                {
                    Assert.IsFalse(ti.sRGBTexture, path + " sRGB açık (veri dokusu)");
                }
                else if (n.EndsWith("_BaseColor"))
                {
                    Assert.IsTrue(ti.sRGBTexture, path + " renk dokusu sRGB olmalı");
                }
            }
        }

        [TestCase(TeacherLook.SkinShaderName)]
        [TestCase(TeacherLook.HairShaderName)]
        public void Shader_CompilesAndIsSupported(string name)
        {
            Shader s = Shader.Find(name);
            Assert.IsNotNull(s, name + " yok");
            Assert.IsTrue(s.isSupported, name + " bu platformda desteklenmiyor");
            Assert.IsFalse(ShaderUtil.ShaderHasError(s), name + " derleme hatası: " +
                string.Join("; ", ShaderUtil.GetShaderMessages(s).Select(m => m.message)));
        }

        [TestCase("TeacherMale", "LOD0")]
        [TestCase("TeacherMale", "LOD1")]
        [TestCase("TeacherFemale", "LOD0")]
        [TestCase("TeacherFemale", "LOD1")]
        public void Materials_SkinShaderAndSettings(string character, string lod)
        {
            var go = AssetDatabase.LoadAssetAtPath<GameObject>($"Assets/Characters/{character}/{character}_{lod}.fbx");
            Assert.IsNotNull(go);
            var mats = go.GetComponentsInChildren<Renderer>(true).SelectMany(r => r.sharedMaterials)
                .Where(m => m != null).Distinct().ToList();
            Assert.That(mats.Any(m => TeacherLook.UsesSkinShader(m.name)), "Cilt materyali yok");
            foreach (Material m in mats)
            {
                if (TeacherLook.UsesSkinShader(m.name))
                {
                    Assert.AreEqual(TeacherLook.SkinShaderName, m.shader.name, m.name);
                    if (!m.name.EndsWith("_Misc"))
                    {
                        float smooth = m.GetFloat("_SkinSmoothness");
                        Assert.That(smooth, Is.InRange(0.35f, 0.45f), m.name + " cilt pürüzsüzlüğü");
                    }
                    Assert.That(m.GetFloat("_EyeSmoothness"), Is.GreaterThanOrEqualTo(0.85f), m.name + " göz pürüzsüzlüğü");
                }
                else if (m.name.EndsWith("_Cards"))
                {
                    Assert.AreEqual(TeacherLook.HairShaderName, m.shader.name, m.name);
                }
                else
                {
                    Assert.AreEqual("Universal Render Pipeline/Lit", m.shader.name, m.name);
                }
                if (m.name.EndsWith("_Cards"))
                {
                    Assert.IsTrue(m.IsKeywordEnabled("_ALPHATEST_ON"), m.name + " alfa kesim kapalı");
                    Assert.AreEqual(TeacherLook.CardsCutoff, m.GetFloat("_Cutoff"), 1e-4f);
                    // çekirdek + yumuşak saçak (gölgelendiricide iki geçiş), cilt opak kuyruktan sonra
                    Assert.AreEqual((int)UnityEngine.Rendering.RenderQueue.AlphaTest, m.renderQueue, m.name);
                    Assert.AreEqual(2, m.passCount - (m.FindPass("ShadowCaster") >= 0 ? 1 : 0), m.name + " çekirdek + saçak");
                }
            }
        }

        [TestCase("TeacherMale", "LOD0")]
        [TestCase("TeacherMale", "LOD1")]
        [TestCase("TeacherFemale", "LOD0")]
        [TestCase("TeacherFemale", "LOD1")]
        public void Models_UseImportedNormals(string character, string lod)
        {
            var mi = (ModelImporter)AssetImporter.GetAtPath($"Assets/Characters/{character}/{character}_{lod}.fbx");
            Assert.IsNotNull(mi);
            Assert.AreEqual(ModelImporterNormals.Import, mi.importNormals);
            Assert.AreEqual(ModelImporterNormals.None, mi.importBlendShapeNormals);
            Assert.IsFalse(TeacherModelPostprocessor.GetLegacyBlendShapeNormals(mi),
                "eski yöntem normalleri yeniden hesaplar: yüzde hale lekeleri");
        }

        [Test]
        public void Urp_HdrSoftShadowsPostProcessing()
        {
            var asset = GraphicsSettings.defaultRenderPipeline as UniversalRenderPipelineAsset;
            Assert.IsNotNull(asset);
            Assert.IsTrue(asset.supportsHDR, "HDR kapalı: tonemapping için gerekli");
            Assert.IsTrue(asset.supportsMainLightShadows);
            var so = new SerializedObject(asset);
            Assert.IsTrue(so.FindProperty("m_SoftShadowsSupported").boolValue, "yumuşak gölge kapalı");
            Assert.AreEqual(1, so.FindProperty("m_ShadowCascadeCount").intValue, "mobilde tek kaskad");
        }

        [Test]
        public void DemoScene_HasStudioLightsAndLook()
        {
            Scene scene = EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single);
            Light[] lights = scene.GetRootGameObjects().SelectMany(g => g.GetComponentsInChildren<Light>(true)).ToArray();
            string[] names = lights.Select(l => l.name).ToArray();
            CollectionAssert.IsSubsetOf(new[] { "Key Light", "Fill Light", "Rim Light" }, names);
            Light key = lights.First(l => l.name == "Key Light");
            Assert.AreEqual(LightShadows.Soft, key.shadows, "ana ışık yumuşak gölgeli olmalı");
            Assert.Less(key.shadowStrength, 0.8f, "ağır gölge");
            foreach (Light l in lights.Where(l => l != key))
            {
                Assert.Less(l.intensity, key.intensity, l.name + " ana ışıktan güçlü");
            }
            Camera cam = Object.FindFirstObjectByType<Camera>();
            Assert.IsNotNull(cam.GetComponent<TeacherStudioLook>(), "TeacherStudioLook yok");
            Assert.IsTrue(cam.GetComponent<Volume>().isGlobal);
            Assert.IsTrue(cam.GetUniversalAdditionalCameraData().renderPostProcessing, "kamerada son işlem kapalı");
            var face = Object.FindFirstObjectByType<FaceMoodController>();
            Assert.IsNotNull(face, "FaceMoodController yok (dinlenme gülümsemesi)");
            Assert.IsTrue(face.enabled);
        }

        [Test]
        public void TrilightProbe_EvaluatesToTargets()
        {
            var sky = new Color(0.4f, 0.42f, 0.45f);
            var eq = new Color(0.3f, 0.3f, 0.3f);
            var ground = new Color(0.1f, 0.09f, 0.08f);
            SphericalHarmonicsL2 sh = TeacherStudioLook.TrilightProbe(sky, eq, ground);
            var results = new Color[3];
            sh.Evaluate(new[] { Vector3.up, Vector3.right, Vector3.down }, results);
            Color[] want = { sky, eq, ground };
            for (int i = 0; i < 3; i++)
            {
                for (int c = 0; c < 3; c++)
                {
                    Assert.AreEqual(want[i][c], results[i][c], 1e-3f, $"yön {i} kanal {c}");
                }
            }
            // ufuk her yönde aynı
            results = new Color[2];
            sh.Evaluate(new[] { Vector3.forward, Vector3.left }, results);
            Assert.AreEqual(eq.r, results[0].r, 1e-3f);
            Assert.AreEqual(eq.r, results[1].r, 1e-3f);
        }

        [Test]
        public void CubeFaceDirections_AreUnitAndOnTheirFace()
        {
            Assert.AreEqual(Vector3.right, TeacherStudioLook.FaceDirection(CubemapFace.PositiveX, 0f, 0f));
            Assert.AreEqual(Vector3.up, TeacherStudioLook.FaceDirection(CubemapFace.PositiveY, 0f, 0f));
            Assert.AreEqual(Vector3.back, TeacherStudioLook.FaceDirection(CubemapFace.NegativeZ, 0f, 0f));
            Assert.AreEqual(1f, TeacherStudioLook.FaceDirection(CubemapFace.NegativeY, 0.7f, -0.4f).magnitude, 1e-5f);
        }
    }
}
