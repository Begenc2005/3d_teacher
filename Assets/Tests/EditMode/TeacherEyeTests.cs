using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UmmanMekdep.Teacher.Editor;
using UnityEditor;
using UnityEngine;
using T = UmmanMekdep.Teacher.Tests.TeacherAnimationTests;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 5c: gözler Unity'nin kendi pozunda (Humanoid, idle_breathe 0. kare) doğru oturuyor mu.
    ///
    /// Run 48962850032'de kadının gözleri "dışarı fırlamış" çiziliyordu: .meta'daki Humanoid iskelet açıklaması eski
    /// 1,80 m'lik modelden kalmıştı. Unity göz kemiklerini 7 mm önde tutuyor, göz küresi kapakların önüne çıkıyordu
    /// (Blender'da doğru, çünkü Blender .meta'yı kullanmaz). Ölçüler baş kemiğinin bağlama uzayında alınır (baş
    /// eğimi sonucu değiştirmez; Unity model uzayı: +Y yukarı, +Z ileri):
    ///   - Üst kapak önde: iris sütununda (iris merkezinin ±yarı yarıçapı) göz açıklığının üst kenarındaki deri
    ///     köşelerinin en öndeki, göz yüzeyinin aynı (x, y) noktasından en az 0,5 mm önde. Blender'da 2,7–4,0 mm;
    ///     eski iskelette ≈ -4 mm.
    ///   - Üst kapak irisin üst kısmını örter: (iris üstü - kapak kenarı) / iris çapı 0,12–0,30. Blender'da kadın
    ///     0,15–0,20, erkek 0,23–0,28. İris dokudan ölçüldü (koyu disk, iki öğretmende aynı UV yerleşimi) ve göz ağına
    ///     UV üzerinden taşınır.
    ///   - Göz küresi çapı / yüz genişliği (göz hizasında, kulakların önünde) kadında erkeğinkinin ±%10'u içinde.
    ///     Blender'da kadın / erkek = 0,97.
    ///   - Baş ağında dinlenmede açık şekil anahtarı yok (sürekli açık eyeBlink/eyeSquint olmasın).
    /// Blender karşılığı: Tools/blender/eye_check.py (aynı tanımlar).
    /// </summary>
    public class TeacherEyeTests
    {
        private const float MinLidClearance = 0.0005f;
        private const float MinCoverage = 0.12f, MaxCoverage = 0.30f;
        private const float MaxRatioDiff = 0.10f;
        private const int RingSamples = 72;

        // İris merkezi (UV) ve yarıçapı (UV birimi): Tools/blender/eye_check.py, Misc / SkinMisc dokusunda koyu disk.
        private static readonly Dictionary<string, (Vector2 left, Vector2 right, float r)> Iris =
            new Dictionary<string, (Vector2, Vector2, float)>
            {
                ["LOD0"] = (new Vector2(0.14439f, 0.64514f), new Vector2(0.35239f, 0.85119f), 0.06866f),
                ["LOD1"] = (new Vector2(0.82223f, 0.82253f), new Vector2(0.92613f, 0.92561f), 0.03435f),
            };

        internal struct EyeResult
        {
            public float Coverage, Clearance, Diameter, FaceWidth;
        }

        [OneTimeSetUp]
        public void Setup()
        {
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
        }

        public static IEnumerable<TestCaseData> Models()
        {
            foreach (string c in new[] { "TeacherMale", "TeacherFemale" })
            {
                foreach (string l in new[] { "LOD0", "LOD1" })
                {
                    yield return new TestCaseData(c, l).SetName("Eyes_" + c + "_" + l);
                }
            }
        }

        [TestCaseSource(nameof(Models))]
        public void UpperLidInFrontOfEyeAndCoversIris(string character, string lod)
        {
            EyeResult[] eyes = Measure(character, lod, out float maxShape);
            Assert.AreEqual(0f, maxShape, 1e-3f, character + " " + lod + ": baş ağında dinlenmede açık şekil anahtarı var");
            string[] side = { "sol", "sağ" };
            for (int i = 0; i < 2; i++)
            {
                EyeResult e = eyes[i];
                Assert.Greater(e.Clearance, MinLidClearance, $"{character} {lod} {side[i]} göz: üst kapak göz küresinin " +
                    $"önünde değil ({e.Clearance * 1000f:0.0} mm; göz dışarı fırlamış, .meta iskeleti? meta_skeleton.py)");
                Assert.That(e.Coverage, Is.InRange(MinCoverage, MaxCoverage),
                    $"{character} {lod} {side[i]} göz: üst kapak irisin %{e.Coverage * 100f:0}'ini örtüyor");
            }
        }

        [TestCase("LOD0")]
        [TestCase("LOD1")]
        public void FemaleEyeToFaceRatioMatchesMale(string lod)
        {
            float Ratio(string who)
            {
                EyeResult[] e = Measure(who, lod, out _);
                return (e[0].Diameter + e[1].Diameter) / (e[0].FaceWidth + e[1].FaceWidth);
            }
            float m = Ratio("TeacherMale"), f = Ratio("TeacherFemale");
            T.Log($"[Göz] {lod} göz çapı / yüz genişliği: erkek {m:0.000}, kadın {f:0.000} (kadın/erkek {f / m:0.000})");
            Assert.That(f / m, Is.InRange(1f - MaxRatioDiff, 1f + MaxRatioDiff), "göz küresi / yüz oranı erkekten farklı");
        }

        // ------------------------------------------------------------------ ölçüm

        internal static EyeResult[] Measure(string character, string lod, out float maxShape)
        {
            string path = "Assets/Characters/" + character + "/" + character + "_" + lod + ".fbx";
            var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(path));
            try
            {
                var animator = go.GetComponent<Animator>();
                animator.runtimeAnimatorController = null;
                T.SamplePose(animator, TeacherAnimationSetup.LoadClip(TeacherNames.IdleBreathe, path), 0f);
                SkinnedMeshRenderer head = go.GetComponentsInChildren<SkinnedMeshRenderer>(true)
                    .First(s => s.name.StartsWith("Head") && !s.name.StartsWith("Headscarf"));
                SkinnedMeshRenderer eyes = go.GetComponentsInChildren<SkinnedMeshRenderer>(true)
                    .First(s => s.name.StartsWith("Eyes"));

                maxShape = 0f;
                for (int i = 0; i < head.sharedMesh.blendShapeCount; i++)
                {
                    maxShape = Mathf.Max(maxShape, Mathf.Abs(head.GetBlendShapeWeight(i)));
                }

                // baş kemiğinin bağlama uzayı
                int hb = System.Array.FindIndex(head.bones, b => b != null && b.name == "mixamorig:Head");
                Assert.GreaterOrEqual(hb, 0, "Head kemiği yok");
                Matrix4x4 toBind = (head.bones[hb].localToWorldMatrix * head.sharedMesh.bindposes[hb]).inverse;

                Vector3[] hv = Baked(head, toBind);
                var skin = new HashSet<int>();
                Material[] mats = head.sharedMaterials;
                for (int s = 0; s < head.sharedMesh.subMeshCount && s < mats.Length; s++)
                {
                    if (mats[s] != null && (mats[s].name.EndsWith("_Skin") || mats[s].name.EndsWith("_SkinMisc")))
                    {
                        skin.UnionWith(head.sharedMesh.GetTriangles(s));
                    }
                }
                Assert.Greater(skin.Count, 100, "baş ağında deri alt ağı yok");
                Vector3[] skinV = skin.Select(i => hv[i]).ToArray();

                Vector3[] ev = Baked(eyes, toBind);
                Vector2[] uv = eyes.sharedMesh.uv;
                int[] tris = eyes.sharedMesh.triangles;
                BoneWeight[] bw = eyes.sharedMesh.boneWeights;
                (Vector2 left, Vector2 right, float r) iris = Iris[lod];

                var result = new EyeResult[2];
                for (int k = 0; k < 2; k++)
                {
                    string boneName = k == 0 ? "mixamorig:LeftEye" : "mixamorig:RightEye";
                    Transform eyeBone = eyes.bones.First(b => b != null && b.name == boneName);
                    var sideTris = new List<int>();
                    for (int t = 0; t < tris.Length; t += 3)
                    {
                        Transform b = eyes.bones[bw[tris[t]].boneIndex0];
                        if (b == eyeBone)
                        {
                            sideTris.Add(tris[t]);
                            sideTris.Add(tris[t + 1]);
                            sideTris.Add(tris[t + 2]);
                        }
                    }
                    Assert.Greater(sideTris.Count, 30, boneName + ": göz ağı yok");
                    Vector3 c = toBind.MultiplyPoint3x4(eyeBone.position);
                    result[k] = MeasureEye(skinV, ev, uv, sideTris, c, k == 0 ? iris.left : iris.right, iris.r);
                    T.Log($"[Göz] {character} {lod} {(k == 0 ? "sol" : "sağ")}: kapak önde {result[k].Clearance * 1000f:0.0} mm, " +
                          $"irisi örtme %{result[k].Coverage * 100f:0.0}, göz çapı {result[k].Diameter * 1000f:0.0} mm, " +
                          $"yüz genişliği {result[k].FaceWidth * 1000f:0.0} mm, göz merkezi (baş bağlama) {c * 1000f:F1} mm");
                }
                return result;
            }
            finally
            {
                T.StopSampling();
                Object.DestroyImmediate(go);
            }
        }

        private static Vector3[] Baked(SkinnedMeshRenderer smr, Matrix4x4 toBind)
        {
            var baked = new Mesh();
            smr.BakeMesh(baked, true);
            Matrix4x4 m = toBind * Matrix4x4.TRS(smr.transform.position, smr.transform.rotation, Vector3.one);
            Vector3[] v = baked.vertices;
            for (int i = 0; i < v.Length; i++)
            {
                v[i] = m.MultiplyPoint3x4(v[i]);
            }
            Object.DestroyImmediate(baked);
            return v;
        }

        private static EyeResult MeasureEye(Vector3[] skin, Vector3[] ev, Vector2[] uv, List<int> tris, Vector3 c,
            Vector2 irisUv, float irisR)
        {
            // iris halkası ve merkezi göz ağında (UV üçgeninde barisentrik)
            float top = float.MinValue, bot = float.MaxValue;
            for (int i = 0; i < RingSamples; i++)
            {
                float a = 2f * Mathf.PI * i / RingSamples;
                Vector3? p = Interp(irisUv + irisR * new Vector2(Mathf.Cos(a), Mathf.Sin(a)), tris, j => uv[j], ev);
                if (p.HasValue)
                {
                    top = Mathf.Max(top, p.Value.y);
                    bot = Mathf.Min(bot, p.Value.y);
                }
            }
            Vector3? cenN = Interp(irisUv, tris, j => uv[j], ev);
            Assert.IsTrue(cenN.HasValue && top > bot, "iris göz ağında bulunamadı (UV değişti mi?)");
            Vector3 cen = cenN.Value;
            float r3 = (top - bot) * 0.5f;

            // iris sütunundaki deri köşeleri: göz açıklığı = merkez çevresindeki en büyük düşey boşluk
            List<Vector3> col = skin.Where(p => Mathf.Abs(p.x - cen.x) < 0.5f * r3 && p.z > c.z &&
                                                Mathf.Abs(p.y - cen.y) < 3f * r3).OrderBy(p => p.y).ToList();
            Assert.Greater(col.Count, 4, "göz çevresinde deri köşesi yok");
            float bestGap = -1f, up = 0f;
            for (int i = 0; i + 1 < col.Count; i++)
            {
                float lo = col[i].y, hi = col[i + 1].y;
                if (lo < cen.y + r3 && hi > cen.y - r3 && hi - lo > bestGap)
                {
                    bestGap = hi - lo;
                    up = hi;
                }
            }

            float clearance = float.MinValue;
            var eyeXY = new Vector2[ev.Length];
            for (int i = 0; i < ev.Length; i++)
            {
                eyeXY[i] = new Vector2(ev[i].x, ev[i].y);
            }
            foreach (Vector3 p in col.Where(p => p.y >= up - 1e-6f && p.y < up + 0.0015f))
            {
                float? front = Front(new Vector2(p.x, p.y), tris, eyeXY, ev);
                if (front.HasValue)
                {
                    clearance = Mathf.Max(clearance, p.z - front.Value);
                }
            }

            float minX = float.MaxValue, maxX = float.MinValue;
            foreach (int i in tris)
            {
                minX = Mathf.Min(minX, ev[i].x);
                maxX = Mathf.Max(maxX, ev[i].x);
            }
            float fMin = float.MaxValue, fMax = float.MinValue;
            foreach (Vector3 p in skin)
            {
                if (Mathf.Abs(p.y - c.y) < 0.01f && p.z > c.z - 0.035f)
                {
                    fMin = Mathf.Min(fMin, p.x);
                    fMax = Mathf.Max(fMax, p.x);
                }
            }
            return new EyeResult
            {
                Coverage = (top - up) / (top - bot),
                Clearance = clearance,
                Diameter = maxX - minX,
                FaceWidth = fMax - fMin,
            };
        }

        private static bool Bary(Vector2 q, Vector2 a, Vector2 b, Vector2 c, out float u, out float v, out float w)
        {
            Vector2 v0 = b - a, v1 = c - a, v2 = q - a;
            float d00 = Vector2.Dot(v0, v0), d01 = Vector2.Dot(v0, v1), d11 = Vector2.Dot(v1, v1);
            float d20 = Vector2.Dot(v2, v0), d21 = Vector2.Dot(v2, v1);
            float den = d00 * d11 - d01 * d01;
            u = v = w = 0f;
            if (Mathf.Abs(den) < 1e-14f)
            {
                return false;
            }
            v = (d11 * d20 - d01 * d21) / den;
            w = (d00 * d21 - d01 * d20) / den;
            u = 1f - v - w;
            return u >= -1e-6f && v >= -1e-6f && w >= -1e-6f;
        }

        private static Vector3? Interp(Vector2 q, List<int> tris, System.Func<int, Vector2> key, Vector3[] pos)
        {
            for (int t = 0; t < tris.Count; t += 3)
            {
                int a = tris[t], b = tris[t + 1], c = tris[t + 2];
                if (Bary(q, key(a), key(b), key(c), out float u, out float v, out float w))
                {
                    return u * pos[a] + v * pos[b] + w * pos[c];
                }
            }
            return null;
        }

        /// <summary>Göz yüzeyinin (x, y) noktasındaki en öndeki z'si (önden izdüşüm).</summary>
        private static float? Front(Vector2 q, List<int> tris, Vector2[] xy, Vector3[] pos)
        {
            float? best = null;
            for (int t = 0; t < tris.Count; t += 3)
            {
                int a = tris[t], b = tris[t + 1], c = tris[t + 2];
                if (Bary(q, xy[a], xy[b], xy[c], out float u, out float v, out float w))
                {
                    float z = u * pos[a].z + v * pos[b].z + w * pos[c].z;
                    best = best.HasValue ? Mathf.Max(best.Value, z) : z;
                }
            }
            return best;
        }
    }
}
