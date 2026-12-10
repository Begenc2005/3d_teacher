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
    /// İçe aktarıcının doku işlemleri de aynen uygulanır (yoksa fark ASTC'den değil önizlemeden gelir): alfası
    /// atılan dokularda alfa 1; saydam piksellere komşu renk (alphaIsTransparency, kartlar); mip zinciri ve her
    /// mip'te eşik kapsamasının korunması (mipMapsPreserveCoverage, kaş/kirpik/saç kartları). Bütün mip
    /// seviyeleri ayrı ayrı ASTC'ye sıkıştırılıp açılır (cihazda olduğu gibi).
    /// </summary>
    internal sealed class AstcPreview : IDisposable
    {
        private readonly List<(Renderer renderer, Material[] materials)> _restore = new List<(Renderer, Material[])>();
        private readonly List<Object> _created = new List<Object>();
        private static readonly Dictionary<string, Texture2D> Cache = new Dictionary<string, Texture2D>();

        public int Replaced { get; private set; }

        public static AstcPreview Swap(GameObject root) => Swap(root.GetComponentsInChildren<Renderer>(true));

        public static AstcPreview Swap(IEnumerable<Renderer> renderers)
        {
            var preview = new AstcPreview();
            foreach (Renderer r in renderers)
            {
                if (r == null)
                {
                    continue;
                }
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
            if (importer.alphaSource == TextureImporterAlphaSource.None)
            {
                for (int i = 0; i < px.Length; i++)
                {
                    px[i].a = 255;
                }
            }
            if (importer.alphaIsTransparency)
            {
                FillTransparent(px, w, h);
            }
            while (w > maxSize || h > maxSize)
            {
                px = Half(px, w, h);
                w /= 2;
                h /= 2;
            }

            // mip zinciri (kutu süzgeci); kartlarda her seviyede eşik kapsaması mip 0'daki gibi
            var mips = new List<Color32[]> { px };
            var sizes = new List<Vector2Int> { new Vector2Int(w, h) };
            float reference = importer.alphaTestReferenceValue;
            float coverage = importer.mipMapsPreserveCoverage ? Coverage(px, reference * 255f) : -1f;
            while (sizes[sizes.Count - 1].x > 1 || sizes[sizes.Count - 1].y > 1)
            {
                Vector2Int sz = sizes[sizes.Count - 1];
                Color32[] next = Half(mips[mips.Count - 1], sz.x, sz.y);
                if (coverage >= 0f)
                {
                    KeepCoverage(next, coverage, reference);
                }
                mips.Add(next);
                sizes.Add(new Vector2Int(Mathf.Max(1, sz.x / 2), Mathf.Max(1, sz.y / 2)));
            }

            var work = new Texture2D(w, h, TextureFormat.RGBA32, mips.Count, linear);
            for (int m = 0; m < mips.Count && m < work.mipmapCount; m++)
            {
                work.SetPixels32(mips[m], m);
            }
            work.Apply(false);
            TextureFormat fmt = ToTextureFormat(plan);
            var back = new List<Color32[]>();
            try
            {
                EditorUtility.CompressTexture(work, fmt, TextureCompressionQuality.Normal);
                for (int m = 0; m < work.mipmapCount; m++)
                {
                    back.Add(work.GetPixels32(m));
                }
            }
            catch (Exception e)
            {
                TeacherAnimationTests.Log($"[ASTC] {name}: sıkıştırma/açma yapılamadı ({e.Message}); özgün doku kullanılıyor");
                Object.DestroyImmediate(work);
                return null;
            }
            int levels = work.mipmapCount;
            Object.DestroyImmediate(work);
            if (back.Count == 0 || back[0] == null || back[0].Length != px.Length)
            {
                TeacherAnimationTests.Log($"[ASTC] {name}: açılan piksel sayısı uymuyor; özgün doku kullanılıyor");
                return null;
            }
            bool alpha = importer.alphaSource != TextureImporterAlphaSource.None;
            double psnr = Psnr(px, back[0], alpha);
            TeacherAnimationTests.Log($"[ASTC] {name}: {fmt} {w}x{h}, {levels} mip, PSNR {psnr:F1} dB" +
                                      $"{(alpha ? " (alfa dahil)" : "")}" +
                                      $"{(importer.alphaIsTransparency ? ", saydam renk dolgusu" : "")}" +
                                      $"{(coverage >= 0f ? $", kapsama korunur ({coverage:P0} >= {reference:F2})" : "")}");

            var result = new Texture2D(w, h, TextureFormat.RGBA32, levels, linear)
            {
                name = name + " (ASTC)",
                wrapMode = src.wrapMode,
                filterMode = src.filterMode,
                anisoLevel = src.anisoLevel,
                hideFlags = HideFlags.DontSave,
            };
            for (int m = 0; m < levels && m < result.mipmapCount; m++)
            {
                result.SetPixels32(back[m], m);
            }
            result.Apply(false);
            Cache[path] = result;
            return result;
        }

        /// <summary>Alfa eşiği geçen piksellerin oranı.</summary>
        private static float Coverage(Color32[] px, float threshold)
        {
            int n = 0;
            foreach (Color32 c in px)
            {
                if (c.a >= threshold)
                {
                    n++;
                }
            }
            return px.Length > 0 ? (float)n / px.Length : 0f;
        }

        /// <summary>
        /// mipMapsPreserveCoverage: mip seviyesinin alfası bir katsayıyla çarpılır; katsayı, eşiği geçen piksel
        /// oranı mip 0'dakine eşit olacak biçimde ikiye bölmeyle bulunur.
        /// </summary>
        private static void KeepCoverage(Color32[] px, float target, float reference)
        {
            float lo = 0.01f, hi = 1f; // eşik (0..1): oran eşikle azalır
            for (int it = 0; it < 14; it++)
            {
                float mid = 0.5f * (lo + hi);
                if (Coverage(px, mid * 255f) > target)
                {
                    lo = mid;
                }
                else
                {
                    hi = mid;
                }
            }
            float scale = reference / Mathf.Max(0.5f * (lo + hi), 1e-3f);
            for (int i = 0; i < px.Length; i++)
            {
                px[i].a = (byte)Mathf.Clamp(Mathf.RoundToInt(px[i].a * scale), 0, 255);
            }
        }

        /// <summary>
        /// alphaIsTransparency: tamamen saydam piksellerin rengi en yakın saydam olmayan bölgeden doldurulur
        /// (itme-çekme piramidi); süzgeç ve mip'ler kenara açık/koyu saçak taşımaz.
        /// </summary>
        private static void FillTransparent(Color32[] px, int w, int h)
        {
            var levels = new List<(float[] r, float[] g, float[] b, float[] wgt, int w, int h)>();
            int n0 = w * h;
            float[] r0 = new float[n0], g0 = new float[n0], b0 = new float[n0], w0 = new float[n0];
            for (int i = 0; i < n0; i++)
            {
                float k = px[i].a > 0 ? 1f : 0f;
                r0[i] = px[i].r * k;
                g0[i] = px[i].g * k;
                b0[i] = px[i].b * k;
                w0[i] = k;
            }
            levels.Add((r0, g0, b0, w0, w, h));
            while (levels[levels.Count - 1].w > 1 || levels[levels.Count - 1].h > 1)
            {
                var p = levels[levels.Count - 1];
                int nw = Mathf.Max(1, (p.w + 1) / 2), nh = Mathf.Max(1, (p.h + 1) / 2);
                float[] r = new float[nw * nh], g = new float[nw * nh], b = new float[nw * nh], wg = new float[nw * nh];
                for (int y = 0; y < p.h; y++)
                {
                    for (int x = 0; x < p.w; x++)
                    {
                        int s = y * p.w + x, d = (y / 2) * nw + x / 2;
                        r[d] += p.r[s];
                        g[d] += p.g[s];
                        b[d] += p.b[s];
                        wg[d] += p.wgt[s];
                    }
                }
                levels.Add((r, g, b, wg, nw, nh));
            }
            // çekme: ağırlığı olmayan piksel üst seviyenin ortalama rengini alır
            for (int l = levels.Count - 2; l >= 0; l--)
            {
                var c = levels[l];
                var p = levels[l + 1];
                for (int y = 0; y < c.h; y++)
                {
                    for (int x = 0; x < c.w; x++)
                    {
                        int i = y * c.w + x;
                        if (c.wgt[i] > 0f)
                        {
                            continue;
                        }
                        int j = (y / 2) * p.w + x / 2;
                        float k = Mathf.Max(p.wgt[j], 1e-6f);
                        c.r[i] = p.r[j] / k;
                        c.g[i] = p.g[j] / k;
                        c.b[i] = p.b[j] / k;
                        c.wgt[i] = 1f;
                    }
                }
            }
            for (int i = 0; i < n0; i++)
            {
                if (px[i].a > 0)
                {
                    continue;
                }
                px[i].r = (byte)Mathf.Clamp(Mathf.RoundToInt(r0[i]), 0, 255);
                px[i].g = (byte)Mathf.Clamp(Mathf.RoundToInt(g0[i]), 0, 255);
                px[i].b = (byte)Mathf.Clamp(Mathf.RoundToInt(b0[i]), 0, 255);
            }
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
