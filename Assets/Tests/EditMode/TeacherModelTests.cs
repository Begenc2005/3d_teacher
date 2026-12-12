using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Öğretmen modellerini (Assets/Characters/*) kılavuzla karşılaştırır: docs/kilavuz.md bölüm 3–5.
    /// Adlar TeacherNames.cs'den; sınırlar kılavuzdaki tablodan. Modeller Git LFS'tedir: CI'da
    /// checkout'ta LFS çekilmezse "Model bulunamadı" ile düşer.
    /// </summary>
    public class TeacherModelTests
    {
        private const int MaxBones = 70;
        private const int MaxWeightsPerVertex = 4;

        private static readonly string[] Characters = { "TeacherMale", "TeacherFemale" };

        private sealed class LodSpec
        {
            public string Name;
            public int MaxTriangles;
            public int MaxTextureSize;
            public int MaxMaterials;
        }

        private static readonly LodSpec[] Lods =
        {
            new LodSpec { Name = "LOD0", MaxTriangles = 25000, MaxTextureSize = 2048, MaxMaterials = 4 },
            new LodSpec { Name = "LOD1", MaxTriangles = 10000, MaxTextureSize = 1024, MaxMaterials = 3 },
        };

        /// <summary>Kılavuz bölüm 2–3: baş, kıyafet ve saç/başörtüsü ayrı mesh'ler; gözler ayrı.</summary>
        private static readonly string[] RequiredMeshes = { "Head", "Body", "Eyes", "Outfit" };

        /// <summary>İçe aktarma sırasından bağımsız olsun: materyal dokuları ve Humanoid eşlemesi tamam mı.</summary>
        [OneTimeSetUp]
        public void EnsureImportedCharacters()
        {
            UmmanMekdep.Teacher.Editor.TeacherModelPostprocessor.VerifyAll();
        }

        public static IEnumerable<TestCaseData> Models()
        {
            foreach (string c in Characters)
            {
                foreach (LodSpec l in Lods)
                {
                    yield return new TestCaseData(c, l.Name).SetName(c + "_" + l.Name);
                }
            }
        }

        private static string ModelPath(string character, string lod) =>
            "Assets/Characters/" + character + "/" + character + "_" + lod + ".fbx";

        private static GameObject Load(string character, string lod)
        {
            string path = ModelPath(character, lod);
            var go = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            Assert.IsNotNull(go, "Model bulunamadı: " + path + " (Git LFS dosyaları çekildi mi?)");
            return go;
        }

        private static LodSpec Spec(string lod) => Lods.First(l => l.Name == lod);

        private static IEnumerable<Mesh> Meshes(GameObject go)
        {
            foreach (SkinnedMeshRenderer r in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (r.sharedMesh != null)
                {
                    yield return r.sharedMesh;
                }
            }

            foreach (MeshFilter f in go.GetComponentsInChildren<MeshFilter>(true))
            {
                if (f.sharedMesh != null)
                {
                    yield return f.sharedMesh;
                }
            }
        }

        private static int TriangleCount(Mesh m)
        {
            long n = 0;
            for (int i = 0; i < m.subMeshCount; i++)
            {
                if (m.GetTopology(i) == MeshTopology.Triangles)
                {
                    n += m.GetIndexCount(i) / 3;
                }
            }

            return (int)n;
        }

        private static Transform FindDeep(Transform root, string name) =>
            root.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == name);

        /// <summary>İskelet kökü: "mixamorig:Hips"in en üstteki atası (FBX'teki Armature düğümü hariç).</summary>
        private static List<Transform> Bones(GameObject go)
        {
            Transform hips = FindDeep(go.transform, "mixamorig:Hips");
            Assert.IsNotNull(hips, "mixamorig:Hips kemiği yok");
            Transform top = hips;
            while (top.parent != null && top.parent != go.transform && top.parent.name != "Armature")
            {
                top = top.parent;
            }

            return top.GetComponentsInChildren<Transform>(true).ToList();
        }

        // ------------------------------------------------------------------ adlar

        [TestCaseSource(nameof(Models))]
        public void BlendShapesMatchGuideExactlyAndOnlyOnHead(string character, string lod)
        {
            GameObject go = Load(character, lod);
            var expected = new HashSet<string>(TeacherNames.VisemeBlendShapes.Concat(TeacherNames.ExpressionBlendShapes));
            Assert.AreEqual(28, expected.Count, "TeacherNames: 15 vizem + 13 mimik");

            var withShapes = go.GetComponentsInChildren<SkinnedMeshRenderer>(true)
                .Where(r => r.sharedMesh != null && r.sharedMesh.blendShapeCount > 0).ToList();
            Assert.AreEqual(1, withShapes.Count,
                "Şekiller yalnızca baş mesh'inde olmalı; şekilli mesh'ler: " + string.Join(", ", withShapes.Select(r => r.name)));
            Assert.AreEqual("Head", withShapes[0].name);

            Mesh head = withShapes[0].sharedMesh;
            var actual = new List<string>();
            for (int i = 0; i < head.blendShapeCount; i++)
            {
                actual.Add(head.GetBlendShapeName(i));
            }

            CollectionAssert.AllItemsAreUnique(actual);
            CollectionAssert.AreEquivalent(expected, actual,
                "Eksik: " + string.Join(", ", expected.Except(actual)) + " | Fazla: " + string.Join(", ", actual.Except(expected)));
        }

        [TestCaseSource(nameof(Models))]
        public void RequiredSeparateMeshesExist(string character, string lod)
        {
            GameObject go = Load(character, lod);
            var names = go.GetComponentsInChildren<Renderer>(true).Select(r => r.name).ToList();
            foreach (string n in RequiredMeshes)
            {
                CollectionAssert.Contains(names, n, n + " mesh'i yok");
            }

            Assert.IsTrue(names.Contains("Hair") || names.Contains("Headscarf"), "Saç veya başörtüsü ayrı mesh olmalı");
        }

        [TestCaseSource(nameof(Models))]
        public void EyeBonesExistAndEyesFollowOnlyThem(string character, string lod)
        {
            GameObject go = Load(character, lod);
            foreach (string n in new[] { TeacherNames.LeftEyeBoneNames[0], TeacherNames.RightEyeBoneNames[0] })
            {
                Assert.IsNotNull(FindDeep(go.transform, n), n + " kemiği yok");
            }

            SkinnedMeshRenderer eyes = go.GetComponentsInChildren<SkinnedMeshRenderer>(true).First(r => r.name == "Eyes");
            Transform[] bones = eyes.bones;
            var used = new HashSet<string>();
            foreach (BoneWeight1 w in eyes.sharedMesh.GetAllBoneWeights())
            {
                if (w.weight > 0f)
                {
                    used.Add(bones[w.boneIndex].name);
                }
            }

            CollectionAssert.AreEquivalent(new[] { "mixamorig:LeftEye", "mixamorig:RightEye" }, used,
                "Gözler yalnızca göz kemiklerine bağlı olmalı");
        }

        // ------------------------------------------------------------------ bütçeler

        [TestCaseSource(nameof(Models))]
        public void TriangleBudget(string character, string lod)
        {
            GameObject go = Load(character, lod);
            int tris = Meshes(go).Sum(TriangleCount);
            Assert.LessOrEqual(tris, Spec(lod).MaxTriangles, character + " " + lod + " üçgen sayısı");
            Assert.Greater(tris, 1000, "Model boş görünüyor");
        }

        [TestCaseSource(nameof(Models))]
        public void MaterialAndTextureBudget(string character, string lod)
        {
            GameObject go = Load(character, lod);
            var mats = go.GetComponentsInChildren<Renderer>(true).SelectMany(r => r.sharedMaterials)
                .Where(m => m != null).Distinct().ToList();
            Assert.LessOrEqual(mats.Count, Spec(lod).MaxMaterials,
                "Materyaller: " + string.Join(", ", mats.Select(m => m.name)));

            foreach (Material m in mats)
            {
                foreach (string prop in new[] { "_BaseMap", "_BumpMap", "_MetallicGlossMap" })
                {
                    Assert.IsTrue(m.HasProperty(prop), m.name + " URP/Lit değil (" + prop + " yok)");
                    Texture t = m.GetTexture(prop);
                    Assert.IsNotNull(t, m.name + "." + prop + " dokusu bağlanmamış");
                    Assert.LessOrEqual(Mathf.Max(t.width, t.height), Spec(lod).MaxTextureSize, t.name + " boyutu");
                }
            }
        }

        [TestCaseSource(nameof(Models))]
        public void SkeletonBudgetAndWeights(string character, string lod)
        {
            GameObject go = Load(character, lod);
            Assert.LessOrEqual(Bones(go).Count, MaxBones, "Kemik sayısı");

            foreach (SkinnedMeshRenderer r in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                Unity.Collections.NativeArray<byte> perVertex = r.sharedMesh.GetBonesPerVertex();
                int max = 0;
                foreach (byte b in perVertex)
                {
                    max = Mathf.Max(max, b);
                }

                Assert.LessOrEqual(max, MaxWeightsPerVertex, r.name + ": köşe başına kemik ağırlığı");
                Assert.Greater(max, 0, r.name + ": ağırlıksız mesh");
            }
        }

        [TestCaseSource(nameof(Models))]
        public void ImportedAsValidHumanoid(string character, string lod)
        {
            string path = ModelPath(character, lod);
            Load(character, lod);
            var importer = (ModelImporter)AssetImporter.GetAtPath(path);
            Assert.AreEqual(ModelImporterAnimationType.Human, importer.animationType);
            Avatar avatar = AssetDatabase.LoadAllAssetsAtPath(path).OfType<Avatar>().FirstOrDefault();
            Assert.IsNotNull(avatar, "Avatar oluşmadı");
            Assert.IsTrue(avatar.isValid && avatar.isHuman, "Humanoid avatar geçersiz");

            // Göz kemikleri Humanoid eşlemesinde olmalı (GazeController önce bunu kullanır)
            var bones = avatar.humanDescription.human.Select(h => h.humanName).ToList();
            CollectionAssert.Contains(bones, "LeftEye");
            CollectionAssert.Contains(bones, "RightEye");
        }

        /// <summary>
        /// Faz 5c: .meta'daki Humanoid iskelet açıklamasının (humanDescription.skeleton) kemik konumları modelin
        /// kendi kemikleriyle aynı olmalı. Humanoid kemikleri bu açıklamadaki konumlara koyar; model boyu değişip
        /// .meta eski kalınca kemikler eski boyda kalır (kadın 1,80 -> 1,64 m: kalça 9,7 cm yüksek, gözler 7 mm
        /// önde, göz küreleri yüzden taşıyordu). Yenileme: Tools/blender/anim/meta_skeleton.py. Dönüşler
        /// karşılaştırılmaz: kollar açıklamada T-pozdadır (tpose_meta.py).
        /// </summary>
        [TestCaseSource(nameof(Models))]
        public void AvatarSkeletonMatchesModelBones(string character, string lod)
        {
            GameObject go = Load(character, lod);
            var importer = (ModelImporter)AssetImporter.GetAtPath(ModelPath(character, lod));
            SkeletonBone[] skeleton = importer.humanDescription.skeleton;
            Assert.Greater(skeleton.Length, 50, "iskelet açıklaması boş");
            int compared = 0;
            float worst = 0f;
            string worstName = "";
            foreach (SkeletonBone b in skeleton)
            {
                Transform t = b.name == go.name ? go.transform : FindDeep(go.transform, b.name);
                if (t == null)
                {
                    continue;
                }

                float d = Vector3.Distance(t.localPosition, b.position);
                if (d > worst)
                {
                    worst = d;
                    worstName = b.name;
                }

                compared++;
            }

            Debug.Log(string.Format("[Avatar] {0}_{1}: {2} düğüm, en büyük konum farkı {3:F2} mm ({4})",
                character, lod, compared, worst * 1000f, worstName));
            Assert.Greater(compared, 50, "iskelet açıklamasındaki düğümler modelde bulunamadı");
            Assert.Less(worst, 0.001f, worstName + ": .meta iskelet konumu modelden farklı (meta_skeleton.py)");
        }

        [TestCaseSource(nameof(Models))]
        public void ScaleAndOrientation(string character, string lod)
        {
            GameObject go = Load(character, lod);
            Transform head = FindDeep(go.transform, "mixamorig:Head");
            Transform leftEye = FindDeep(go.transform, "mixamorig:LeftEye");
            Transform hips = FindDeep(go.transform, "mixamorig:Hips");
            // 1 birim = 1 m, Y yukarı: baş kalçanın 0,4–0,9 m üstünde
            float h = head.position.y - hips.position.y;
            Assert.That(h, Is.InRange(0.4f, 0.9f), "Ölçek/yukarı ekseni: baş-kalça yüksekliği " + h);
            // Karakter +Z'ye bakar: gözler başın önünde (+Z)
            Assert.Greater(leftEye.position.z - head.position.z, 0.03f, "Karakter +Z yönüne bakmalı");
            // Unity sol-elli: +Z ileri, +X sağ. Karakterin sol gözü -X tarafında olmalı.
            Transform rightEye = FindDeep(go.transform, "mixamorig:RightEye");
            Assert.Less(leftEye.position.x, rightEye.position.x, "Sol göz karakterin solunda (-X) olmalı");
        }

        // ------------------------------------------------------------------ iki öğretmen ortak taban

        [Test]
        public void AndroidTexturesAreAstcCompressed()
        {
            // Faz 4e: APK bütçesi (≤ 60 MB). Her karakter dokusu Android'de ASTC; yüz ve göz renk dokuları 4x4.
            string[] guids = AssetDatabase.FindAssets("t:Texture2D", new[] { "Assets/Characters" });
            Assert.Greater(guids.Length, 0);
            int faces = 0;
            foreach (string guid in guids)
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                var ti = AssetImporter.GetAtPath(path) as TextureImporter;
                Assert.IsNotNull(ti, path);
                TextureImporterPlatformSettings a = ti.GetPlatformTextureSettings("Android");
                Assert.IsTrue(a.overridden, path + ": Android ayarı yok");
                StringAssert.StartsWith("ASTC_", a.format.ToString(), path);
                string n = System.IO.Path.GetFileNameWithoutExtension(path);
                if (n.EndsWith("_BaseColor") && (n.Contains("_Skin_") || n.Contains("_Misc_") || n.Contains("_SkinMisc_")))
                {
                    Assert.AreEqual(TextureImporterFormat.ASTC_4x4, a.format, path);
                    faces++;
                }
                // editör/önizleme (Standalone) sıkıştırmasız kalır
                Assert.IsFalse(ti.GetPlatformTextureSettings("Standalone").overridden, path);
            }
            Assert.GreaterOrEqual(faces, 6, "yüz/göz renk dokuları (LOD0 Skin, Misc; LOD1 SkinMisc)");
        }

        [Test]
        public void BothTeachersShareSkeletonAndShapeNames()
        {
            foreach (LodSpec l in Lods)
            {
                GameObject a = Load(Characters[0], l.Name);
                GameObject b = Load(Characters[1], l.Name);
                CollectionAssert.AreEquivalent(Bones(a).Select(t => t.name), Bones(b).Select(t => t.name),
                    l.Name + ": iskelet adları iki öğretmende aynı olmalı");
            }
        }
    }
}
