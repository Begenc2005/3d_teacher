using System.Collections.Generic;
using System.IO;
using System.Linq;
using NUnit.Framework;
using UmmanMekdep.Teacher.Demo;
using UmmanMekdep.Teacher.Editor;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Jest klipleri (kılavuz bölüm 6), Animator Controller (GestureController yapısı) ve TeacherDemo sahnesi.
    /// Son test demo sahnesinden URP ekran görüntüleri alır: artifacts/renders/*.png (CI artefaktı), kurulumun
    /// ürettiği dosyaları da artifacts/generated altına kopyalar.
    /// </summary>
    public class TeacherAnimationTests
    {
        /// <summary>Kılavuz bölüm 6'daki süreler (sn): en az, en çok.</summary>
        private static readonly Dictionary<string, (float min, float max)> Durations = new Dictionary<string, (float, float)>
        {
            { TeacherNames.IdleBreathe, (4f, 5f) },
            { TeacherNames.Talk1, (3f, 4f) },
            { TeacherNames.Talk2, (3f, 4f) },
            { TeacherNames.Talk3, (3f, 4f) },
            { TeacherNames.Listen, (2.9f, 3.1f) },
            { TeacherNames.Greet, (1.9f, 2.1f) },
            { TeacherNames.PointBoard, (2f, 3f) },
            { TeacherNames.Explain, (2f, 3f) },
            { TeacherNames.Think, (1.9f, 2.1f) },
            { TeacherNames.Nod, (0.9f, 1.1f) },
            { TeacherNames.Praise, (1.9f, 2.1f) },
            { TeacherNames.Encourage, (1.9f, 2.1f) },
        };

        [OneTimeSetUp]
        public void Setup()
        {
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
        }

        public static IEnumerable<string> Clips() => TeacherNames.AllClips;

        [TestCaseSource(nameof(Clips))]
        public void Clip_IsHumanoid_NamedAndTimed(string name)
        {
            // Faz 5c: ortak (erkek iskeletli) ve kadın iskeletli klip setleri aynı kurallara uyar
            CheckClipAsset(name, TeacherAnimationSetup.ClipPath(name), TeacherAnimationSetup.LoadClip(name));
            CheckClipAsset(name, TeacherAnimationSetup.FemaleClipPath(name),
                TeacherAnimationSetup.LoadClip(name, TeacherAnimationSetup.FemaleModelPath));
        }

        private static void CheckClipAsset(string name, string path, AnimationClip clip)
        {
            var importer = AssetImporter.GetAtPath(path) as ModelImporter;
            Assert.IsNotNull(importer, "Klip yok: " + path + " (Git LFS çekildi mi?)");
            Assert.AreEqual(ModelImporterAnimationType.Human, importer.animationType, name + ": Humanoid değil");
            Assert.IsTrue(TeacherModelPostprocessor.HasExplicitMapping(importer.humanDescription),
                name + ": .meta açık Humanoid eşlemesini taşımıyor (ilk içe aktarmada otomatik eşleme hatası)");

            Assert.IsNotNull(clip, path + ": FBX içinde klip yok");
            Assert.AreEqual(name, clip.name);
            Assert.IsTrue(clip.humanMotion, name + ": Humanoid kas eğrileri yok");
            Assert.AreEqual(30f, clip.frameRate, 0.01f, name + ": 30 fps değil");
            (float min, float max) = Durations[name];
            Assert.That(clip.length, Is.InRange(min - 0.05f, max + 0.05f), name + ": süre kılavuz dışında");
            Assert.AreEqual(TeacherNames.IsLoopingClip(name), clip.isLooping, name + ": döngü ayarı");

            var avatar = AssetDatabase.LoadAllAssetsAtPath(path).OfType<Avatar>().FirstOrDefault();
            Assert.IsNotNull(avatar, name + ": avatar yok");
            Assert.IsTrue(avatar.isValid && avatar.isHuman, name + ": avatar geçersiz");
        }

        [Test]
        public void SmileCurves_OnlyInGreetAndPraise()
        {
            foreach (string name in TeacherNames.AllClips.Concat(TeacherNames.AllClips.Select(c => "F:" + c)))
            {
                AnimationClip clip = name.StartsWith("F:")
                    ? TeacherAnimationSetup.LoadClip(name.Substring(2), TeacherAnimationSetup.FemaleModelPath)
                    : TeacherAnimationSetup.LoadClip(name);
                Assert.IsNotNull(clip, name);
                var bindings = AnimationUtility.GetCurveBindings(clip)
                    .Where(b => b.propertyName.StartsWith("blendShape.")).ToList();
                // Modeldeki yüz ağı kök düzeyinde "Head": eğri yolu aynı olmalı ki blendshape'e bağlansın.
                Assert.IsTrue(bindings.All(b => b.path == "Head" && b.type == typeof(SkinnedMeshRenderer)),
                    name + ": gülümseme eğrisi yolu 'Head' değil: " + string.Join(", ", bindings.Select(b => b.path)));
                var shapes = bindings.Select(b => b.propertyName).ToList();
                string clipName = name.StartsWith("F:") ? name.Substring(2) : name;
                bool smile = clipName == TeacherNames.Greet || clipName == TeacherNames.Praise;
                if (smile)
                {
                    CollectionAssert.Contains(shapes, "blendShape." + TeacherNames.MouthSmileLeft, name);
                    CollectionAssert.Contains(shapes, "blendShape." + TeacherNames.MouthSmileRight, name);
                }
                // Kılavuz: ağız, gözler ve göz kırpma klipte yok (yalnız greet/praise gülümsemesi).
                Assert.IsTrue(shapes.All(s => s.Contains("mouthSmile")), name + ": izin verilmeyen blendshape eğrisi: "
                                                                          + string.Join(", ", shapes));
                Assert.IsTrue(smile || shapes.Count == 0, name + ": gülümseme yalnız greet/praise'te olmalı");
            }
        }

        [Test]
        public void Controller_MatchesGestureController()
        {
            var ac = AssetDatabase.LoadAssetAtPath<AnimatorController>(TeacherAnimationSetup.ControllerPath);
            Assert.IsNotNull(ac, "Controller yok: " + TeacherAnimationSetup.ControllerPath);
            Assert.AreEqual(2, ac.layers.Length);
            Assert.AreEqual(TeacherNames.BaseLayer, ac.layers[0].name);
            Assert.AreEqual(TeacherNames.GestureLayer, ac.layers[1].name);

            AnimatorStateMachine baseSm = ac.layers[0].stateMachine;
            Assert.AreEqual(TeacherNames.IdleBreathe, baseSm.defaultState.name);
            Assert.AreEqual(TeacherAnimationSetup.LoadClip(TeacherNames.IdleBreathe), baseSm.defaultState.motion);

            AnimatorControllerLayer g = ac.layers[1];
            Assert.AreEqual(AnimatorLayerBlendingMode.Override, g.blendingMode);
            Assert.IsNotNull(g.avatarMask, "Jest katmanında üst gövde maskesi yok");
            Assert.IsFalse(g.avatarMask.GetHumanoidBodyPartActive(AvatarMaskBodyPart.LeftLeg));
            Assert.IsTrue(g.avatarMask.GetHumanoidBodyPartActive(AvatarMaskBodyPart.RightArm));
            var states = g.stateMachine.states.Select(s => s.state).ToDictionary(s => s.name);
            foreach (string clip in TeacherNames.AllClips.Where(c => c != TeacherNames.IdleBreathe))
            {
                Assert.IsTrue(states.ContainsKey(clip), "Jest katmanında durum yok: " + clip);
                Assert.AreEqual(TeacherAnimationSetup.LoadClip(clip), states[clip].motion, clip);
            }

            // Faz 5c: kadın aynı durumları kadın iskeletli kliplerle oynatır
            var oc = AssetDatabase.LoadAssetAtPath<AnimatorOverrideController>(TeacherAnimationSetup.FemaleControllerPath);
            Assert.IsNotNull(oc, "Kadın override controller yok: " + TeacherAnimationSetup.FemaleControllerPath);
            Assert.AreSame(ac, oc.runtimeAnimatorController);
            Assert.AreSame(oc, TeacherAnimationSetup.ControllerFor(TeacherAnimationSetup.FemaleModelPath));
            Assert.AreSame(ac, TeacherAnimationSetup.ControllerFor(TeacherAnimationSetup.MaleModelPath));
            foreach (string clip in TeacherNames.AllClips)
            {
                AnimationClip female = TeacherAnimationSetup.LoadClip(clip, TeacherAnimationSetup.FemaleModelPath);
                Assert.IsNotNull(female, clip);
                Assert.AreSame(female, oc[TeacherAnimationSetup.LoadClip(clip)], clip + ": kadın klibine eşlenmemiş");
            }
        }

        [Test]
        public void DemoScene_HasAnimatedTeacher()
        {
            Scene scene = EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single);
            GameObject teacher = scene.GetRootGameObjects().FirstOrDefault(g => g.name == "Teacher");
            Assert.IsNotNull(teacher);
            Animator animator = teacher.GetComponentInChildren<Animator>();
            Assert.IsNotNull(animator, "Sahnede öğretmen modeli yok");
            Assert.IsNotNull(animator.avatar);
            Assert.IsTrue(animator.avatar.isHuman);
            Assert.AreEqual(TeacherAnimationSetup.ControllerPath,
                AssetDatabase.GetAssetPath(animator.runtimeAnimatorController));
            Assert.IsNotNull(teacher.GetComponent<GestureController>());
            Assert.IsNotNull(teacher.GetComponent<TeacherPacketPlayer>());
            Assert.IsNotNull(teacher.GetComponent<TeacherDemo>());
            Assert.IsNotNull(teacher.GetComponent<FaceMoodController>());
            Camera cam = Object.FindFirstObjectByType<Camera>();
            Assert.IsNotNull(cam.GetComponent<TeacherFraming>(), "Kamerada TeacherFraming yok");
        }

        /// <summary>
        /// Her klip iki öğretmeni de dik tutar: kalça ≈1 m, baş kalçanın üstünde, eller göğüs önünde makul bir
        /// bölgede. (Yalnız iskelet içeren FBX'te kök "Armature" katlanırsa Humanoid poz yatık/100 kat çıkar.)
        /// </summary>
        [TestCaseSource(nameof(Clips))]
        public void Clip_PosesBothTeachersUpright(string name)
        {
            AnimationClip clip = TeacherAnimationSetup.LoadClip(name);
            Assert.IsNotNull(clip);
            var importer = (ModelImporter)AssetImporter.GetAtPath(TeacherAnimationSetup.ClipPath(name));
            Assert.IsTrue(importer.preserveHierarchy, name + ": preserveHierarchy kapalı");
            EditorCurveBinding[] curves = AnimationUtility.GetCurveBindings(clip);
            float armRange = 0f;
            foreach (EditorCurveBinding b in curves.Where(b => b.propertyName.StartsWith("Right Arm") ||
                                                               b.propertyName.StartsWith("Right Forearm")))
            {
                AnimationCurve c = AnimationUtility.GetEditorCurve(clip, b);
                float lo = c.keys.Min(k => k.value), hi = c.keys.Max(k => k.value);
                armRange = Mathf.Max(armRange, hi - lo);
            }
            Log($"[Klip] {name}: humanMotion={clip.humanMotion} eğri={curves.Length} sağ kol kas aralığı={armRange:0.000} " +
                $"süre={clip.length:0.00}");
            Assert.IsTrue(clip.humanMotion, name + ": Humanoid kas eğrisi yok");
            foreach (string model in new[] { TeacherAnimationSetup.MaleModelPath, TeacherAnimationSetup.FemaleModelPath })
            {
                var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(model));
                AnimationClip mclip = TeacherAnimationSetup.LoadClip(name, model);
                try
                {
                    var animator = go.GetComponent<Animator>();
                    Assert.IsNotNull(animator);
                    Assert.IsTrue(animator.isHuman, model + ": Humanoid değil");
                    // Faz 5c: öğretmenlerin boyu farklı; yükseklik sınırları boy oranıyla (erkekte 1) ölçeklenir
                    float k = TeacherFraming.TeacherScale(go.transform, animator);
                    foreach (float t in new[] { 0f, mclip.length * 0.5f })
                    {
                        string how = SamplePose(animator, mclip, t);
                        Log($"[Poz] {name} {Path.GetFileNameWithoutExtension(model)} t={t:0.00} yöntem={how} " +
                            $"kalça={animator.GetBoneTransform(HumanBodyBones.Hips).position} " +
                            $"sağ el={animator.GetBoneTransform(HumanBodyBones.RightHand).position}");
                        Vector3 hips = animator.GetBoneTransform(HumanBodyBones.Hips).position;
                        Vector3 head = animator.GetBoneTransform(HumanBodyBones.Head).position;
                        string at = $"{name} / {Path.GetFileNameWithoutExtension(model)} t={t:0.00}";
                        Assert.That(hips.y, Is.InRange(0.85f * k, 1.25f * k), at + ": kalça yüksekliği " + hips);
                        Assert.That(Mathf.Abs(hips.x) + Mathf.Abs(hips.z), Is.LessThan(0.15f), at + ": kalça kaymış " + hips);
                        Assert.That(head.y - hips.y, Is.InRange(0.45f, 0.75f), at + ": baş kalçanın üstünde değil");
                        foreach (HumanBodyBones hb in new[] { HumanBodyBones.LeftHand, HumanBodyBones.RightHand })
                        {
                            Vector3 h = animator.GetBoneTransform(hb).position;
                            Assert.That(h.y, Is.InRange(0.65f * k, 1.75f * k), at + ": " + hb + " " + h);
                            Assert.That(Mathf.Abs(h.x), Is.LessThan(0.6f), at + ": " + hb + " " + h);
                        }
                    }
                    if (name == TeacherNames.Greet)
                    {
                        // el göğüste: klip gerçekten uygulanıyor (bağlama pozunda eller kalça hizasında)
                        SamplePose(animator, mclip, 1.0f);
                        Vector3 rh = animator.GetBoneTransform(HumanBodyBones.RightHand).position;
                        Assert.That(rh.y, Is.GreaterThan(1.15f * k), "greet: sağ el göğse kalkmadı " + rh);
                        Assert.That(Mathf.Abs(rh.x), Is.LessThan(0.2f), "greet: sağ el göğüs önünde değil " + rh);
                    }
                }
                finally
                {
                    StopSampling();
                    Object.DestroyImmediate(go);
                }
            }
        }

        /// <summary>Kadraj hesabı framing.py ile aynı (telefon: genişlik bağlayıcı).</summary>
        [Test]
        public void Framing_MatchesBlenderDefinition()
        {
            TeacherFraming.Region(1f / 1.85f, TeacherFraming.DefaultTop, TeacherFraming.DefaultBottom,
                TeacherFraming.DefaultHalfWidth, out float z0, out float z1, out float hw);
            Assert.AreEqual(0.841f, z0, 0.002f);
            Assert.AreEqual(1.84f, z1, 1e-4f);
            Assert.AreEqual(0.27f, hw, 1e-4f);
            TeacherFraming.Solve(3f / 4f, 1.55f, 27f, 1.84f, 0.98f, 0.27f, out Vector3 pos, out Vector3 target);
            Assert.AreEqual(1.791f, pos.z, 0.002f);
            Assert.AreEqual(1.41f, target.y, 0.002f);
        }

        /// <summary>
        /// Faz 5c: kadraj öğretmenin boyuna göre ölçeklenir (bağlama pozundaki baş kemiği / erkeğinki). Erkekte oran
        /// tam 1 (kadraj değişmez), kadında (~1,64 m) daha küçük; oran poza bağlı değildir.
        /// </summary>
        [Test]
        public void Framing_ScalesToTeacherHeight()
        {
            float male = 0f, female = 0f;
            foreach (string model in new[] { TeacherAnimationSetup.MaleModelPath, TeacherAnimationSetup.FemaleModelPath })
            {
                var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(model));
                try
                {
                    var animator = go.GetComponent<Animator>();
                    float k = TeacherFraming.TeacherScale(go.transform, animator);
                    SamplePose(animator, TeacherAnimationSetup.LoadClip(TeacherNames.PointBoard, model), 1.0f);
                    Assert.AreEqual(k, TeacherFraming.TeacherScale(go.transform, animator), 1e-5f, model + ": ölçek poza bağlı");
                    Log($"[Kadraj] {Path.GetFileNameWithoutExtension(model)} boy ölçeği {k:0.000}");
                    if (model == TeacherAnimationSetup.MaleModelPath)
                    {
                        male = k;
                    }
                    else
                    {
                        female = k;
                    }
                }
                finally
                {
                    StopSampling();
                    Object.DestroyImmediate(go);
                }
            }
            Assert.AreEqual(1f, male, 0f, "erkek kadrajı değişmemeli");
            Assert.That(female, Is.InRange(0.9f, 0.97f), "kadın boy ölçeği");
        }

        /// <summary>
        /// Faz 5c: Unity'nin kendi pozunda (Humanoid, idle_breathe 0. kare) başın tepesi (başörtüsü/saç dahil)
        /// telefon ve tablet penceresinde, üst kenarın altında kalır. Run 48962850032'de kadının .meta iskeleti eski
        /// 1,80 m'lik modelden kaldığı için Unity gövdeyi uzatıyor, kadraj ise yeni boya (0,94) göre kurulduğundan
        /// başın üstü kesiliyordu.
        /// </summary>
        [Test]
        public void Framing_HeadTopInsideWindow()
        {
            var fails = new List<string>();
            foreach (string model in new[] { TeacherAnimationSetup.MaleModelPath, TeacherAnimationSetup.FemaleModelPath })
            {
                var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(model));
                var camGo = new GameObject("FramingTestCamera");
                try
                {
                    var animator = go.GetComponent<Animator>();
                    animator.runtimeAnimatorController = null;
                    SamplePose(animator, TeacherAnimationSetup.LoadClip(TeacherNames.IdleBreathe, model), 0f);
                    float topY = float.MinValue;
                    Vector3 topP = Vector3.zero;
                    foreach (SkinnedMeshRenderer smr in go.GetComponentsInChildren<SkinnedMeshRenderer>())
                    {
                        if (!(smr.name.StartsWith("Head") || smr.name.StartsWith("Hair")))
                        {
                            continue;
                        }
                        var baked = new Mesh();
                        smr.BakeMesh(baked, true);
                        Matrix4x4 m = Matrix4x4.TRS(smr.transform.position, smr.transform.rotation, Vector3.one);
                        foreach (Vector3 v in baked.vertices)
                        {
                            Vector3 w = m.MultiplyPoint3x4(v);
                            if (w.y > topY)
                            {
                                topY = w.y;
                                topP = w;
                            }
                        }
                        Object.DestroyImmediate(baked);
                    }
                    var cam = camGo.AddComponent<Camera>();
                    var framing = camGo.AddComponent<TeacherFraming>();
                    framing.Teacher = go.transform;
                    string who = Path.GetFileNameWithoutExtension(model);
                    foreach ((string name, float aspect) in new[] { ("telefon", 1f / 1.85f), ("tablet", 3f / 4f) })
                    {
                        cam.aspect = aspect;
                        framing.ApplyForAspect(aspect);
                        Vector3 vp = cam.WorldToViewportPoint(topP);
                        Log($"[Kadraj] {who} {name}: baş tepesi y={topY:0.000} m, pencerede {vp.y:0.000} (üst kenar 1)");
                        if (vp.y > 0.99f)
                        {
                            fails.Add($"{who} {name}: baş tepesi pencerenin {(vp.y - 1f) * 100f:0.0}% dışında");
                        }
                    }
                }
                finally
                {
                    StopSampling();
                    Object.DestroyImmediate(camGo);
                    Object.DestroyImmediate(go);
                }
            }
            Assert.IsEmpty(fails, string.Join("; ", fails));
        }

        // ------------------------------------------------------------------ CI ekran görüntüsü

        private static readonly (string clip, float time)[] Poses =
        {
            (TeacherNames.IdleBreathe, 0f),
            (TeacherNames.Greet, 1.0f),
            (TeacherNames.PointBoard, 1.1f),
            (TeacherNames.Explain, 1.3f),
        };

        internal static string OutDir(string sub)
        {
            string dir = Path.Combine(Directory.GetCurrentDirectory(), "artifacts", sub);
            Directory.CreateDirectory(dir);
            return dir;
        }

        [Test]
        public void Render_DemoScreenshots()
        {
            ProjectSetup.EnsureUrp(); // HDR, yumuşak gölge, son işlem verisi (Android derlemesindeki gibi)
            CopyGeneratedAssets();

            bool async = ShaderUtil.allowAsyncCompilation;
            ShaderUtil.allowAsyncCompilation = false; // yer tutucu (camgöbeği) gölgelendirici olmasın
            TeacherStudioLook look = null;
            try
            {
                Scene scene = EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single);
                Camera cam = Object.FindFirstObjectByType<Camera>();
                Assert.IsNotNull(cam);
                var framing = cam.GetComponent<TeacherFraming>();
                Log($"[Render] cihaz={SystemInfo.graphicsDeviceType} {SystemInfo.graphicsDeviceName}, " +
                    $"boru hattı={(GraphicsSettings.currentRenderPipeline != null ? GraphicsSettings.currentRenderPipeline.name : "yok")}");
                int written = 0;
                bool anyDetail = false;
                foreach (string model in new[] { TeacherAnimationSetup.MaleModelPath, TeacherAnimationSetup.FemaleModelPath })
                {
                    StopSampling(); // önceki modelin örneklemesi kapansın
                    GameObject go = TeacherAnimationSetup.SwapDemoModel(scene, model);
                    // Stüdyo görünümü (ortam ışığı, yansıma, tonemapping) oyundaki gibi; yüz dinlenme ifadesinde
                    look = cam.GetComponent<TeacherStudioLook>();
                    if (look != null && !look.Applied)
                    {
                        look.Apply();
                        Log("[Render] stüdyo görünümü uygulandı");
                    }
                    var face = go.GetComponentInParent<FaceMoodController>();
                    var gaze = go.GetComponentInParent<GazeController>();
                    var animator = go.GetComponent<Animator>();
                    animator.runtimeAnimatorController = null; // sahne kaydedilmez; idle durumu pozu ezmesin
                    foreach (SkinnedMeshRenderer smr in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                    {
                        smr.updateWhenOffscreen = true; // örneklenen pozda sınır kutusu güncel kalsın
                    }
                    string who = Path.GetFileNameWithoutExtension(model).Replace("_LOD0", "");
                    foreach ((string clipName, float t) in Poses)
                    {
                        string how = SamplePose(animator, TeacherAnimationSetup.LoadClip(clipName, model), t);
                        if (face != null)
                        {
                            face.ApplyNow(FaceMood.MoodForGesture(clipName));
                        }
                        Log($"[Render] {who} {clipName}: örnekleme={how}");
                        foreach ((string device, int w, int h) in new[] { ("telefon", 370, 684), ("tablet", 600, 800) })
                        {
                            if (framing != null)
                            {
                                framing.ApplyForAspect((float)w / h);
                            }
                            if (gaze != null)
                            {
                                // Faz 4c: baş ve gözler bu kameraya (öğrenciye); poz her kadraj için yeniden örneklenir
                                SamplePose(animator, TeacherAnimationSetup.LoadClip(clipName, model), t);
                                gaze.SettleNow(TeacherNames.IsLoopingClip(clipName) ? null : clipName);
                            }
                            if (written == 0)
                            {
                                LogDiagnostics(cam, go);
                            }
                            List<GameObject> baked = BakeSkinning(go);
                            Texture2D tex;
                            try
                            {
                                tex = RenderCamera(cam, w, h);
                            }
                            finally
                            {
                                UnbakeSkinning(go, baked);
                            }
                            bool detail = HasDetail(tex);
                            anyDetail |= detail;
                            string name = $"{who}_{clipName}_{device}";
                            File.WriteAllBytes(Path.Combine(OutDir("renders"), name + ".png"), tex.EncodeToPNG());
                            if (detail)
                            {
                                DumpToLog("renders/" + name + ".jpg", tex.EncodeToJPG(90));
                            }
                            else
                            {
                                Color32 c = tex.GetPixel(w / 2, h / 2);
                                Log($"[Render] {name}: tek renk ({c.r},{c.g},{c.b})");
                            }
                            Object.DestroyImmediate(tex);
                            written++;
                        }
                    }
                    SamplePose(animator, TeacherAnimationSetup.LoadClip(TeacherNames.IdleBreathe, model), 0f);
                    if (face != null)
                    {
                        face.ApplyNow(FaceMood.Mood.Rest);
                    }
                    if (model == TeacherAnimationSetup.MaleModelPath)
                    {
                        anyDetail |= RenderPhoneDemo(cam, go, framing);
                    }
                    // Faz 4e: her yakın plan aynı pozla bir de Android'deki ASTC dokularla çizilir (önce / sonra)
                    anyDetail |= RenderFaceShots(cam, go, who, astc: true);
                }
                AstcPreview.ClearCache();
                Assert.Greater(written, 0);
                if (!anyDetail)
                {
                    // Bazı CI makinelerinde yazılım GL'i URP çizimini boş döndürür: test başarısız sayılmasın.
                    Assert.Ignore("Görüntüler tek renk: bu makinede GPU çizimi yok olabilir.");
                }
            }
            finally
            {
                StopSampling();
                if (look != null && look.Applied)
                {
                    look.Revert();
                }
                ShaderUtil.allowAsyncCompilation = async;
                EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single); // kaydetmeden geri al
            }
        }

        /// <summary>
        /// Telefon demosunun ekranı (docs/previews/faz3/telefon_demo.jpg): arayüz telefondaki kodla kurulur
        /// (TeacherPhoneDemo.BuildPreview), öğretmen penceresi öğretmen kamerasıyla ayrıca çizilip yerine konur
        /// (cihazda kamera görüntü alanı aynı dikdörtgendir). 1080x2340 telefonun yarı çözünürlüğü, üstte 40 px
        /// durum çubuğu payı.
        /// </summary>
        private static bool RenderPhoneDemo(Camera cam, GameObject go, TeacherFraming framing)
        {
            var demo = Object.FindFirstObjectByType<TeacherPhoneDemo>();
            Assert.IsNotNull(demo, "demo sahnesinde TeacherPhoneDemo yok");
            const int w = 540, h = 1170;
            var screen = new Vector2Int(w, h);
            var safe = new Rect(0f, 0f, w, h - 40f);
            var uiGo = new GameObject("Preview UI Camera");
            uiGo.transform.position = new Vector3(0f, 500f, 0f); // sahneden uzak
            var uiCam = uiGo.AddComponent<Camera>();
            uiCam.clearFlags = CameraClearFlags.SolidColor;
            uiCam.backgroundColor = new Color(0.93f, 0.93f, 0.92f); // telefondaki arka plan kamerası
            uiCam.cullingMask = 1 << 5;
            uiCam.nearClipPlane = 0.1f;
            uiCam.farClipPlane = 10f;
            var rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32) { antiAliasing = 1 };
            rt.Create();
            GameObject canvas = null;
            RenderTexture prevActive = RenderTexture.active;
            try
            {
                uiCam.targetTexture = rt;
                canvas = demo.BuildPreview(uiCam, screen, safe);
                Canvas.ForceUpdateCanvases();
                UnityEngine.UI.LayoutRebuilder.ForceRebuildLayoutImmediate((RectTransform)canvas.transform);
                Canvas.ForceUpdateCanvases();
                var request = new RenderPipeline.StandardRequest { destination = rt };
                if (RenderPipeline.SupportsRenderRequest(uiCam, request))
                {
                    RenderPipeline.SubmitRenderRequest(uiCam, request);
                }
                else
                {
                    uiCam.Render();
                }
                RenderTexture.active = rt;
                var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
                tex.ReadPixels(new Rect(0, 0, w, h), 0, 0);

                Rect win = demo.WindowRect;
                int ww = Mathf.RoundToInt(win.width), wh = Mathf.RoundToInt(win.height);
                if (framing != null)
                {
                    framing.ApplyForAspect((float)ww / wh);
                }
                List<GameObject> baked = BakeSkinning(go);
                Texture2D teacher;
                try
                {
                    teacher = RenderCamera(cam, ww, wh);
                }
                finally
                {
                    UnbakeSkinning(go, baked);
                }
                tex.SetPixels(Mathf.RoundToInt(win.x), Mathf.RoundToInt(win.y), ww, wh, teacher.GetPixels());
                tex.Apply();
                Object.DestroyImmediate(teacher);

                var ids = demo.ButtonIds.ToList();
                Log($"[Render] telefon demosu: pencere={win} düğmeler={ids.Count}: {string.Join(", ", ids)}");
                Assert.AreEqual(6 + TeacherNames.AllClips.Length, ids.Count, "düğme sayısı");
                bool detail = HasDetail(tex);
                File.WriteAllBytes(Path.Combine(OutDir("renders"), "telefon_demo.png"), tex.EncodeToPNG());
                if (detail)
                {
                    DumpToLog("renders/telefon_demo.jpg", tex.EncodeToJPG(90));
                }
                Object.DestroyImmediate(tex);
                return detail;
            }
            finally
            {
                RenderTexture.active = prevActive;
                uiCam.targetTexture = null;
                if (canvas != null)
                {
                    Object.DestroyImmediate(canvas);
                }
                Object.DestroyImmediate(uiGo);
                rt.Release();
                Object.DestroyImmediate(rt);
            }
        }

        /// <summary>
        /// Blender önizlemesiyle (Tools/blender/previews.py, docs/previews/final/*_face.jpg) aynı yakın plan:
        /// hedef göz ortasının 3,5 cm altı, 0,62 m uzaklık, göz hizasının 1 cm altından, 85 mm (36 mm sensör),
        /// 400x450; önden ve 35° yarım profil. docs/previews/faz3/compare_*.jpg bunlardan oluşturulur.
        /// </summary>
        private static bool RenderFaceShots(Camera cam, GameObject go, string who, bool astc = false)
        {
            var animator = go.GetComponent<Animator>();
            Transform le = animator.GetBoneTransform(HumanBodyBones.LeftEye);
            Transform re = animator.GetBoneTransform(HumanBodyBones.RightEye);
            if (le == null || re == null)
            {
                Log($"[Render] {who}: göz kemikleri yok, yakın plan atlandı");
                return false;
            }
            Vector3 eye = 0.5f * (le.position + re.position);
            var target = new Vector3(eye.x, eye.y - 0.035f, eye.z);
            // Faz 4d: dinlenme gülümsemesi iki yanda eşit olmalı; çene Animator'dan saparsa ağız yana kayar
            (float sl, float sr) = SmileWeights(go);
            var faceCtl = go.GetComponentInParent<FaceMoodController>();
            Log($"[Gülümseme] {who} yakın plan: mouthSmileLeft={sl:F1} mouthSmileRight={sr:F1} " +
                $"asimetri={100f * SmileAsymmetry(sl, sr):F1}% çene sapması (kilitten önce)=" +
                $"{(faceCtl != null ? faceCtl.JawDeviationDegrees : -1f):F2}°");
            Assert.LessOrEqual(SmileAsymmetry(sl, sr), 0.1f, who + ": dinlenme gülümsemesi asimetrik");
            const int w = 400, h = 450;
            float fov = 2f * Mathf.Atan(18f / 85f) * Mathf.Rad2Deg; // dikey (yükseklik büyük kenar)
            Vector3 p0 = cam.transform.position;
            Quaternion r0 = cam.transform.rotation;
            float f0 = cam.fieldOfView;
            bool detail = false;
            try
            {
                foreach ((string view, float yaw) in new[] { ("front", 0f), ("threequarter", 35f) })
                {
                    float a = yaw * Mathf.Deg2Rad;
                    // Blender: kamera karakterin soluna (Unity'de -X) döner; burun görüntüde sola bakar
                    var pos = new Vector3(target.x - 0.62f * Mathf.Sin(a), eye.y - 0.01f, target.z + 0.62f * Mathf.Cos(a));
                    cam.transform.SetPositionAndRotation(pos, Quaternion.LookRotation(target - pos, Vector3.up));
                    cam.fieldOfView = fov;
                    if (yaw == 0f)
                    {
                        // Faz 4d: uygulamadaki gibi öğretmen öğrenciye (ön kameraya) bakar; yarım profil aynı pozla
                        // (öğrenci önde, izleyici 35° yanda) çekilir
                        var gaze = go.GetComponentInParent<GazeController>();
                        if (gaze != null)
                        {
                            var so = new SerializedObject(gaze);
                            SerializedProperty sp = so.FindProperty("studentCamera");
                            Object prev = sp != null ? sp.objectReferenceValue : null;
                            if (sp != null)
                            {
                                sp.objectReferenceValue = cam;
                                so.ApplyModifiedPropertiesWithoutUndo();
                            }
                            gaze.SettleNow(null);
                            if (sp != null)
                            {
                                sp.objectReferenceValue = prev;
                                so.ApplyModifiedPropertiesWithoutUndo();
                            }
                        }
                    }
                    LogHeadPose(go, who + " " + view, cam.transform.position);
                    List<GameObject> baked = BakeSkinning(go);
                    var shots = new List<(string suffix, Texture2D tex)>();
                    try
                    {
                        shots.Add(("", RenderCamera(cam, w, h)));
                        if (astc)
                        {
                            // aynı kare, aynı poz: yalnız dokular ASTC gidiş-dönüş kopyaları
                            var renderers = new List<Renderer>();
                            foreach (GameObject b in baked)
                            {
                                renderers.Add(b.GetComponent<Renderer>());
                            }
                            using (AstcPreview preview = AstcPreview.Swap(renderers))
                            {
                                Log($"[ASTC] {who} {view}: {preview.Replaced} doku ASTC gidiş-dönüş kopyasıyla değiştirildi");
                                if (preview.Replaced > 0)
                                {
                                    shots.Add(("_astc", RenderCamera(cam, w, h)));
                                }
                            }
                        }
                    }
                    finally
                    {
                        UnbakeSkinning(go, baked);
                    }
                    foreach ((string suffix, Texture2D tex) in shots)
                    {
                        bool d = HasDetail(tex);
                        detail |= d;
                        string name = $"{who}_face_{view}{suffix}";
                        File.WriteAllBytes(Path.Combine(OutDir("renders"), name + ".png"), tex.EncodeToPNG());
                        if (d)
                        {
                            DumpToLog("renders/" + name + ".jpg", tex.EncodeToJPG(92));
                        }
                        Object.DestroyImmediate(tex);
                    }
                }
            }
            finally
            {
                cam.transform.SetPositionAndRotation(p0, r0);
                cam.fieldOfView = f0;
            }
            return detail;
        }

        /// <summary>Başın bağlama pozuna göre yuvarlanması (roll) ve kameraya göre sapması (derece) günlüğe.</summary>
        private static void LogHeadPose(GameObject go, string tag, Vector3 camPos)
        {
            var animator = go.GetComponent<Animator>();
            Transform head = animator != null ? animator.GetBoneTransform(HumanBodyBones.Head) : null;
            Transform root = go.transform;
            if (head == null || !FaceMoodController.TryBindRotation(root, head, out Quaternion bind))
            {
                return;
            }
            Quaternion rel = head.rotation * Quaternion.Inverse(bind);
            Vector3 right = rel * root.right;
            Vector3 fwd = rel * root.forward;
            float roll = Mathf.Asin(Mathf.Clamp(Vector3.Dot(right, Vector3.up), -1f, 1f)) * Mathf.Rad2Deg;
            Vector3 toCam = camPos - head.position;
            float yaw = Vector3.SignedAngle(Vector3.ProjectOnPlane(fwd, Vector3.up), Vector3.ProjectOnPlane(toCam, Vector3.up),
                Vector3.up);
            float pitch = Mathf.Asin(Mathf.Clamp(Vector3.Dot(fwd.normalized, Vector3.up), -1f, 1f)) * Mathf.Rad2Deg;
            Log($"[BaşPozu] {tag}: yuvarlanma {roll:F1}°, kameraya göre sapma {yaw:F1}°, eğim {pitch:F1}°");
        }

        /// <summary>Yüz ağındaki mouthSmileLeft/Right ağırlıkları (0..100); yoksa (-1, -1).</summary>
        internal static (float left, float right) SmileWeights(GameObject go)
        {
            foreach (SkinnedMeshRenderer smr in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                Mesh m = smr.sharedMesh;
                if (m == null)
                {
                    continue;
                }
                int l = m.GetBlendShapeIndex(TeacherNames.MouthSmileLeft);
                int r = m.GetBlendShapeIndex(TeacherNames.MouthSmileRight);
                if (l >= 0 && r >= 0 && smr.gameObject.activeInHierarchy)
                {
                    return (smr.GetBlendShapeWeight(l), smr.GetBlendShapeWeight(r));
                }
            }
            return (-1f, -1f);
        }

        /// <summary>Sol/sağ gülümseme farkının büyüğe oranı (0 = simetrik).</summary>
        internal static float SmileAsymmetry(float l, float r) =>
            Mathf.Max(l, r) < 0.5f ? 0f : Mathf.Abs(l - r) / Mathf.Max(l, r);

        internal static void Log(string msg)
        {
            Debug.LogFormat(LogType.Log, LogOption.NoStacktrace, null, "{0}", msg);
        }

        /// <summary>
        /// Dosyayı CI günlüğüne base64 parçalar olarak yazar ("@@B64 yol parça/toplam veri"): artefakt indirilemeyen
        /// ortamlarda günlükten geri kurulur (Tools/ci/extract_log_files.py).
        /// </summary>
        private static void DumpToLog(string path, byte[] data)
        {
            const int chunk = 3000;
            string b64 = System.Convert.ToBase64String(data);
            int n = (b64.Length + chunk - 1) / chunk;
            for (int i = 0; i < n; i++)
            {
                Log($"@@B64 {path} {i + 1}/{n} {b64.Substring(i * chunk, System.Math.Min(chunk, b64.Length - i * chunk))}");
            }
        }

        private static void LogDiagnostics(Camera cam, GameObject model)
        {
            Transform ct = cam.transform;
            var urp = GraphicsSettings.currentRenderPipeline as UnityEngine.Rendering.Universal.UniversalRenderPipelineAsset;
            var camData = cam.GetComponent<UnityEngine.Rendering.Universal.UniversalAdditionalCameraData>();
            Log($"[Render] HDR={(urp != null && urp.supportsHDR)} son işlem={(camData != null && camData.renderPostProcessing)} " +
                $"ortam={RenderSettings.ambientMode} yansıma={RenderSettings.defaultReflectionMode} güneş={(RenderSettings.sun != null ? RenderSettings.sun.name : "yok")} " +
                $"renk uzayı={QualitySettings.activeColorSpace}");
            Log($"[Render] kamera konum={ct.position} yön={ct.forward} fov={cam.fieldOfView} yakın={cam.nearClipPlane} " +
                $"uzak={cam.farClipPlane} maske={cam.cullingMask} temizle={cam.clearFlags}");
            foreach (Renderer r in model.GetComponentsInChildren<Renderer>(true))
            {
                string mats = string.Join(",", r.sharedMaterials.Select(m =>
                    m == null ? "null" : m.name + ":" + (m.shader != null ? m.shader.name + (m.shader.isSupported ? "" : "(desteklenmiyor)") : "?")));
                Log($"[Render] {r.name} etkin={r.enabled && r.gameObject.activeInHierarchy} katman={r.gameObject.layer} " +
                    $"sınır={r.bounds.center}±{r.bounds.extents} malzeme={mats}");
            }
        }

        /// <summary>
        /// Humanoid klibi düzenleme modunda bir zamanda örnekler: AnimationMode (düzenleme modunda Playables'ın
        /// Animator çıkışı pozu yazmıyor; CI'da doğrulandı), poz değişmezse Playables ve SampleAnimation.
        /// AnimationMode açık kalır; StopSampling kapatır ve değerleri geri alır. Animator'da controller olmamalı
        /// (yoksa controller'ın idle durumu pozun üstüne yazar).
        /// </summary>
        internal static string SamplePose(Animator animator, AnimationClip clip, float time)
        {
            Transform hand = animator.GetBoneTransform(HumanBodyBones.RightHand);
            Transform head = animator.GetBoneTransform(HumanBodyBones.Head);
            Vector3 h0 = hand.position;
            Quaternion q0 = head.rotation;
            bool Moved() => (hand.position - h0).sqrMagnitude > 1e-6f || Quaternion.Angle(head.rotation, q0) > 0.05f;

            if (!AnimationMode.InAnimationMode())
            {
                AnimationMode.StartAnimationMode();
            }
            AnimationMode.BeginSampling();
            AnimationMode.SampleAnimationClip(animator.gameObject, clip, time);
            AnimationMode.EndSampling();
            if (Moved())
            {
                return "animationmode";
            }

            PlayableGraph graph = PlayableGraph.Create("TeacherPose");
            try
            {
                var output = AnimationPlayableOutput.Create(graph, "pose", animator);
                var playable = AnimationClipPlayable.Create(graph, clip);
                playable.SetApplyFootIK(false);
                playable.SetTime(time);
                playable.SetTime(time);
                output.SetSourcePlayable(playable);
                graph.Evaluate();
            }
            finally
            {
                graph.Destroy();
            }
            if (Moved())
            {
                return "playables";
            }
            clip.SampleAnimation(animator.gameObject, time);
            return Moved() ? "sampleanimation" : "değişmedi";
        }

        /// <summary>
        /// Düzenleme modunda AnimationMode ile örneklenen pozda bazı SkinnedMeshRenderer'lar eski deriyle çiziliyor
        /// (CI'da: kollar idle'da, yalnız baş ağı dönük). Çizimden önce her deri CPU'da pişirilir (BakeMesh) ve geçici
        /// MeshRenderer ile çizilir; asıl renderer'lar kapatılır.
        /// </summary>
        internal static List<GameObject> BakeSkinning(GameObject model)
        {
            var temps = new List<GameObject>();
            ArmHelperBones.ApplyTo(model); // kol yardımcı kemikleri (çalışırken LateUpdate'te)
            foreach (SkinnedMeshRenderer smr in model.GetComponentsInChildren<SkinnedMeshRenderer>())
            {
                if (!smr.enabled)
                {
                    continue;
                }
                var mesh = new Mesh { name = smr.name + "_baked" };
                smr.BakeMesh(mesh, true);
                var t = new GameObject(smr.name + "_baked") { hideFlags = HideFlags.DontSave };
                t.transform.SetPositionAndRotation(smr.transform.position, smr.transform.rotation);
                t.AddComponent<MeshFilter>().sharedMesh = mesh;
                t.AddComponent<MeshRenderer>().sharedMaterials = smr.sharedMaterials;
                smr.enabled = false;
                Disabled.Add(smr);
                temps.Add(t);
            }
            return temps;
        }

        internal static void UnbakeSkinning(GameObject model, List<GameObject> temps)
        {
            foreach (GameObject t in temps)
            {
                Object.DestroyImmediate(t.GetComponent<MeshFilter>().sharedMesh);
                Object.DestroyImmediate(t);
            }
            foreach (SkinnedMeshRenderer smr in Disabled)
            {
                if (smr != null)
                {
                    smr.enabled = true;
                }
            }
            Disabled.Clear();
        }

        private static readonly List<SkinnedMeshRenderer> Disabled = new List<SkinnedMeshRenderer>();

        internal static void StopSampling()
        {
            if (AnimationMode.InAnimationMode())
            {
                AnimationMode.StopAnimationMode();
            }
        }

        internal static Texture2D RenderCamera(Camera cam, int w, int h)
        {
            // MSAA'sız hedef: bazı GL sürücülerinde ReadPixels çözülmemiş MSAA dokusundan boş okur.
            var rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32) { antiAliasing = 1 };
            rt.Create();
            RenderTexture prevTarget = cam.targetTexture;
            RenderTexture prevActive = RenderTexture.active;
            try
            {
                cam.aspect = (float)w / h;
                var request = new RenderPipeline.StandardRequest { destination = rt };
                if (RenderPipeline.SupportsRenderRequest(cam, request))
                {
                    RenderPipeline.SubmitRenderRequest(cam, request);
                    RenderPipeline.SubmitRenderRequest(cam, request); // ilk karede ışık önbellekleri boş olabilir
                }
                else
                {
                    cam.targetTexture = rt;
                    cam.Render();
                    cam.Render();
                }
                RenderTexture.active = rt;
                var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
                tex.ReadPixels(new Rect(0, 0, w, h), 0, 0);
                tex.Apply();
                return tex;
            }
            finally
            {
                cam.targetTexture = prevTarget;
                cam.ResetAspect();
                RenderTexture.active = prevActive;
                rt.Release();
                Object.DestroyImmediate(rt);
            }
        }

        internal static bool HasDetail(Texture2D tex)
        {
            Color32[] px = tex.GetPixels32();
            Color32 first = px[0];
            int differ = px.Count(p => System.Math.Abs(p.r - first.r) + System.Math.Abs(p.g - first.g) +
                                       System.Math.Abs(p.b - first.b) > 30);
            return differ > px.Length / 20;
        }

        /// <summary>Kurulumun ürettiği controller/maske/sahne: CI'da artefakt olarak indirilip depoya eklenir.</summary>
        private static void CopyGeneratedAssets()
        {
            string root = Directory.GetCurrentDirectory();
            foreach (string asset in TeacherAnimationSetup.GeneratedAssets())
            {
                foreach (string f in new[] { asset, asset + ".meta" })
                {
                    string src = Path.Combine(root, f);
                    if (!File.Exists(src))
                    {
                        continue;
                    }
                    string dst = Path.Combine(OutDir("generated"), f);
                    Directory.CreateDirectory(Path.GetDirectoryName(dst));
                    File.Copy(src, dst, true);
                    DumpToLog("generated/" + f, File.ReadAllBytes(src));
                }
            }
        }
    }
}
