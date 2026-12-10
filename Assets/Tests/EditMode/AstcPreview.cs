using System;
using System.Collections.Generic;
using System.IO;
using UmmanMekdep.Teacher.Editor;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 4e: Android'deki ASTC dokuların görüntüye etkisi. Editör (Standalone) dokuları sıkıştırmasız kalır;
    /// burada karakter malzemelerinin dokuları, Android içe aktarma planıyla (TeacherModelPostprocessor
    /// .AndroidTexturePlan: biçim ve en büyük boyut) ASTC'ye sıkıştırılıp geri açılmış kopyalarla geçici olarak
    /// değiştirilir. Böylece aynı sahne, aynı ışık ve aynı pozla "önce / sonra" yakın planı çizilir. Her doku için
    /// PSNR (aynı çözünürlükteki kaynağa göre) günlüğe yazılır.
    /// Önizlemede sıkıştırma kalitesi "Normal" (içe aktarmadaki "Best"ten hızlı ve en fazla onun kadar iyi):
    /// görüntü, cihazdakinden daha iyi değil.
    /// </summary>
    internal sealed class AstcPreview : IDisposable
    {
        private readonly List<(Renderer renderer, Material[] materials)> _restore = new List<(Renderer, Material[])>();
        private readonly List<Object> _created = new List<Object>();
        private static readonly Dictionary<string, Texture2D> Cache = new Dictionary<string, Texture2D>();

        public int Replaced { get; private set; }

        public static AstcPreview Swap(GameObject root)
        {
            var preview = new AstcPreview();
            foreach (Renderer r in root.GetComponentsInChildren<Renderer>(true))
            {
                Material[] original = r.sharedMaterials;
                var copies = new Material[original.Length];
                bool changed = false;
                for (int i = 0; i < original.Length; i++)
                {
                    copies[i] = original[i];
                    if (original[i] == null)
                    {
                        continue;
                    }
                    Material copy = null;
                    foreach (string prop in original[i].GetTexturePropertyNames())
                    {
                        if (!(original[i].GetTexture(prop) is Texture2D src))
                        {
                            continue;
                        }
                        Texture2D astc = RoundTrip(src);
                        if (astc == null)
                        {
                            continue;
                        }
                        if (copy == null)
                        {
                            copy = new Material(original[i]) { name = original[i].name + " (ASTC)" };
                            preview._created.Add(copy);
                        }
                        copy.SetTexture(prop, astc);
                        preview.Replaced++;
                    }
                    if (copy != null)
                    {
                        copies[i] = copy;
                        changed = true;
                    }
                }
                if (changed)
                {
                    preview._restore.Add((r, original));
                    r.sharedMaterials = copies;
                }
            }
            return preview;
        }

        public void Dispose()
        {
            foreach ((Renderer r, Material[] m) in _restore)
            {
                if (r != null)
                {
                    r.sharedMaterials = m;
                }
            }
            foreach (Object o in _created)
            {
                Object.DestroyImmediate(o);
            }
        }

        /// <summary>Önbellekteki gidiş-dönüş dokularını siler (test sonunda).</summary>
        public static void ClearCache()
        {
            foreach (Texture2D t in Cache.Values)
            {
                if (t != null)
                {
                    Object.DestroyImmediate(t);
                }
            }
            Cache.Clear();
        }

        /// <summary>Karakter dokusunu Android planıyla ASTC'ye sıkıştırıp açar; karakter dokusu değilse null.</summary>
        private static Texture2D RoundTrip(Texture2D src)
        {
            string path = AssetDatabase.GetAssetPath(src);
            if (string.IsNullOrEmpty(path) || !path.Replace('\\', '/').StartsWith("Assets/Characters/") ||
                !path.EndsWith(".png", StringComparison.OrdinalIgnoreCase))
            {
                return null;
            }
            if (Cache.TryGetValue(path, out Texture2D cached))
            {
                return cached;
            }
            string name = Path.GetFileNameWithoutExtension(path);
            TeacherModelPostprocessor.AndroidTexturePlan(name, out TextureImporterFormat plan, out int maxSize);
            var importer = (TextureImporter)AssetImporter.GetAtPath(path);
            bool linear = importer.textureType == TextureImporterType.NormalMap || !importer.sRGBTexture;

            var source = new Texture2D(2, 2, TextureFormat.RGBA32, false, linear);
            source.LoadImage(File.ReadAllBytes(path));
            Color32[] px = source.GetPixels32();
            int w = source.width, h = source.height;
            Object.DestroyImmediate(source);
            while (w > maxSize || h > maxSize)
            {
                px = Half(px, w, h);
                w /= 2;
                h /= 2;
            }

            var work = new Texture2D(w, h, TextureFormat.RGBA32, false, linear);
            work.SetPixels32(px);
            work.Apply(false);
            TextureFormat fmt = ToTextureFormat(plan);
            Color32[] back;
            try
            {
                EditorUtility.CompressTexture(work, fmt, TextureCompressionQuality.Normal);
                back = work.GetPixels32();
            }
            catch (Exception e)
            {
                TeacherAnimationTests.Log($"[ASTC] {name}: sıkıştırma/açma yapılamadı ({e.Message}); özgün doku kullanılıyor");
                Object.DestroyImmediate(work);
                return null;
            }
            Object.DestroyImmediate(work);
            if (back == null || back.Length != px.Length)
            {
                TeacherAnimationTests.Log($"[ASTC] {name}: açılan piksel sayısı uymuyor; özgün doku kullanılıyor");
                return null;
            }
            bool alpha = name.Contains("_Cards_") || name.EndsWith("_MetallicSmoothness");
            double psnr = Psnr(px, back, alpha);
            TeacherAnimationTests.Log($"[ASTC] {name}: {fmt} {w}x{h}, PSNR {psnr:F1} dB{(alpha ? " (alfa dahil)" : "")}");

            var result = new Texture2D(w, h, TextureFormat.RGBA32, true, linear)
            {
                name = name + " (ASTC)",
                wrapMode = src.wrapMode,
                filterMode = src.filterMode,
                anisoLevel = src.anisoLevel,
                hideFlags = HideFlags.DontSave,
            };
            result.SetPixels32(back);
            result.Apply(true);
            Cache[path] = result;
            return result;
        }

        private static TextureFormat ToTextureFormat(TextureImporterFormat f)
        {
            switch (f)
            {
                case TextureImporterFormat.ASTC_4x4: return TextureFormat.ASTC_4x4;
                case TextureImporterFormat.ASTC_5x5: return TextureFormat.ASTC_5x5;
                case TextureImporterFormat.ASTC_6x6: return TextureFormat.ASTC_6x6;
                case TextureImporterFormat.ASTC_8x8: return TextureFormat.ASTC_8x8;
                case TextureImporterFormat.ASTC_10x10: return TextureFormat.ASTC_10x10;
                default: return TextureFormat.ASTC_12x12;
            }
        }

        private static Color32[] Half(Color32[] px, int w, int h)
        {
            int hw = w / 2, hh = h / 2;
            var o = new Color32[hw * hh];
            for (int y = 0; y < hh; y++)
            {
                for (int x = 0; x < hw; x++)
                {
                    Color32 a = px[2 * y * w + 2 * x], b = px[2 * y * w + 2 * x + 1];
                    Color32 c = px[(2 * y + 1) * w + 2 * x], d = px[(2 * y + 1) * w + 2 * x + 1];
                    o[y * hw + x] = new Color32((byte)((a.r + b.r + c.r + d.r + 2) / 4), (byte)((a.g + b.g + c.g + d.g + 2) / 4),
                        (byte)((a.b + b.b + c.b + d.b + 2) / 4), (byte)((a.a + b.a + c.a + d.a + 2) / 4));
                }
            }
            return o;
        }

        /// <summary>RGB (istenirse alfa da) üzerinden PSNR (dB).</summary>
        internal static double Psnr(Color32[] a, Color32[] b, bool alpha)
        {
            double sum = 0;
            int ch = alpha ? 4 : 3;
            for (int i = 0; i < a.Length; i++)
            {
                double dr = a[i].r - b[i].r, dg = a[i].g - b[i].g, db = a[i].b - b[i].b;
                sum += dr * dr + dg * dg + db * db;
                if (alpha)
                {
                    double da = a[i].a - b[i].a;
                    sum += da * da;
                }
            }
            double mse = sum / ((double)a.Length * ch);
            return mse <= 1e-12 ? 99.0 : 10.0 * Math.Log10(255.0 * 255.0 / mse);
        }
    }
}
