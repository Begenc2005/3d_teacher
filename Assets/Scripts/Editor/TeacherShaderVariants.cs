using System;
using System.Collections.Generic;
using System.Linq;
using UmmanMekdep.Teacher.Demo;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace UmmanMekdep.Teacher.Editor
{
    /// <summary>
    /// Faz 7b: açılışta ısıtılacak gölgelendirici varyantları. Shader.WarmupAllShaders() mobilde URP'nin derlenmiş
    /// bütün varyantlarını ana iş parçacığında derlemeye kalkıp açılışı kilitliyordu (Faz 7a APK: koyu gri ekran).
    /// Yerine yalnız demonun kullandığı malzemeler (sahne: sınıf + öğretmen; dört öğretmen modeli LOD0/LOD1) ve bu
    /// projenin URP ayarlarının açtığı genel anahtar kelime takımları (ana ışık gölgesi, yumuşak gölge, ek ışıklar)
    /// bir ShaderVariantCollection'a yazılır; TeacherPhoneDemo bunu kare başına birkaç varyant, en çok
    /// <see cref="TeacherPhoneDemo.warmupBudget"/> sn ısıtır (WarmUpProgressively). Gölgelendiricide olmayan
    /// birleşimler atlanır.
    /// </summary>
    public static class TeacherShaderVariants
    {
        public const string AssetPath = "Assets/Settings/TeacherShaderVariants.shadervariants";

        /// <summary>URP-Mobile: ana ışık gölgeli (tek kademe, yumuşak), ek ışıklar piksel başına, ek ışık gölgesi yok.</summary>
        private static readonly string[][] GlobalSets =
        {
            Array.Empty<string>(),
            new[] { "_MAIN_LIGHT_SHADOWS" },
            new[] { "_MAIN_LIGHT_SHADOWS", "_SHADOWS_SOFT" },
            new[] { "_MAIN_LIGHT_SHADOWS", "_ADDITIONAL_LIGHTS" },
            new[] { "_MAIN_LIGHT_SHADOWS", "_SHADOWS_SOFT", "_ADDITIONAL_LIGHTS" },
            new[] { "_ADDITIONAL_LIGHTS" },
        };

        /// <summary>Koleksiyonu kurar (değiştiyse yeniden yazar) ve döndürür.</summary>
        public static ShaderVariantCollection Ensure(Scene scene, IEnumerable<GameObject> models)
        {
            var mats = new List<Material>();
            foreach (GameObject root in scene.GetRootGameObjects())
            {
                foreach (Renderer r in root.GetComponentsInChildren<Renderer>(true))
                {
                    mats.AddRange(r.sharedMaterials);
                }
            }
            foreach (GameObject m in models.Where(m => m != null))
            {
                foreach (Renderer r in m.GetComponentsInChildren<Renderer>(true))
                {
                    mats.AddRange(r.sharedMaterials);
                }
            }

            var svc = new ShaderVariantCollection { name = "TeacherShaderVariants" };
            var seen = new HashSet<string>();
            int tried = 0;
            foreach (Material mat in mats.Where(m => m != null && m.shader != null))
            {
                string[] own = mat.shaderKeywords;
                foreach (string[] globals in GlobalSets)
                {
                    string[] kw = own.Concat(globals).Distinct().OrderBy(k => k, StringComparer.Ordinal).ToArray();
                    foreach (PassType pass in new[] { PassType.ScriptableRenderPipeline, PassType.ShadowCaster })
                    {
                        if (pass == PassType.ShadowCaster && globals.Length > 0)
                        {
                            continue; // gölge geçişi ışık anahtar kelimelerine bağlı değil
                        }
                        string id = mat.shader.name + "|" + pass + "|" + string.Join(" ", kw);
                        if (!seen.Add(id))
                        {
                            continue;
                        }
                        tried++;
                        try
                        {
                            svc.Add(new ShaderVariantCollection.ShaderVariant(mat.shader, pass, kw));
                        }
                        catch (ArgumentException)
                        {
                            // bu geçiş/anahtar kelime birleşimi gölgelendiricide yok
                        }
                    }
                }
            }

            var existing = AssetDatabase.LoadAssetAtPath<ShaderVariantCollection>(AssetPath);
            if (existing != null && existing.variantCount == svc.variantCount && existing.shaderCount == svc.shaderCount)
            {
                UnityEngine.Object.DestroyImmediate(svc);
                return existing;
            }
            if (existing != null)
            {
                AssetDatabase.DeleteAsset(AssetPath);
            }
            AssetDatabase.CreateAsset(svc, AssetPath);
            AssetDatabase.SaveAssets();
            Debug.Log($"[TeacherShaderVariants] {svc.shaderCount} gölgelendirici, {svc.variantCount} varyant ({tried} birleşim denendi)");
            return svc;
        }
    }
}
