using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace UmmanMekdep.Teacher.Editor
{
    /// <summary>
    /// GameCI (game-ci/unity-builder) için özel derleme metodu:
    ///   buildMethod: UmmanMekdep.Teacher.Editor.AndroidBuild.Build
    /// GameCI'nin verdiği -customBuildPath, -androidVersionCode, -buildVersion ve -androidExportType
    /// argümanlarını okur. Derlemeden önce ProjectSetup ile URP, Android ayarları ve demo sahnesini hazırlar.
    /// Başarısızlıkta 1 koduyla çıkar.
    /// </summary>
    public static class AndroidBuild
    {
        private const string DefaultOutput = "Builds/Android/UmmanMekdep.apk";

        [MenuItem("Umman Mekdep/Android Derle (APK)")]
        public static void BuildFromMenu()
        {
            Run(DefaultOutput, null, null, false);
        }

        /// <summary>CI giriş noktası.</summary>
        public static void Build()
        {
            try
            {
                string path = GetArg("-customBuildPath") ?? DefaultOutput;
                string version = GetArg("-buildVersion");
                string versionCode = GetArg("-androidVersionCode");
                bool appBundle = string.Equals(GetArg("-androidExportType"), "androidAppBundle", StringComparison.OrdinalIgnoreCase);

                bool ok = Run(path, version, versionCode, appBundle);
                string smoke = GetArg("-smokeX86_64Path");
                if (ok && !string.IsNullOrEmpty(smoke))
                {
                    ok = BuildSmokeX86_64(smoke);
                }
                if (Application.isBatchMode)
                {
                    EditorApplication.Exit(ok ? 0 : 1);
                }
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                if (Application.isBatchMode)
                {
                    EditorApplication.Exit(1);
                }
                throw;
            }
        }

        private static bool Run(string outputPath, string version, string versionCode, bool appBundle)
        {
            if (EditorUserBuildSettings.activeBuildTarget != BuildTarget.Android)
            {
                EditorUserBuildSettings.SwitchActiveBuildTarget(BuildTargetGroup.Android, BuildTarget.Android);
            }

            ProjectSetup.EnsureUrp();
            ProjectSetup.ConfigurePlayer();
            ProjectSetup.EnsureDemoScene();
            // Materyaller (cilt gölgelendiricisi), Animator Controller, demo sahnesindeki model/ışık/arayüz:
            // batchmode'da InitializeOnLoad'ın delayCall'u derlemeden önce çalışmayabilir, açıkça çağır.
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
            AssetDatabase.SaveAssets();

            if (!string.IsNullOrEmpty(version) && version != "none")
            {
                PlayerSettings.bundleVersion = version;
            }
            if (int.TryParse(versionCode, out int code) && code > 0)
            {
                PlayerSettings.Android.bundleVersionCode = code;
            }
            EditorUserBuildSettings.buildAppBundle = appBundle;

            if (appBundle && outputPath.EndsWith(".apk", StringComparison.OrdinalIgnoreCase))
            {
                outputPath = Path.ChangeExtension(outputPath, ".aab");
            }
            string dir = Path.GetDirectoryName(outputPath);
            if (!string.IsNullOrEmpty(dir))
            {
                Directory.CreateDirectory(dir);
            }

            var options = new BuildPlayerOptions
            {
                scenes = new[] { ProjectSetup.DemoScenePath },
                locationPathName = outputPath,
                target = BuildTarget.Android,
                targetGroup = BuildTargetGroup.Android,
                // Faz 4e: oyun verisi LZ4HC ile sıkıştırılır (ASTC dokular dahil; açılışta hızlı açılır)
                options = BuildOptions.CompressWithLz4HC,
            };

            BuildReport report = BuildPipeline.BuildPlayer(options);
            BuildSummary summary = report.summary;
            Debug.Log($"[AndroidBuild] Sonuç: {summary.result}, boyut: {summary.totalSize / (1024f * 1024f):0.0} MB, " +
                      $"hata: {summary.totalErrors}, uyarı: {summary.totalWarnings}, çıktı: {outputPath}");
            LogLargestAssets(report);
            return summary.result == BuildResult.Succeeded;
        }

        /// <summary>
        /// Faz 7b: yalnız CI açılış duman testi için x86_64 APK'ları (dağıtılmaz). x86_64 Android emülatörü ARM64 APK'yı
        /// çeviriyle çalıştırırken Unity 6'nın yükleme iş parçacığı SIGILL ile düşüyor (telefonda sorunsuz açılan Faz 6a
        /// APK'sında da); aynı sahne/ayarlarla yerel x86_64 derlemesi emülatörde gerçek açılışı sınar.
        /// <paramref name="outputDir"/>'e dört APK: asıl ayarlar (UmmanMekdep-x86_64.apk) ve karşılaştırma için grafik
        /// API'si yalnız GLES3 (-gles), kare zamanlaması (Swappy) kapalı (-nopacing) ve ikisi birden (-gles-nopacing).
        /// Ardından ayarlar geri alınır (asıl APK ARM64, otomatik grafik API'leri, kare zamanlaması açık).
        /// </summary>
        private static bool BuildSmokeX86_64(string outputDir)
        {
            AndroidArchitecture arch = PlayerSettings.Android.targetArchitectures;
            bool pacing = PlayerSettings.Android.optimizedFramePacing;
            bool defaultApis = PlayerSettings.GetUseDefaultGraphicsAPIs(BuildTarget.Android);
            UnityEngine.Rendering.GraphicsDeviceType[] apis = PlayerSettings.GetGraphicsAPIs(BuildTarget.Android);
            bool ok = true;
            try
            {
                PlayerSettings.Android.targetArchitectures = AndroidArchitecture.X86_64;
                EditorUserBuildSettings.buildAppBundle = false;
                Directory.CreateDirectory(outputDir);
                foreach ((string suffix, bool gles, bool framePacing) in new[]
                         {
                             ("", false, pacing), ("-gles", true, pacing), ("-nopacing", false, false), ("-gles-nopacing", true, false),
                         })
                {
                    PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.Android, gles ? false : defaultApis);
                    PlayerSettings.SetGraphicsAPIs(BuildTarget.Android,
                        gles ? new[] { UnityEngine.Rendering.GraphicsDeviceType.OpenGLES3 } : apis);
                    PlayerSettings.Android.optimizedFramePacing = framePacing;
                    string path = Path.Combine(outputDir, "UmmanMekdep-x86_64" + suffix + ".apk");
                    BuildReport report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
                    {
                        scenes = new[] { ProjectSetup.DemoScenePath },
                        locationPathName = path,
                        target = BuildTarget.Android,
                        targetGroup = BuildTargetGroup.Android,
                        options = BuildOptions.CompressWithLz4HC,
                    });
                    Debug.Log($"[AndroidBuild] Duman testi x86_64 APK{suffix}: {report.summary.result} (GLES3 yalnız: {gles}, " +
                              $"kare zamanlaması: {framePacing}), çıktı: {path}");
                    ok &= report.summary.result == BuildResult.Succeeded;
                }
            }
            finally
            {
                PlayerSettings.Android.targetArchitectures = arch;
                PlayerSettings.Android.optimizedFramePacing = pacing;
                PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.Android, defaultApis);
                PlayerSettings.SetGraphicsAPIs(BuildTarget.Android, apis);
            }
            Debug.Log($"[AndroidBuild] Asıl ayarlar: otomatik grafik API'leri {defaultApis} ({string.Join(", ", apis)}), " +
                      $"kare zamanlaması {pacing}");
            return ok;
        }

        /// <summary>Faz 4e: APK'ya giren en büyük varlıklar (sıkıştırılmış paket boyutu) günlüğe.</summary>
        private static void LogLargestAssets(BuildReport report)
        {
            try
            {
                var rows = new System.Collections.Generic.List<(ulong size, string path)>();
                foreach (PackedAssets pa in report.packedAssets)
                {
                    foreach (PackedAssetInfo info in pa.contents)
                    {
                        rows.Add((info.packedSize, info.sourceAssetPath));
                    }
                }
                rows.Sort((a, b) => b.size.CompareTo(a.size));
                ulong total = 0;
                foreach ((ulong size, string _) in rows)
                {
                    total += size;
                }
                Debug.Log($"[AndroidBuild] Paketlenmiş varlıklar: {rows.Count}, toplam {total / (1024f * 1024f):0.0} MB (sıkıştırma öncesi)");
                for (int i = 0; i < rows.Count && i < 40; i++)
                {
                    Debug.Log($"[AndroidBuild]   {rows[i].size / 1024f:0} KB  {rows[i].path}");
                }
            }
            catch (Exception e)
            {
                Debug.LogWarning("[AndroidBuild] Varlık listesi alınamadı: " + e.Message);
            }
        }

        private static string GetArg(string name)
        {
            string[] args = Environment.GetCommandLineArgs();
            for (int i = 0; i < args.Length - 1; i++)
            {
                if (args[i] == name && !string.IsNullOrEmpty(args[i + 1]) && !args[i + 1].StartsWith("-"))
                {
                    return args[i + 1];
                }
            }
            return null;
        }
    }
}
