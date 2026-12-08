using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace UmmanMekdep.Teacher.Demo
{
    /// <summary>
    /// Öğretmen penceresinin stüdyo görünümü (kılavuz bölüm 7: yumuşak stüdyo ışığı, ağır gölge yok):
    ///  - Ortam ışığı: üç renkli (gök/ufuk/yer) ortam küresel harmoniği (SH). Oyuncu derlemesinde pişirilmiş
    ///    aydınlatma verisi olmadan da aynı sonucu versin diye çalışırken hesaplanıp atanır.
    ///  - Yansıma: küçük (32 px) nötr gri ortam küpü + önde yumuşak kutu ışığı; deri/göz/kumaş parlamaları için.
    ///  - Son işlem: tonemapping (varsayılan Neutral) ve hafif renk ayarı (Volume, çalışırken oluşturulur).
    ///  - Kamerada son işlem açık.
    /// Işıkların kendisi (ana, dolgu, arka) sahnededir (Umman Mekdep > Proje Kurulumu, TeacherLook).
    /// Oyunda OnEnable'da uygulanır; düzenleme modunda (ekran görüntüsü testleri) <see cref="Apply"/> çağrılır.
    /// </summary>
    [DisallowMultipleComponent]
    [RequireComponent(typeof(Volume))]
    public sealed class TeacherStudioLook : MonoBehaviour
    {
        [Header("Ortam ışığı (sRGB renkler)")]
        public Color ambientSky = new Color(0.68f, 0.69f, 0.72f);
        public Color ambientEquator = new Color(0.58f, 0.57f, 0.56f);
        public Color ambientGround = new Color(0.36f, 0.34f, 0.32f);
        [Range(0f, 2f)] public float ambientIntensity = 0.78f;

        [Header("Yansıma ortamı")]
        public Color reflectionColor = new Color(0.55f, 0.55f, 0.56f);
        public Color softboxColor = new Color(1f, 0.97f, 0.93f);
        [Range(0f, 16f)] public float softboxIntensity = 5f;
        [Tooltip("Öğretmenden kutu ışığına yön (dünya uzayı; öğretmen +Z'ye bakar). y = 0: dikey çevirmeye duyarsız.")]
        public Vector3 softboxDirection = new Vector3(-0.35f, 0f, 1f);
        [Range(5f, 60f)] public float softboxAngle = 24f;

        [Header("Son işlem")]
        public TonemappingMode tonemapping = TonemappingMode.Neutral;
        public float postExposure = 0.05f;
        [Range(-100f, 100f)] public float contrast = 6f;
        [Range(-100f, 100f)] public float saturation = 0f;

        private Cubemap _cube;
        private VolumeProfile _profile;

        public bool Applied { get; private set; }

        private void OnEnable()
        {
            if (Application.isPlaying)
            {
                Apply();
            }
        }

        private void OnDisable()
        {
            if (Applied)
            {
                Revert();
            }
        }

        /// <summary>Ortam, yansıma, son işlem ve kamera ayarlarını uygular.</summary>
        public void Apply()
        {
            ApplyReflection();
            DynamicGI.UpdateEnvironment(); // varsayılan yansıma küpü yenilensin
            ApplyAmbient();
            ApplyVolume();
            ApplyCamera();
            Applied = true;
        }

        /// <summary>Oluşturulan küp ve profili bırakır.</summary>
        public void Revert()
        {
            var volume = GetComponent<Volume>();
            if (volume != null && _profile != null && volume.HasInstantiatedProfile() && volume.profile == _profile)
            {
                volume.profile = null;
            }
            if (RenderSettings.customReflectionTexture == _cube && _cube != null)
            {
                RenderSettings.customReflectionTexture = null;
            }
            DestroyAsset(_cube);
            DestroyAsset(_profile);
            _cube = null;
            _profile = null;
            Applied = false;
        }

        private static void DestroyAsset(Object o)
        {
            if (o == null)
            {
                return;
            }
            if (Application.isPlaying)
            {
                Destroy(o);
            }
            else
            {
                DestroyImmediate(o);
            }
        }

        private void ApplyAmbient()
        {
            Color sky = ambientSky.linear * ambientIntensity;
            Color equator = ambientEquator.linear * ambientIntensity;
            Color ground = ambientGround.linear * ambientIntensity;
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = ambientSky;
            RenderSettings.ambientEquatorColor = ambientEquator;
            RenderSettings.ambientGroundColor = ambientGround;
            RenderSettings.ambientIntensity = ambientIntensity;
            RenderSettings.ambientProbe = TrilightProbe(sky, equator, ground);
        }

        /// <summary>
        /// Yukarı/ufuk/aşağı yönlerde verilen (doğrusal) ışınımı veren SH: sabit + yukarıdan + aşağıdan yönlü
        /// ışık bileşenlerinin, Unity'nin kendi değerlendirmesiyle (Evaluate) ölçülüp çözülen karışımı.
        /// </summary>
        public static SphericalHarmonicsL2 TrilightProbe(Color sky, Color equator, Color ground)
        {
            var dirs = new[] { Vector3.up, Vector3.right, Vector3.down };
            var basis = new SphericalHarmonicsL2[3];
            basis[0].AddAmbientLight(Color.white);
            basis[1].AddDirectionalLight(Vector3.up, Color.white, 1f);
            basis[2].AddDirectionalLight(Vector3.down, Color.white, 1f);

            // m[satır = yön, sütun = taban] (beyaz ışıkta tüm kanallar aynı: kırmızıyı kullan)
            var m = new float[3, 3];
            var results = new Color[3];
            for (int b = 0; b < 3; b++)
            {
                basis[b].Evaluate(dirs, results);
                for (int d = 0; d < 3; d++)
                {
                    m[d, b] = results[d].r;
                }
            }

            var probe = new SphericalHarmonicsL2();
            var target = new[] { sky, equator, ground };
            for (int c = 0; c < 3; c++)
            {
                var rhs = new float[3];
                for (int d = 0; d < 3; d++)
                {
                    rhs[d] = target[d][c];
                }
                float[] w = Solve3(m, rhs);
                for (int b = 0; b < 3; b++)
                {
                    for (int k = 0; k < 9; k++)
                    {
                        probe[c, k] += w[b] * basis[b][0, k];
                    }
                }
            }
            return probe;
        }

        /// <summary>3x3 doğrusal sistem (Cramer). Tekil ise sıfır.</summary>
        private static float[] Solve3(float[,] a, float[] r)
        {
            float Det(float[,] x) =>
                x[0, 0] * (x[1, 1] * x[2, 2] - x[1, 2] * x[2, 1]) -
                x[0, 1] * (x[1, 0] * x[2, 2] - x[1, 2] * x[2, 0]) +
                x[0, 2] * (x[1, 0] * x[2, 1] - x[1, 1] * x[2, 0]);
            float det = Det(a);
            var w = new float[3];
            if (Mathf.Abs(det) < 1e-8f)
            {
                return w;
            }
            for (int col = 0; col < 3; col++)
            {
                var t = (float[,])a.Clone();
                for (int row = 0; row < 3; row++)
                {
                    t[row, col] = r[row];
                }
                w[col] = Det(t) / det;
            }
            return w;
        }

        private void ApplyReflection()
        {
            const int size = 32;
            if (_cube == null)
            {
                _cube = new Cubemap(size, TextureFormat.RGBAHalf, true)
                {
                    name = "TeacherStudioReflection",
                    hideFlags = HideFlags.DontSave,
                };
            }
            Color baseColor = reflectionColor.linear;
            Color box = softboxColor.linear * softboxIntensity;
            Vector3 boxDir = softboxDirection.sqrMagnitude > 1e-6f ? softboxDirection.normalized : Vector3.forward;
            float cosOuter = Mathf.Cos(softboxAngle * Mathf.Deg2Rad);
            float cosInner = Mathf.Cos(softboxAngle * 0.6f * Mathf.Deg2Rad);
            var pixels = new Color[size * size];
            for (int f = 0; f < 6; f++)
            {
                for (int y = 0; y < size; y++)
                {
                    for (int x = 0; x < size; x++)
                    {
                        Vector3 dir = FaceDirection((CubemapFace)f, (x + 0.5f) / size * 2f - 1f, (y + 0.5f) / size * 2f - 1f);
                        float c = Vector3.Dot(dir, boxDir);
                        float k = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(cosOuter, cosInner, c));
                        pixels[y * size + x] = baseColor + box * k;
                    }
                }
                _cube.SetPixels(pixels, (CubemapFace)f, 0);
            }
            _cube.Apply(true, false);
            RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom;
            RenderSettings.customReflectionTexture = _cube;
            RenderSettings.reflectionIntensity = 1f;
        }

        /// <summary>Küp yüzündeki (s, t) ∈ [-1, 1] noktasının yönü (OpenGL/Unity küp düzeni).</summary>
        public static Vector3 FaceDirection(CubemapFace face, float s, float t)
        {
            switch (face)
            {
                case CubemapFace.PositiveX: return new Vector3(1f, -t, -s).normalized;
                case CubemapFace.NegativeX: return new Vector3(-1f, -t, s).normalized;
                case CubemapFace.PositiveY: return new Vector3(s, 1f, t).normalized;
                case CubemapFace.NegativeY: return new Vector3(s, -1f, -t).normalized;
                case CubemapFace.PositiveZ: return new Vector3(s, -t, 1f).normalized;
                default: return new Vector3(-s, -t, -1f).normalized;
            }
        }

        private void ApplyVolume()
        {
            var volume = GetComponent<Volume>();
            if (volume == null)
            {
                return;
            }
            if (_profile == null)
            {
                _profile = ScriptableObject.CreateInstance<VolumeProfile>();
                _profile.name = "TeacherStudioPost";
                _profile.hideFlags = HideFlags.DontSave;
            }
            if (!_profile.TryGet(out Tonemapping tm))
            {
                tm = _profile.Add<Tonemapping>(true);
            }
            tm.mode.Override(tonemapping);
            if (!_profile.TryGet(out ColorAdjustments ca))
            {
                ca = _profile.Add<ColorAdjustments>(true);
            }
            ca.postExposure.Override(postExposure);
            ca.contrast.Override(contrast);
            ca.saturation.Override(saturation);

            volume.isGlobal = true;
            volume.weight = 1f;
            volume.profile = _profile;
        }

        private void ApplyCamera()
        {
            Camera cam = GetComponent<Camera>();
            if (cam == null)
            {
                cam = Camera.main;
            }
            if (cam == null)
            {
                return;
            }
            UniversalAdditionalCameraData data = cam.GetUniversalAdditionalCameraData();
            if (data != null)
            {
                data.renderPostProcessing = true;
            }
        }
    }
}
