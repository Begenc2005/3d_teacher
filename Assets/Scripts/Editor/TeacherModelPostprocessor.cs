using System.IO;
using UnityEditor;
using UnityEditor.AssetImporters;
using UnityEngine;
using UnityEngine.Rendering;

namespace UmmanMekdep.Teacher.Editor
{
    /// <summary>
    /// Assets/Characters altındaki öğretmen modelleri ve dokuları için içe aktarma ayarları.
    ///
    /// Model (FBX, Blender boru hattı: Tools/blender):
    ///  - 1 birim = 1 m, Humanoid avatar (Mixamo kemik adları), animasyon yok (klipler ayrı).
    ///  - Normaller FBX'ten (baş/gövde dikişinde kesintisiz), blendshape normalleri hesaplanır.
    ///  - Köşe başına en fazla 4 kemik ağırlığı.
    ///  - Materyaller URP/Lit; dokular ada göre bağlanır: materyal "TeacherMale_LOD0_Skin" ->
    ///    Textures/TeacherMale_LOD0_Skin_{BaseColor,Normal,MetallicSmoothness}.png.
    ///    "_Cards" materyalleri (saç, kaş, kirpik) alfa kesimli ve çift yüzlüdür.
    /// Dokular: *_Normal -> normal haritası, *_MetallicSmoothness -> doğrusal (sRGB kapalı),
    /// LOD1 dokuları en fazla 1024, LOD0 en fazla 2048. ASTC ayarı programcıya bırakıldı.
    /// </summary>
    public sealed class TeacherModelPostprocessor : AssetPostprocessor
    {
        public const string CharactersRoot = "Assets/Characters/";

        private const string UrpLit = "Universal Render Pipeline/Lit";

        // URP'nin kendi FBX materyal ön işlemcisinden SONRA çalış (aksi hâlde ayarlarımızı ezer).
        public override int GetPostprocessOrder() => 100;

        private static bool IsCharacterAsset(string path) =>
            path != null && path.Replace('\\', '/').StartsWith(CharactersRoot);

        private void OnPreprocessModel()
        {
            if (!IsCharacterAsset(assetPath) || !(assetImporter is ModelImporter mi))
            {
                return;
            }

            mi.globalScale = 1f;
            mi.useFileScale = true;
            mi.bakeAxisConversion = false;
            mi.importBlendShapes = true;
            mi.importVisibility = false;
            mi.importCameras = false;
            mi.importLights = false;
            mi.importNormals = ModelImporterNormals.Import;
            mi.importBlendShapeNormals = ModelImporterNormals.Calculate;
            mi.importTangents = ModelImporterTangents.CalculateMikk;
            mi.skinWeights = ModelImporterSkinWeights.Standard; // 4 ağırlık
            mi.optimizeGameObjects = false;
            mi.isReadable = false;
            mi.meshCompression = ModelImporterMeshCompression.Off;

            mi.importAnimation = false;
            mi.animationType = ModelImporterAnimationType.Human;
            mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;

            mi.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
            mi.materialLocation = ModelImporterMaterialLocation.InPrefab;
        }

        private void OnPreprocessTexture()
        {
            if (!IsCharacterAsset(assetPath) || !(assetImporter is TextureImporter ti))
            {
                return;
            }

            string n = Path.GetFileNameWithoutExtension(assetPath);
            ti.maxTextureSize = n.Contains("_LOD1_") ? 1024 : 2048;
            ti.mipmapEnabled = true;
            ti.wrapMode = TextureWrapMode.Clamp;
            if (n.EndsWith("_Normal"))
            {
                ti.textureType = TextureImporterType.NormalMap;
                ti.sRGBTexture = false;
                return;
            }

            ti.textureType = TextureImporterType.Default;
            bool linear = n.EndsWith("_MetallicSmoothness");
            ti.sRGBTexture = !linear;
            bool cards = n.Contains("_Cards_") && n.EndsWith("_BaseColor");
            ti.alphaSource = linear || cards ? TextureImporterAlphaSource.FromInput : TextureImporterAlphaSource.None;
            ti.alphaIsTransparency = cards;
        }

        private void OnPreprocessMaterialDescription(MaterialDescription description, Material material,
            AnimationClip[] materialAnimation)
        {
            if (!IsCharacterAsset(assetPath))
            {
                return;
            }

            Shader lit = Shader.Find(UrpLit);
            if (lit == null)
            {
                Debug.LogWarning("[TeacherModelPostprocessor] URP/Lit bulunamadı: " + assetPath);
                return;
            }

            material.shader = lit;
            string name = description.materialName;
            string dir = Path.GetDirectoryName(assetPath).Replace('\\', '/') + "/Textures/";

            material.SetColor("_BaseColor", Color.white);
            Texture2D baseMap = LoadTexture(dir + name + "_BaseColor.png");
            Texture2D normal = LoadTexture(dir + name + "_Normal.png");
            Texture2D ms = LoadTexture(dir + name + "_MetallicSmoothness.png");

            if (baseMap != null)
            {
                material.SetTexture("_BaseMap", baseMap);
                material.SetTexture("_MainTex", baseMap);
            }

            if (normal != null)
            {
                material.SetTexture("_BumpMap", normal);
                material.SetFloat("_BumpScale", 1f);
                material.EnableKeyword("_NORMALMAP");
            }

            if (ms != null)
            {
                material.SetTexture("_MetallicGlossMap", ms);
                material.SetFloat("_Metallic", 1f);
                material.SetFloat("_Smoothness", 1f); // pürüzsüzlük doku alfa kanalından
                material.SetFloat("_SmoothnessTextureChannel", 0f);
                material.EnableKeyword("_METALLICSPECGLOSSMAP");
            }

            material.SetFloat("_Surface", 0f);
            material.SetFloat("_WorkflowMode", 1f);
            if (name.EndsWith("_Cards"))
            {
                material.SetFloat("_AlphaClip", 1f);
                material.SetFloat("_Cutoff", 0.5f);
                material.SetFloat("_Cull", (float)CullMode.Off);
                material.EnableKeyword("_ALPHATEST_ON");
                material.SetOverrideTag("RenderType", "TransparentCutout");
                material.renderQueue = (int)RenderQueue.AlphaTest;
                material.doubleSidedGI = true;
            }
            else
            {
                material.SetFloat("_AlphaClip", 0f);
                material.SetFloat("_Cull", (float)CullMode.Back);
                material.DisableKeyword("_ALPHATEST_ON");
                material.SetOverrideTag("RenderType", "Opaque");
                material.renderQueue = (int)RenderQueue.Geometry;
            }
        }

        private Texture2D LoadTexture(string path)
        {
            if (!File.Exists(path))
            {
                return null;
            }

            // Doku, modelden önce içe aktarılsın ve değişince model yeniden içe aktarılsın.
            context.DependsOnArtifact(path);
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }
    }
}
