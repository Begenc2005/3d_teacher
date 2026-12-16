using System.Collections.Generic;
using System.IO;
using System.Linq;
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
    ///  - 1 birim = 1 m, Humanoid avatar, animasyon yok (klipler ayrı).
    ///  - Normaller FBX'ten (baş/gövde dikişinde kesintisiz), blendshape normalleri hesaplanır.
    ///  - Köşe başına en fazla 4 kemik ağırlığı.
    /// İçe aktarma sonrası (OnPostprocessAllAssets), model bir kez yeniden içe aktarılarak:
    ///  - Humanoid kemik eşlemesi Mixamo adlarıyla AÇIKÇA verilir (otomatik eşleme mixamorig:Root
    ///    yüzünden bacakları bulamıyordu).
    ///  - Materyaller harici URP/Lit .mat dosyalarına (Materials/&lt;ad&gt;.mat) eşlenir; dokular ada göre
    ///    bağlanır: "TeacherMale_LOD0_Skin" -> Textures/TeacherMale_LOD0_Skin_{BaseColor,Normal,MetallicSmoothness}.png.
    ///    "_Cards" materyalleri (saç, kaş, kirpik) çift yüzlü, yumuşak kenarlı (alfa karışımı + kesim, TeacherHair).
    /// Dokular: *_Normal -> normal haritası, *_MetallicSmoothness -> doğrusal (sRGB kapalı),
    /// LOD1 dokuları en fazla 1024, LOD0 en fazla 2048. ASTC ayarı programcıya bırakıldı.
    ///
    /// Jest klipleri (Assets/Animations/Teacher/&lt;klip&gt;.fbx): Humanoid (aynı Mixamo eşlemesi), malzeme yok,
    /// tek klip; adı dosya adı, kılavuzdaki döngü klipleri döngülü, kök (pelvis) kilitli ve orijinal konumda.
    ///
    /// İlk içe aktarma: .meta'da açık Humanoid eşlemesi yoksa Unity'nin otomatik eşlemesi mixamorig:Root yüzünden
    /// "Required human bone LeftUpperLeg not found" verir. Bu durumda model o tur Generic olarak içe aktarılır
    /// (hata yok), ardından OnPostprocessAllAssets eşlemeyi verip Humanoid olarak yeniden içe aktarır.
    /// Depodaki .meta'lar eşlemeyi zaten taşır (Tools/blender/unity_skeleton.py).
    /// </summary>
    public sealed class TeacherModelPostprocessor : AssetPostprocessor
    {
        public const string CharactersRoot = "Assets/Characters/";
        public const string AnimationsRoot = "Assets/Animations/Teacher/";

        /// <summary>Faz 7c: önce/sonra önizlemesi için Faz 7b klipleri (yalnız testler; klip ayarları aynı kural).</summary>
        public const string ReferenceAnimationsRoot = "Assets/Tests/Faz7bReference/";
        private const string Prefix = "mixamorig:";

        // URP'nin kendi FBX materyal ön işlemcisinden SONRA çalış.
        public override int GetPostprocessOrder() => 100;

        // Faz 4e: sürüm artınca bu işlemcinin dokunduğu varlıklar (Android ASTC ayarları) yeniden içe aktarılır.
        public override uint GetVersion() => 3;

        private static bool IsCharacterAsset(string path) =>
            path != null && path.Replace('\\', '/').StartsWith(CharactersRoot);

        private static bool IsCharacterModel(string path) =>
            IsCharacterAsset(path) && path.EndsWith(".fbx", System.StringComparison.OrdinalIgnoreCase);

        public static bool IsAnimationModel(string path) =>
            path != null && path.Replace('\\', '/').StartsWith(AnimationsRoot) &&
            path.EndsWith(".fbx", System.StringComparison.OrdinalIgnoreCase);

        /// <summary>humanDescription, Mixamo adlarıyla açık eşlemeyi (en azından bacakları) taşıyor mu?</summary>
        public static bool HasExplicitMapping(HumanDescription hd) =>
            hd.human != null && hd.human.Any(h => h.humanName == "LeftUpperLeg" && h.boneName == Prefix + "LeftUpLeg")
                             && hd.skeleton != null && hd.skeleton.Length > 0;

        /// <summary>Unity Humanoid adı -> Mixamo kemik adı (önek hariç).</summary>
        public static readonly Dictionary<string, string> HumanToMixamo = BuildHumanMap();

        private static Dictionary<string, string> BuildHumanMap()
        {
            var m = new Dictionary<string, string>
            {
                { "Hips", "Hips" }, { "Spine", "Spine" }, { "Chest", "Spine1" }, { "UpperChest", "Spine2" },
                { "Neck", "Neck" }, { "Head", "Head" }, { "Jaw", "Jaw" },
                { "LeftEye", "LeftEye" }, { "RightEye", "RightEye" },
            };
            foreach (string side in new[] { "Left", "Right" })
            {
                m[side + "Shoulder"] = side + "Shoulder";
                m[side + "UpperArm"] = side + "Arm";
                m[side + "LowerArm"] = side + "ForeArm";
                m[side + "Hand"] = side + "Hand";
                m[side + "UpperLeg"] = side + "UpLeg";
                m[side + "LowerLeg"] = side + "Leg";
                m[side + "Foot"] = side + "Foot";
                m[side + "Toes"] = side + "ToeBase";
                var fingers = new[] { ("Thumb", "Thumb"), ("Index", "Index"), ("Middle", "Middle"), ("Ring", "Ring"), ("Little", "Pinky") };
                var parts = new[] { "Proximal", "Intermediate", "Distal" };
                foreach (var (human, mixamo) in fingers)
                {
                    for (int i = 0; i < 3; i++)
                    {
                        m[side + " " + human + " " + parts[i]] = side + "Hand" + mixamo + (i + 1);
                    }
                }
            }
            return m;
        }

        private void OnPreprocessModel()
        {
            if (!(assetImporter is ModelImporter mi))
            {
                return;
            }
            if (IsAnimationModel(assetPath))
            {
                PreprocessAnimationModel(mi);
                return;
            }
            if (!IsCharacterAsset(assetPath))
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
            // Blendshape'li mesh'te eski yöntem tüm normalleri yumuşatma gruplarından yeniden hesaplar: Blender'ın
            // (yüz başına) gruplarıyla göz/ağız/burun çevresinde normal kopar, yüzde açık "hale" lekeleri çıkar.
            // FBX'teki normaller (Blender'daki gibi) kullanılsın; blendshape normalleri de hesaplanmasın
            // (küçük ağız/göz hareketlerinde fark görünmez, mobilde bellek ve GPU tasarrufu).
            SetLegacyBlendShapeNormals(mi, false);
            mi.importBlendShapeNormals = ModelImporterNormals.None;
            mi.importTangents = ModelImporterTangents.CalculateMikk;
            mi.skinWeights = ModelImporterSkinWeights.Standard; // 4 ağırlık
            mi.optimizeGameObjects = false;
            mi.isReadable = false;
            mi.meshCompression = ModelImporterMeshCompression.Off;

            mi.importAnimation = false;
            SetRig(mi);

            mi.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
            mi.materialLocation = ModelImporterMaterialLocation.InPrefab;
        }

        /// <summary>İçe aktarıcının "legacyComputeAllNormalsFromSmoothingGroupsWhenMeshHasBlendShapes" ayarı.</summary>
        public static bool GetLegacyBlendShapeNormals(ModelImporter mi)
        {
            SerializedProperty p = new SerializedObject(mi).FindProperty(LegacyNormalsProperty);
            return p != null && p.boolValue;
        }

        private const string LegacyNormalsProperty = "legacyComputeAllNormalsFromSmoothingGroupsWhenMeshHasBlendShapes";

        private static void SetLegacyBlendShapeNormals(ModelImporter mi, bool value)
        {
            var so = new SerializedObject(mi);
            SerializedProperty p = so.FindProperty(LegacyNormalsProperty);
            if (p == null)
            {
                Debug.LogWarning("[TeacherModelPostprocessor] " + LegacyNormalsProperty + " ayarı bulunamadı");
                return;
            }
            if (p.boolValue != value)
            {
                p.boolValue = value;
                so.ApplyModifiedPropertiesWithoutUndo();
            }
        }

        /// <summary>Eşleme varsa Humanoid; yoksa bu tur Generic (otomatik eşleme hatası olmasın).</summary>
        private void SetRig(ModelImporter mi)
        {
            mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            if (HasExplicitMapping(mi.humanDescription))
            {
                mi.animationType = ModelImporterAnimationType.Human;
            }
            else
            {
                Debug.Log("[TeacherModelPostprocessor] " + assetPath +
                          ": Humanoid eşlemesi yok; önce Generic içe aktarılıyor, eşleme sonra verilecek.");
                mi.animationType = ModelImporterAnimationType.Generic;
            }
        }

        private void PreprocessAnimationModel(ModelImporter mi)
        {
            mi.globalScale = 1f;
            mi.useFileScale = true;
            mi.bakeAxisConversion = false;
            // Yalnız iskelet içeren FBX'te tek kök düğüm ("Armature", -90° X dönüşü) varlık köküne katlanmasın:
            // katlanırsa Humanoid iskeleti modeldekiyle aynı uzayda olmaz ve poz yatık/100 kat ölçekli çıkar.
            mi.preserveHierarchy = true;
            mi.importBlendShapes = true; // greet/praise gülümseme eğrileri (Head blendshape'leri)
            mi.importVisibility = false;
            mi.importCameras = false;
            mi.importLights = false;
            mi.importConstraints = false;
            mi.materialImportMode = ModelImporterMaterialImportMode.None;
            mi.importAnimation = true;
            mi.resampleCurves = true;
            mi.animationCompression = ModelImporterAnimationCompression.KeyframeReduction;
            mi.animationRotationError = 0.2f;
            mi.animationPositionError = 0.2f;
            mi.animationScaleError = 0.5f;
            mi.optimizeGameObjects = false;
            SetRig(mi);
        }

        /// <summary>Klip ayarları: ad = dosya adı, döngü, kök kilitli (pelvis yerinde).</summary>
        private void OnPreprocessAnimation()
        {
            bool reference = assetPath != null && assetPath.Replace('\\', '/').StartsWith(ReferenceAnimationsRoot) &&
                             assetPath.EndsWith(".fbx", System.StringComparison.OrdinalIgnoreCase);
            if (!(IsAnimationModel(assetPath) || reference) || !(assetImporter is ModelImporter mi))
            {
                return;
            }
            string name = Path.GetFileNameWithoutExtension(assetPath);
            ModelImporterClipAnimation[] clips = mi.defaultClipAnimations;
            if (clips == null || clips.Length == 0)
            {
                return;
            }
            ModelImporterClipAnimation c = clips[0];
            c.name = name;
            c.loopTime = TeacherNames.IsLoopingClip(name);
            c.loopPose = false; // klipler zaten idle pozunda başlayıp bitiyor
            c.lockRootRotation = true;
            c.lockRootHeightY = true;
            c.lockRootPositionXZ = true;
            c.keepOriginalOrientation = true;
            c.keepOriginalPositionY = true;
            c.keepOriginalPositionXZ = true;
            c.heightFromFeet = false;
            c.mirror = false;
            mi.clipAnimations = new[] { c };
        }

        private void OnPreprocessTexture()
        {
            if (!IsCharacterAsset(assetPath) || !(assetImporter is TextureImporter ti))
            {
                return;
            }

            string n = Path.GetFileNameWithoutExtension(assetPath);
            // .meta yalnızca GUID içerdiğinde eksik alan küp dokuya (Cubemap) dönüşüyordu: şekli açıkça ver.
            ti.textureShape = TextureImporterShape.Texture2D;
            ti.npotScale = TextureImporterNPOTScale.None;
            ti.maxTextureSize = n.Contains("_LOD1_") ? 1024 : 2048;
            ti.mipmapEnabled = true;
            ti.wrapMode = TextureWrapMode.Clamp;
            ApplyAndroidCompression(ti, n);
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
            // İnce teller (saç kartları, kaş, kirpik) küçük mip seviyelerinde kaybolmasın: her mip seviyesinde
            // çekirdek eşiğini (malzemedeki _Cutoff, TeacherHair) geçen alan korunur.
            ti.mipMapsPreserveCoverage = cards;
            ti.alphaTestReferenceValue = cards ? TeacherLook.CardsCutoff : 0.5f;
        }

        /// <summary>
        /// Faz 4e: Android dokuları ASTC (önceden sıkıştırmasız RGB24/RGBA32: APK 109 MB, %97'si doku).
        /// Yüz ve göz renk dokuları (Skin, Misc; LOD1'de SkinMisc) 4x4 (8 bit/piksel), öbür renk ve normal
        /// dokuları 6x6 (3,56 bit/piksel). MetallicSmoothness yalnız düşük frekanslı pürüzsüzlük taşır: 8x8 ve
        /// yarı çözünürlük. Göz/diş/kaş (Misc) ve saç kartı (Cards) normalleri yarı çözünürlük (ayrıntı renk
        /// dokusunda); giysi normalleri de yarı çözünürlük (telefon penceresinde giysi ~1000 px: 1024 normal
        /// ekrandaki ayrıntıyı karşılar; APK ≤ 60 MB). Editör ve EditMode önizlemeleri (Standalone) sıkıştırmasız kalır; ASTC'nin görüntüye
        /// etkisi EditMode yakın planlarında gidiş-dönüş sıkıştırmayla gösterilir (Tests/EditMode/AstcPreview).
        /// </summary>
        public static void AndroidTexturePlan(string name, out TextureImporterFormat format, out int maxSize)
        {
            bool lod1 = name.Contains("_LOD1_");
            int full = lod1 ? 1024 : 2048;
            if (name.EndsWith("_MetallicSmoothness"))
            {
                format = TextureImporterFormat.ASTC_8x8;
                maxSize = full / 2;
            }
            else if (name.EndsWith("_Normal"))
            {
                format = TextureImporterFormat.ASTC_6x6;
                maxSize = name.Contains("_Skin") ? full : full / 2; // yüz normali tam; giysi/göz/kart yarı
            }
            else
            {
                bool face = name.Contains("_Skin_") || name.Contains("_Misc_") || name.Contains("_SkinMisc_");
                format = face ? TextureImporterFormat.ASTC_4x4 : TextureImporterFormat.ASTC_6x6;
                maxSize = full;
            }
        }

        private static void ApplyAndroidCompression(TextureImporter ti, string name)
        {
            AndroidTexturePlan(name, out TextureImporterFormat format, out int maxSize);
            TextureImporterPlatformSettings android = ti.GetPlatformTextureSettings("Android");
            android.overridden = true;
            android.format = format;
            android.maxTextureSize = maxSize;
            android.textureCompression = TextureImporterCompression.CompressedHQ;
            android.compressionQuality = (int)TextureCompressionQuality.Best;
            ti.SetPlatformTextureSettings(android);
        }

        /// <summary>Gömülü materyal yalnızca yedek: asıl materyaller harici .mat (bkz. EnsureMaterials).</summary>
        private void OnPreprocessMaterialDescription(MaterialDescription description, Material material,
            AnimationClip[] materialAnimation)
        {
            if (!IsCharacterAsset(assetPath))
            {
                return;
            }
            Shader lit = Shader.Find("Universal Render Pipeline/Lit");
            if (lit != null)
            {
                material.shader = lit;
            }
        }

        private static readonly HashSet<string> Configured = new HashSet<string>();

        /// <summary>
        /// Editör açıldıktan/derlemeden sonra (tüm varlıklar içe aktarılmışken) bir kez: her öğretmen
        /// modelinin harici materyalleri, dokuları ve Humanoid eşlemesi tamam mı, değilse tamamla.
        /// İlk içe aktarmada dokular henüz yüklenemiyorsa materyaller burada tamamlanır.
        /// </summary>
        [InitializeOnLoadMethod]
        private static void ScheduleVerify()
        {
            EditorApplication.delayCall += VerifyAll;
        }

        /// <summary>Menüden de çağrılabilir: Umman Mekdep > Öğretmen Materyallerini Onar.</summary>
        [MenuItem("Umman Mekdep/Öğretmen Materyallerini Onar")]
        public static void VerifyAll()
        {
            var roots = new[] { CharactersRoot.TrimEnd('/'), AnimationsRoot.TrimEnd('/') }
                .Where(AssetDatabase.IsValidFolder).ToArray();
            if (roots.Length == 0)
            {
                return;
            }
            foreach (string guid in AssetDatabase.FindAssets("t:Model", roots))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                bool anim = IsAnimationModel(path);
                if (!anim && !IsCharacterModel(path))
                {
                    continue;
                }
                var mi = AssetImporter.GetAtPath(path) as ModelImporter;
                var model = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (mi == null || model == null)
                {
                    continue;
                }
                bool changed = EnsureHumanoidMapping(mi, model);
                if (anim && !mi.preserveHierarchy)
                {
                    mi.preserveHierarchy = true; // eski içe aktarma: kök "Armature" katlanmış (poz yatık çıkar)
                    changed = true;
                }
                if (!anim)
                {
                    changed |= EnsureMaterials(mi, path);
                }
                if (changed)
                {
                    mi.SaveAndReimport();
                }
            }
        }

        private static void OnPostprocessAllAssets(string[] imported, string[] deleted, string[] moved, string[] movedFrom)
        {
            foreach (string path in imported)
            {
                bool anim = IsAnimationModel(path);
                if ((!anim && !IsCharacterModel(path)) || Configured.Contains(path))
                {
                    continue;
                }
                var mi = AssetImporter.GetAtPath(path) as ModelImporter;
                var model = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (mi == null || model == null)
                {
                    continue;
                }

                bool changed = EnsureHumanoidMapping(mi, model);
                if (anim && !mi.preserveHierarchy)
                {
                    mi.preserveHierarchy = true; // eski içe aktarma: kök "Armature" katlanmış (poz yatık çıkar)
                    changed = true;
                }
                if (!anim)
                {
                    changed |= EnsureMaterials(mi, path);
                }
                Configured.Add(path);
                if (changed)
                {
                    mi.SaveAndReimport();
                }
            }
        }

        /// <summary>Mixamo adlarıyla açık Humanoid eşlemesi ve dinlenme pozundan iskelet.</summary>
        private static bool EnsureHumanoidMapping(ModelImporter mi, GameObject model)
        {
            HumanDescription hd = mi.humanDescription;
            if (HasExplicitMapping(hd))
            {
                if (mi.animationType == ModelImporterAnimationType.Human)
                {
                    return false;
                }
                mi.animationType = ModelImporterAnimationType.Human;
                mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
                return true;
            }

            Transform[] all = model.GetComponentsInChildren<Transform>(true);
            var names = new HashSet<string>(all.Select(t => t.name));
            var human = new List<HumanBone>();
            foreach (KeyValuePair<string, string> kv in HumanToMixamo)
            {
                string bone = Prefix + kv.Value;
                if (!names.Contains(bone))
                {
                    continue;
                }
                human.Add(new HumanBone
                {
                    humanName = kv.Key,
                    boneName = bone,
                    limit = new HumanLimit { useDefaultValues = true },
                });
            }

            var skeleton = new List<SkeletonBone>();
            foreach (Transform t in all)
            {
                skeleton.Add(new SkeletonBone
                {
                    name = t.name,
                    position = t.localPosition,
                    rotation = t.localRotation,
                    scale = t.localScale,
                });
            }

            hd.human = human.ToArray();
            hd.skeleton = skeleton.ToArray();
            hd.upperArmTwist = 0.5f;
            hd.lowerArmTwist = 0.5f;
            hd.upperLegTwist = 0.5f;
            hd.lowerLegTwist = 0.5f;
            hd.armStretch = 0.05f;
            hd.legStretch = 0.05f;
            hd.feetSpacing = 0f;
            hd.hasTranslationDoF = false;
            mi.humanDescription = hd;
            mi.animationType = ModelImporterAnimationType.Human;
            mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            return true;
        }

        /// <summary>Materials/&lt;ad&gt;.mat (URP/Lit + dokular) oluşturur ve FBX'teki materyallere eşler.</summary>
        private static bool EnsureMaterials(ModelImporter mi, string modelPath)
        {
            string dir = Path.GetDirectoryName(modelPath).Replace('\\', '/');
            string matDir = dir + "/Materials";
            string texDir = dir + "/Textures/";
            Shader lit = Shader.Find("Universal Render Pipeline/Lit");
            if (lit == null)
            {
                Debug.LogWarning("[TeacherModelPostprocessor] URP/Lit bulunamadı: " + modelPath);
                return false;
            }

            Dictionary<AssetImporter.SourceAssetIdentifier, Object> remaps = mi.GetExternalObjectMap();
            // Modeldeki materyal adları: gömülü olanlar + zaten eşlenmiş olanlar
            var names = new HashSet<string>(AssetDatabase.LoadAllAssetsAtPath(modelPath).OfType<Material>().Select(m => m.name));
            foreach (var kv in remaps)
            {
                if (kv.Key.type == typeof(Material))
                {
                    names.Add(kv.Key.name);
                }
            }
            bool changed = false;
            foreach (string name in names)
            {
                string matPath = matDir + "/" + name + ".mat";
                var mat = AssetDatabase.LoadAssetAtPath<Material>(matPath);
                if (mat == null)
                {
                    if (!AssetDatabase.IsValidFolder(matDir))
                    {
                        AssetDatabase.CreateFolder(dir, "Materials");
                    }
                    mat = new Material(lit) { name = name };
                    AssetDatabase.CreateAsset(mat, matPath);
                }
                if (!ConfigureMaterial(mat, lit, texDir, name))
                {
                    Debug.LogWarning("[TeacherModelPostprocessor] Doku bulunamadı (henüz içe aktarılmamış olabilir): "
                                     + texDir + name + "_*.png");
                }
                EditorUtility.SetDirty(mat);

                var id = new AssetImporter.SourceAssetIdentifier(typeof(Material), name);
                if (!remaps.TryGetValue(id, out Object current) || current != mat)
                {
                    mi.AddRemap(id, mat);
                    changed = true;
                }
            }
            AssetDatabase.SaveAssets();
            return changed;
        }

        /// <summary>
        /// Ada göre dokular; cilt/göz/ağız içi materyalleri (_Skin, _Misc, _SkinMisc) "Umman Mekdep/Teacher Skin",
        /// kartlar (_Cards) "Umman Mekdep/Teacher Hair" gölgelendiricisi (TeacherLook), diğerleri URP/Lit.
        /// Dokulardan biri yoksa false.
        /// </summary>
        public static bool ConfigureMaterial(Material material, Shader lit, string texDir, string name)
        {
            Shader skin = TeacherLook.UsesSkinShader(name) ? Shader.Find(TeacherLook.SkinShaderName) : null;
            if (TeacherLook.UsesSkinShader(name) && skin == null)
            {
                Debug.LogWarning("[TeacherModelPostprocessor] " + TeacherLook.SkinShaderName + " bulunamadı; URP/Lit kullanılıyor: " + name);
            }
            Shader hair = name.EndsWith("_Cards") ? Shader.Find(TeacherLook.HairShaderName) : null;
            material.shader = skin != null ? skin : hair != null ? hair : lit;
            material.SetColor("_BaseColor", Color.white);
            var baseMap = AssetDatabase.LoadAssetAtPath<Texture2D>(texDir + name + "_BaseColor.png");
            var normal = AssetDatabase.LoadAssetAtPath<Texture2D>(texDir + name + "_Normal.png");
            var ms = AssetDatabase.LoadAssetAtPath<Texture2D>(texDir + name + "_MetallicSmoothness.png");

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
            if (skin != null)
            {
                TeacherLook.ApplySkinMaterial(material, name);
            }
            else
            {
                TeacherLook.ApplyLitMaterial(material, name);
            }
            return baseMap != null && normal != null && ms != null;
        }
    }
}
