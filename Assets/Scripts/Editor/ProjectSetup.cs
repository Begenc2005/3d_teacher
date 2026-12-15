using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;

namespace UmmanMekdep.Teacher.Editor
{
    /// <summary>
    /// Depoda yalnızca minimal iskelet (manifest + ProjectVersion) olduğu için URP varlığı, Android
    /// oyuncu ayarları ve demo sahnesi koddan üretilir. Yerelde bir kez menüden çalıştırıp çıkan
    /// dosyaları commit etmek yeterlidir; CI derlemesi de aynı adımları kendisi çağırır.
    /// </summary>
    public static class ProjectSetup
    {
        public const string SettingsFolder = "Assets/Settings";
        public const string UrpAssetPath = SettingsFolder + "/URP-Mobile.asset";
        public const string UrpRendererPath = SettingsFolder + "/URP-Mobile_Renderer.asset";
        public const string ScenesFolder = "Assets/Scenes";
        public const string DemoScenePath = ScenesFolder + "/TeacherDemo.unity";

        public const string CompanyName = "Umman Mekdep";
        public const string ProductName = "Umman Mekdep";
        public const string ApplicationId = "com.ummanmekdep.teacher3d";

        [MenuItem("Umman Mekdep/Proje Kurulumu (URP + Android + Demo Sahne)")]
        public static void RunAll()
        {
            EnsureUrp();
            ConfigurePlayer();
            EnsureDemoScene();
            TeacherAnimationSetup.EnsureAll();
            AssetDatabase.SaveAssets();
            Debug.Log("[ProjectSetup] Kurulum tamam. Assets/Settings, Assets/Scenes ve ProjectSettings değişikliklerini commit edin.");
        }

        /// <summary>URP varlığı yoksa oluşturur ve varsayılan render pipeline olarak atar.</summary>
        public static void EnsureUrp()
        {
            var asset = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(UrpAssetPath);
            if (asset == null)
            {
                EnsureFolder(SettingsFolder);

                var renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
                AssetDatabase.CreateAsset(renderer, UrpRendererPath);

                asset = UniversalRenderPipelineAsset.Create(renderer);
                // Ucuz Android için muhafazakâr ayarlar (kılavuz bölüm 3).
                asset.renderScale = 1f;
                asset.msaaSampleCount = 2;
                asset.shadowDistance = 3f;
                asset.supportsHDR = true; // tonemapping (TeacherLook); 32 bit renk tamponu
                AssetDatabase.CreateAsset(asset, UrpAssetPath);
                AssetDatabase.SaveAssets();
                Debug.Log("[ProjectSetup] URP varlığı oluşturuldu: " + UrpAssetPath);
            }

            if (GraphicsSettings.defaultRenderPipeline != asset)
            {
                GraphicsSettings.defaultRenderPipeline = asset;
            }
            if (TeacherLook.ConfigureUrp(asset))
            {
                AssetDatabase.SaveAssets();
                Debug.Log("[ProjectSetup] URP görünüm ayarları güncellendi (HDR, yumuşak gölge, son işlem).");
            }
        }

        /// <summary>Android oyuncu ayarları: IL2CPP + ARM64 (Google Play şartı), Linear renk uzayı.</summary>
        public static void ConfigurePlayer()
        {
            PlayerSettings.companyName = CompanyName;
            PlayerSettings.productName = ProductName;
            PlayerSettings.colorSpace = ColorSpace.Linear;
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.Portrait;

            PlayerSettings.SetApplicationIdentifier(NamedBuildTarget.Android, ApplicationId);
            PlayerSettings.SetScriptingBackend(NamedBuildTarget.Android, ScriptingImplementation.IL2CPP);
            PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
            // Faz 4e (APK boyutu): IL2CPP boyut odaklı kod üretimi, Unity açılış logosu yok (Unity 6'da her
            // lisansta kapatılabilir; 2,7 MB doku)
            PlayerSettings.SetIl2CppCodeGeneration(NamedBuildTarget.Android, Il2CppCodeGeneration.OptimizeSize);
            PlayerSettings.SplashScreen.show = false;
            PlayerSettings.SplashScreen.showUnityLogo = false; // kapalı açılışta da logo dokusu pakete giriyordu
            // Faz 4e: ASTC sonrası APK 61,8 MB. Görüntüyü etkilemeyen kazançlar: kullanılmayan köşe kanalları
            // (gölgelendiricilerin okumadığı UV/renk) atılır; IL2CPP yönetilen kod ayıklaması orta düzey
            // (çalışma zamanı kodunda yansıma yok)
            PlayerSettings.stripUnusedMeshComponents = true;
            PlayerSettings.SetManagedStrippingLevel(NamedBuildTarget.Android, ManagedStrippingLevel.Medium);
            // Faz 7: kare zamanlaması (Android Frame Pacing / Swappy) — 60 FPS'te ara ara 33 ms'lik kareyi azaltır
            PlayerSettings.Android.optimizedFramePacing = true;
            ApplyIcon();
        }

        public const string IconPath = "Assets/Art/Icon/UmmanMekdepIcon.png";

        /// <summary>
        /// Faz 7: uygulama ikonu (Tools/icon/make_icon.py: yeşil tahta, "UM"). Varsayılan ikon olarak atanır;
        /// Android tüm yoğunlukları bundan üretir. Ad: <see cref="ProductName"/> ("Umman Mekdep").
        /// </summary>
        public static bool ApplyIcon()
        {
            var icon = AssetDatabase.LoadAssetAtPath<Texture2D>(IconPath);
            if (icon == null)
            {
                Debug.LogWarning("[ProjectSetup] İkon bulunamadı: " + IconPath);
                return false;
            }
            Texture2D[] current = PlayerSettings.GetIcons(NamedBuildTarget.Unknown, IconKind.Application);
            if (current != null && current.Length > 0 && current[0] == icon)
            {
                return false;
            }
            PlayerSettings.SetIcons(NamedBuildTarget.Unknown, new[] { icon }, IconKind.Application);
            return true;
        }

        /// <summary>Demo sahnesi yoksa oluşturur: kamera (göz hizası, ~50 mm), ana + dolgu ışık, öğretmen kökü.</summary>
        public static void EnsureDemoScene()
        {
            if (!File.Exists(DemoScenePath))
            {
                EnsureFolder(ScenesFolder);
                Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

                var cameraGo = new GameObject("Main Camera");
                cameraGo.tag = "MainCamera";
                var cam = cameraGo.AddComponent<Camera>();
                cam.clearFlags = CameraClearFlags.SolidColor;
                cam.backgroundColor = new Color(0.86f, 0.86f, 0.86f); // nötr açık gri (kılavuz bölüm 7)
                cam.fieldOfView = 27f; // 24 mm sensörde ~50 mm odak
                cam.nearClipPlane = 0.05f;
                // Öğretmen +Z'ye bakar; kamera önünde, göz hizasında (~1.6 m) ona bakar.
                cameraGo.transform.position = new Vector3(0f, 1.55f, 1.6f);
                cameraGo.transform.rotation = Quaternion.LookRotation(new Vector3(0f, -0.08f, -1f));
                cameraGo.AddComponent<AudioListener>();

                var key = new GameObject("Key Light").AddComponent<Light>();
                key.type = UnityEngine.LightType.Directional;
                key.intensity = 1.1f;
                key.shadows = LightShadows.Soft;
                key.shadowStrength = 0.4f;
                key.transform.rotation = Quaternion.Euler(30f, 200f, 0f);

                var fill = new GameObject("Fill Light").AddComponent<Light>();
                fill.type = UnityEngine.LightType.Directional;
                fill.intensity = 0.45f;
                fill.shadows = LightShadows.None;
                fill.transform.rotation = Quaternion.Euler(15f, 140f, 0f);

                var teacher = new GameObject("Teacher");
                teacher.AddComponent<AudioSource>().playOnAwake = false;
                teacher.AddComponent<VisemeDriver>();
                teacher.AddComponent<BlinkController>();
                teacher.AddComponent<GazeController>();
                teacher.AddComponent<GestureController>();
                teacher.AddComponent<TeacherPacketPlayer>();
                teacher.AddComponent<TeacherDemo>();

                EditorSceneManager.SaveScene(scene, DemoScenePath);
                Debug.Log("[ProjectSetup] Demo sahnesi oluşturuldu: " + DemoScenePath + " (modeli 'Teacher' altına sürükleyin).");
            }

            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(DemoScenePath, true) };
        }

        private static void EnsureFolder(string path)
        {
            if (AssetDatabase.IsValidFolder(path))
            {
                return;
            }
            string parent = Path.GetDirectoryName(path)?.Replace('\\', '/');
            if (!string.IsNullOrEmpty(parent) && !AssetDatabase.IsValidFolder(parent))
            {
                EnsureFolder(parent);
            }
            AssetDatabase.CreateFolder(parent, Path.GetFileName(path));
        }
    }
}
