using System.Linq;
using UmmanMekdep.Teacher.Demo;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;

namespace UmmanMekdep.Teacher.Editor
{
    /// <summary>
    /// Öğretmenin Unity'deki görünümü tek yerde (Blender önizlemesine, docs/previews/final, yakın olsun diye):
    ///  - Materyaller: cilt/göz/ağız içi "Umman Mekdep/Teacher Skin" (wrap aydınlatma, kırmızımsı saçılma ve kenar
    ///    ışığı, kornea parıltısı, ağız içi karartma); kumaş ve kartlar URP/Lit.
    ///  - URP: HDR (32 bit), yumuşak gölgeler, son işlem verisi; ucuz telefon için tek kaskad, 1024 gölge haritası.
    ///  - Demo sahnesi (kılavuz bölüm 7): ana (yumuşak gölgeli) + dolgu + hafif arka ışık; kamerada
    ///    TeacherStudioLook (ortam ışığı, yansıma, Neutral tonemapping).
    /// Değerler buradan değiştirilir; Proje Kurulumu / CI her çalıştırmada materyallere ve sahneye yazar.
    /// </summary>
    public static class TeacherLook
    {
        public const string SkinShaderName = "Umman Mekdep/Teacher Skin";

        public static bool UsesSkinShader(string materialName) =>
            materialName != null && (materialName.EndsWith("_Skin") || materialName.EndsWith("_Misc") ||
                                     materialName.EndsWith("_SkinMisc"));

        private static readonly Vector4 None = Vector4.zero;

        /// <summary>Atlas bölgeleri (Tools/blender/teacher_spec.py ATLAS): (cilt, göz, gümüş).</summary>
        public static (Vector4 skin, Vector4 eye, Vector4 silver) Regions(string materialName)
        {
            if (materialName.EndsWith("_SkinMisc"))
            {
                return (new Vector4(0f, 0f, 0.75f, 1f), new Vector4(0.75f, 0.75f, 1f, 1f), new Vector4(0.75f, 0f, 1f, 0.25f));
            }
            if (materialName.EndsWith("_Misc"))
            {
                return (None, new Vector4(0f, 0.5f, 0.5f, 1f), new Vector4(0.5f, 0f, 1f, 0.5f));
            }
            return (new Vector4(0f, 0f, 1f, 1f), None, None);
        }

        public static void ApplySkinMaterial(Material m, string name)
        {
            (Vector4 skin, Vector4 eye, Vector4 silver) = Regions(name);
            m.SetVector("_SkinRect", skin);
            m.SetVector("_EyeRect", eye);
            m.SetVector("_SilverRect", silver);
            m.SetFloat("_Metallic", 1f);
            m.SetFloat("_Smoothness", 1f);

            // Cilt: Blender'daki AgX görüntü dönüşümü turuncuyu kırar; burada doygunluk biraz indirilir.
            m.SetFloat("_SkinSaturation", 0.68f);
            m.SetColor("_SkinTint", new Color(1f, 0.99f, 1f));
            m.SetFloat("_SkinSmoothness", 0.4f);
            m.SetFloat("_SkinSpecular", 0.65f);
            m.SetFloat("_Wrap", 0.5f);
            m.SetColor("_ScatterColor", new Color(0.9f, 0.3f, 0.18f));
            m.SetFloat("_ScatterStrength", 0.5f);
            m.SetColor("_RimColor", new Color(1f, 0.8f, 0.7f));
            m.SetFloat("_RimStrength", 0.14f);
            m.SetFloat("_RimPower", 3.5f);

            // Göz: kırık beyaz sklera, üst kapak gölgesi, kamera yönlü kornea parıltısı (sol üstte)
            m.SetColor("_ScleraTint", new Color(0.92f, 0.9f, 0.88f));
            // Faz 4b: üst kapak gölgesi hafifletildi (ağır, sert bakış). Faz 6: kadın 5f1202c görünümüne döndü,
            // kapak gölgesi Faz 3 değerinde (erkek değişmedi)
            m.SetFloat("_EyeLidShadow", name.Contains("TeacherFemale") ? 0.45f : 0.25f);
            m.SetFloat("_EyeSmoothness", 0.92f);
            m.SetVector("_CatchDir", new Vector4(0.3f, 0.4f, 1f, 0f)); // ana ışık yönünde (görünüm uzayı)
            m.SetFloat("_CatchPower", 350f);
            m.SetFloat("_CatchIntensity", 3f);

            m.SetFloat("_MouthDarken", 0.65f);
        }

        /// <summary>Kadın kumaşında pürüzsüzlük dokusu alfasının çarpanı (URP/Lit _Smoothness).</summary>
        public const float ClothSmoothnessFemale = 0.5f;

        public static void ApplyLitMaterial(Material m, string name)
        {
            m.SetFloat("_EnvironmentReflections", 1f);
            m.SetFloat("_SpecularHighlights", 1f);
            m.DisableKeyword("_ENVIRONMENTREFLECTIONS_OFF");
            m.DisableKeyword("_SPECULARHIGHLIGHTS_OFF");
            // Faz 6: kadın kumaşı 5f1202c dokusuyla (pürüzsüzlük ~0,30). Blender'da pürüzlülük 0,7 + sheen yumuşak
            // kumaş görünür, URP GGX'te aynı değer kolda/göğüste saten gibi parlıyordu: Unity'de doku alfası yarıya
            // çarpılır (elbise ~0,15; doku ve Blender görünümü değişmez). Erkek değişmedi.
            if (name.Contains("TeacherFemale") && name.EndsWith("_Cloth"))
            {
                m.SetFloat("_Smoothness", ClothSmoothnessFemale);
            }
            if (name.EndsWith("_Cards"))
            {
                ApplySoftCards(m);
            }
        }

        /// <summary>Kartların (saç, kaş, kirpik) çekirdek alfa eşiği; altındaki yumuşak kenar saçak geçişinde karışır.</summary>
        public const float CardsCutoff = 0.85f;

        /// <summary>Kartların gölgelendiricisi (çekirdek + yumuşak saçak, çift yüz, URP Lit aydınlatması).</summary>
        public const string HairShaderName = "Umman Mekdep/Teacher Hair";

        /// <summary>
        /// Saç/kaş/kirpik kartları yumuşak kenarlı: <see cref="HairShaderName"/>. Çekirdek (alfa &gt;= 
        /// <see cref="CardsCutoff"/>) derinlik yazarak opak gibi, kalan yumuşak kenar karışımla çizilir; tırtıklı
        /// saç çizgisi ve kaş/kirpik noktaları olmaz, kartlar arasında sıralama sorunu da olmaz. URP/Lit'in saydam
        /// modu kullanılamaz: malzeme her yüklendiğinde doğrulanır ve derinlik yazımı kapatılır. Mobilde ek maliyet
        /// yalnızca küçük kart alanının ikinci çizimi.
        /// </summary>
        private static void ApplySoftCards(Material m)
        {
            Shader hair = Shader.Find(HairShaderName);
            if (hair == null)
            {
                Debug.LogWarning("[TeacherLook] " + HairShaderName + " bulunamadı; kartlar alfa kesimli URP/Lit kalır.");
                return;
            }
            if (m.shader != hair)
            {
                m.shader = hair;
            }
            m.SetFloat("_Surface", 0f);
            m.SetFloat("_AlphaClip", 1f);
            m.SetFloat("_Cutoff", CardsCutoff);
            m.EnableKeyword("_ALPHATEST_ON");
            m.DisableKeyword("_SURFACE_TYPE_TRANSPARENT"); // saçak geçişinde sabit
            m.SetOverrideTag("RenderType", "TransparentCutout");
            m.renderQueue = (int)UnityEngine.Rendering.RenderQueue.AlphaTest;
        }

        // ------------------------------------------------------------------ URP

        /// <summary>URP varlığı ve renderer: HDR, yumuşak gölge, son işlem verisi. Değiştiyse true.</summary>
        public static bool ConfigureUrp(UniversalRenderPipelineAsset asset)
        {
            if (asset == null)
            {
                return false;
            }
            var so = new SerializedObject(asset);
            bool changed = false;
            changed |= Set(so, "m_SupportsHDR", true);
            changed |= Set(so, "m_HDRColorBufferPrecision", 0); // 32 bit (R11G11B10): mobilde ucuz
            changed |= Set(so, "m_ColorGradingMode", 1); // HDR renk düzenleme (tonemapping)
            changed |= Set(so, "m_ColorGradingLutSize", 16);
            changed |= Set(so, "m_MainLightShadowsSupported", true);
            changed |= Set(so, "m_MainLightShadowmapResolution", 2048); // Faz 7: kamera ~4,5 m'de, tahta + duvar
            changed |= Set(so, "m_SoftShadowsSupported", true);
            changed |= Set(so, "m_SoftShadowQuality", 1); // düşük: 4 örnek
            changed |= Set(so, "m_ShadowDistance", 6.5f); // Faz 7: öğretmen kameraya ~3,3–5 m, duvar 1,2 m arkada
            changed |= Set(so, "m_ShadowCascadeCount", 1);
            changed |= Set(so, "m_AdditionalLightsRenderingMode", 1); // piksel başına
            changed |= Set(so, "m_AdditionalLightsPerObjectLimit", 4);
            changed |= Set(so, "m_MSAA", 2);
            if (changed)
            {
                so.ApplyModifiedPropertiesWithoutUndo();
                EditorUtility.SetDirty(asset);
            }

            foreach (ScriptableRendererData data in RendererDataList(asset))
            {
                changed |= EnsurePostProcessData(data);
            }
            return changed;
        }

        private static ScriptableRendererData[] RendererDataList(UniversalRenderPipelineAsset asset)
        {
            var so = new SerializedObject(asset);
            SerializedProperty list = so.FindProperty("m_RendererDataList");
            if (list == null || !list.isArray)
            {
                return new ScriptableRendererData[0];
            }
            return Enumerable.Range(0, list.arraySize)
                .Select(i => list.GetArrayElementAtIndex(i).objectReferenceValue as ScriptableRendererData)
                .Where(d => d != null).ToArray();
        }

        /// <summary>Kodla oluşturulan renderer'da son işlem verisi boş kalıyordu (tonemapping çalışmaz).</summary>
        private static bool EnsurePostProcessData(ScriptableRendererData data)
        {
            var so = new SerializedObject(data);
            SerializedProperty p = so.FindProperty("postProcessData");
            if (p == null || p.objectReferenceValue != null)
            {
                return false;
            }
            string guid = AssetDatabase.FindAssets("t:PostProcessData", new[] { "Packages/com.unity.render-pipelines.universal" })
                .FirstOrDefault();
            if (guid == null)
            {
                Debug.LogWarning("[TeacherLook] PostProcessData bulunamadı; son işlem renderer'a bağlanmadı.");
                return false;
            }
            p.objectReferenceValue = AssetDatabase.LoadAssetAtPath<Object>(AssetDatabase.GUIDToAssetPath(guid));
            so.ApplyModifiedPropertiesWithoutUndo();
            EditorUtility.SetDirty(data);
            Debug.Log("[TeacherLook] Renderer'a son işlem verisi bağlandı: " + AssetDatabase.GUIDToAssetPath(guid));
            return true;
        }

        private static bool Set(SerializedObject so, string prop, bool v)
        {
            SerializedProperty p = so.FindProperty(prop);
            if (p == null || p.propertyType != SerializedPropertyType.Boolean || p.boolValue == v)
            {
                return false;
            }
            p.boolValue = v;
            return true;
        }

        private static bool Set(SerializedObject so, string prop, int v)
        {
            SerializedProperty p = so.FindProperty(prop);
            if (p == null || (p.propertyType != SerializedPropertyType.Integer && p.propertyType != SerializedPropertyType.Enum))
            {
                return false;
            }
            if (p.propertyType == SerializedPropertyType.Enum)
            {
                if (p.enumValueIndex == v && p.intValue == v)
                {
                    return false;
                }
                p.intValue = v;
                return true;
            }
            if (p.intValue == v)
            {
                return false;
            }
            p.intValue = v;
            return true;
        }

        private static bool Set(SerializedObject so, string prop, float v)
        {
            SerializedProperty p = so.FindProperty(prop);
            if (p == null || p.propertyType != SerializedPropertyType.Float || Mathf.Approximately(p.floatValue, v))
            {
                return false;
            }
            p.floatValue = v;
            return true;
        }

        // ------------------------------------------------------------------ sahne

        /// <summary>Işık kurulumu: ad, yön (ışığın gittiği yön), şiddet, renk, gölge.</summary>
        private static readonly (string name, Vector3 dir, float intensity, Color color, bool shadows)[] Lights =
        {
            // Blender önizlemesindeki (Tools/blender/render_utils.py) üç alan ışığının Unity eksenlerindeki yönleri
            // (Blender (x, y, z) -> Unity (-x, z, -y); öğretmen +Z'ye, kamera -Z'ye bakar; izleyicinin sağı = -X).
            // Ana: önden, izleyicinin sağından, yukarıdan (Blender "PV_Rim"); yumuşak, hafif gölgeli
            ("Key Light", new Vector3(0.6f, -0.75f, -1.8f), 2.3f, new Color(1f, 0.98f, 0.95f), true),
            // Dolgu: sağ arkadan, göz hizasına yakın, serin (Blender "PV_Fill"); yanak/çene kenarı
            ("Fill Light", new Vector3(1.6f, -0.15f, 1.6f), 0.7f, new Color(0.93f, 0.96f, 1f), false),
            // Arka (kenar) ışık: sol arkadan yukarıdan, sıcak (Blender "PV_Key"); saç, kulak ve omuz kenarı
            ("Rim Light", new Vector3(-1.2f, -0.65f, 1.9f), 1.4f, new Color(1f, 0.96f, 0.91f), false),
        };

        /// <summary>Demo sahnesinin ışıkları, ortamı ve kamera görünümü. Değiştiyse true.</summary>
        public static bool ConfigureScene(Scene scene)
        {
            bool changed = false;
            GameObject[] roots = scene.GetRootGameObjects();
            Light key = null;
            foreach ((string name, Vector3 dir, float intensity, Color color, bool shadows) in Lights)
            {
                GameObject go = roots.FirstOrDefault(g => g.name == name);
                if (go == null)
                {
                    go = new GameObject(name);
                    SceneManager.MoveGameObjectToScene(go, scene);
                    changed = true;
                }
                var light = go.GetComponent<Light>();
                if (light == null)
                {
                    light = go.AddComponent<Light>();
                    changed = true;
                }
                Quaternion rot = Quaternion.LookRotation(dir.normalized, Vector3.up);
                changed |= light.type != UnityEngine.LightType.Directional || !Mathf.Approximately(light.intensity, intensity) ||
                           light.color != color || Quaternion.Angle(go.transform.rotation, rot) > 0.01f ||
                           light.shadows != (shadows ? LightShadows.Soft : LightShadows.None);
                light.type = UnityEngine.LightType.Directional;
                light.intensity = intensity;
                light.color = color;
                light.useColorTemperature = false;
                light.shadows = shadows ? LightShadows.Soft : LightShadows.None;
                light.shadowStrength = 0.55f;
                light.shadowBias = 0.02f;
                light.shadowNormalBias = 0.3f;
                light.renderMode = LightRenderMode.ForcePixel;
                light.lightmapBakeType = LightmapBakeType.Realtime;
                go.transform.rotation = rot;
                if (name == "Key Light")
                {
                    key = light;
                }
            }
            if (key != null && RenderSettings.sun != key)
            {
                RenderSettings.sun = key;
                changed = true;
            }

            // Ortam: Trilight (TeacherStudioLook çalışırken SH'yi de yazar)
            var look = Object.FindObjectsByType<TeacherStudioLook>(FindObjectsInactive.Include, FindObjectsSortMode.None)
                .FirstOrDefault(l => l.gameObject.scene == scene);
            Camera cam = roots.SelectMany(g => g.GetComponentsInChildren<Camera>(true)).FirstOrDefault();
            if (cam != null && look == null)
            {
                if (cam.GetComponent<Volume>() == null)
                {
                    cam.gameObject.AddComponent<Volume>();
                }
                look = cam.gameObject.AddComponent<TeacherStudioLook>();
                changed = true;
            }
            if (look != null)
            {
                var volume = look.GetComponent<Volume>();
                if (!volume.isGlobal)
                {
                    volume.isGlobal = true;
                    changed = true;
                }
                if (RenderSettings.ambientMode != AmbientMode.Trilight || RenderSettings.ambientSkyColor != look.ambientSky)
                {
                    RenderSettings.ambientMode = AmbientMode.Trilight;
                    RenderSettings.ambientSkyColor = look.ambientSky;
                    RenderSettings.ambientEquatorColor = look.ambientEquator;
                    RenderSettings.ambientGroundColor = look.ambientGround;
                    changed = true;
                }
            }
            if (cam != null)
            {
                UniversalAdditionalCameraData data = cam.GetUniversalAdditionalCameraData();
                if (data != null && !data.renderPostProcessing)
                {
                    data.renderPostProcessing = true;
                    changed = true;
                }
            }
            return changed;
        }
    }
}
