using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace UmmanMekdep.Teacher.Editor
{
    /// <summary>
    /// Jest klipleri (Assets/Animations/Teacher/&lt;klip&gt;.fbx, Tools/blender/anim) için Animator Controller'ı ve
    /// TeacherDemo sahnesindeki modeli kurar. GestureController'ın beklediği yapı:
    ///  - "Base Layer": varsayılan durum idle_breathe (döngü).
    ///  - "Gestures" (Override, üst gövde maskesi: bacaklar ve kök hariç): talk_1..3, listen, greet, point_board,
    ///    explain, think, nod, praise, encourage + boş "None" varsayılanı. Geçiş yok; GestureController CrossFade ile
    ///    geçer ve katman ağırlığını yönetir.
    /// Varsa dokunmaz (EnsureAll); RebuildController her şeyi baştan üretir.
    /// </summary>
    public static class TeacherAnimationSetup
    {
        public const string ClipsFolder = "Assets/Animations/Teacher";
        public const string ControllerPath = ClipsFolder + "/Teacher.controller";
        public const string MaskPath = ClipsFolder + "/TeacherUpperBody.mask";
        public const string EmptyState = "None";

        public const string MaleModelPath = "Assets/Characters/TeacherMale/TeacherMale_LOD0.fbx";
        public const string FemaleModelPath = "Assets/Characters/TeacherFemale/TeacherFemale_LOD0.fbx";

        public static string ClipPath(string clip) => ClipsFolder + "/" + clip + ".fbx";

        /// <summary>FBX içindeki klip (önizleme klipleri hariç).</summary>
        public static AnimationClip LoadClip(string clip)
        {
            return AssetDatabase.LoadAllAssetsAtPath(ClipPath(clip)).OfType<AnimationClip>()
                .FirstOrDefault(c => !c.name.StartsWith("__preview__"));
        }

        [MenuItem("Umman Mekdep/Jestler: Animator Controller ve Demo Sahnesi")]
        public static void EnsureAll()
        {
            EnsureController();
            EnsureDemoSceneModel();
            AssetDatabase.SaveAssets();
        }

        [MenuItem("Umman Mekdep/Jestler: Animator Controller'ı Yeniden Üret")]
        public static void RebuildController()
        {
            AssetDatabase.DeleteAsset(ControllerPath);
            AssetDatabase.DeleteAsset(MaskPath);
            EnsureController();
            AssetDatabase.SaveAssets();
        }

        /// <summary>Üst gövde maskesi: gövde, baş, kollar, parmaklar; kök ve bacaklar taban katmandan gelir.</summary>
        public static AvatarMask EnsureMask()
        {
            var mask = AssetDatabase.LoadAssetAtPath<AvatarMask>(MaskPath);
            if (mask != null)
            {
                return mask;
            }
            mask = new AvatarMask();
            for (var p = AvatarMaskBodyPart.Root; p < AvatarMaskBodyPart.LastBodyPart; p++)
            {
                bool lower = p == AvatarMaskBodyPart.Root || p == AvatarMaskBodyPart.LeftLeg ||
                             p == AvatarMaskBodyPart.RightLeg || p == AvatarMaskBodyPart.LeftFootIK ||
                             p == AvatarMaskBodyPart.RightFootIK;
                mask.SetHumanoidBodyPartActive(p, !lower);
            }
            AssetDatabase.CreateAsset(mask, MaskPath);
            return mask;
        }

        public static AnimatorController EnsureController()
        {
            var existing = AssetDatabase.LoadAssetAtPath<AnimatorController>(ControllerPath);
            if (existing != null)
            {
                return existing;
            }
            var missing = TeacherNames.AllClips.Where(c => LoadClip(c) == null).ToList();
            if (missing.Count > 0)
            {
                Debug.LogWarning("[TeacherAnimationSetup] Klipler eksik, controller kurulmadı: " + string.Join(", ", missing));
                return null;
            }

            AvatarMask mask = EnsureMask();
            AnimatorController ac = AnimatorController.CreateAnimatorControllerAtPath(ControllerPath);

            // Taban katman: idle_breathe
            AnimatorStateMachine baseSm = ac.layers[0].stateMachine;
            AnimatorState idle = baseSm.AddState(TeacherNames.IdleBreathe, new Vector3(300, 0, 0));
            idle.motion = LoadClip(TeacherNames.IdleBreathe);
            idle.writeDefaultValues = true;
            baseSm.defaultState = idle;

            // Jest katmanı
            ac.AddLayer(TeacherNames.GestureLayer);
            AnimatorControllerLayer[] layers = ac.layers;
            AnimatorControllerLayer g = layers[1];
            g.blendingMode = AnimatorLayerBlendingMode.Override;
            g.avatarMask = mask;
            g.defaultWeight = 0f; // GestureController açar/kapatır
            g.iKPass = false;
            AnimatorStateMachine sm = g.stateMachine;
            AnimatorState none = sm.AddState(EmptyState, new Vector3(300, -80, 0));
            none.writeDefaultValues = true;
            sm.defaultState = none;
            int i = 0;
            foreach (string clip in TeacherNames.AllClips)
            {
                if (clip == TeacherNames.IdleBreathe)
                {
                    continue;
                }
                AnimatorState s = sm.AddState(clip, new Vector3(300 + 220 * (i % 3), 40 + 70 * (i / 3), 0));
                s.motion = LoadClip(clip);
                s.writeDefaultValues = true;
                i++;
            }
            ac.layers = layers;
            EditorUtility.SetDirty(ac);
            AssetDatabase.SaveAssets();
            Debug.Log("[TeacherAnimationSetup] Animator Controller oluşturuldu: " + ControllerPath);
            return ac;
        }

        /// <summary>
        /// TeacherDemo sahnesi: "Teacher" altında erkek öğretmen modeli (Animator + controller), FaceMoodController,
        /// kamerada TeacherFraming. Model zaten varsa yalnız eksik bağlantıları tamamlar.
        /// </summary>
        public static void EnsureDemoSceneModel()
        {
            if (!File.Exists(ProjectSetup.DemoScenePath))
            {
                ProjectSetup.EnsureDemoScene();
            }
            Scene scene = EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single);
            if (ConfigureDemoScene(scene, MaleModelPath))
            {
                EditorSceneManager.MarkSceneDirty(scene);
                EditorSceneManager.SaveScene(scene);
                Debug.Log("[TeacherAnimationSetup] Demo sahnesi güncellendi: " + ProjectSetup.DemoScenePath);
            }
        }

        /// <summary>Açık sahneyi kurar; değişiklik olduysa true. modelPath: sahnede olması gereken öğretmen.</summary>
        public static bool ConfigureDemoScene(Scene scene, string modelPath)
        {
            bool changed = false;
            GameObject teacher = scene.GetRootGameObjects().FirstOrDefault(g => g.name == "Teacher");
            if (teacher == null)
            {
                Debug.LogWarning("[TeacherAnimationSetup] Sahnede 'Teacher' nesnesi yok.");
                return false;
            }

            string modelName = Path.GetFileNameWithoutExtension(modelPath);
            Transform model = teacher.transform.Cast<Transform>().FirstOrDefault(t => t.name == modelName);
            if (model == null)
            {
                foreach (Animator old in teacher.GetComponentsInChildren<Animator>(true))
                {
                    Object.DestroyImmediate(old.gameObject);
                }
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(modelPath);
                if (prefab == null)
                {
                    Debug.LogWarning("[TeacherAnimationSetup] Model bulunamadı: " + modelPath);
                    return false;
                }
                var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, scene);
                go.transform.SetParent(teacher.transform, false);
                go.transform.localPosition = Vector3.zero;
                go.transform.localRotation = Quaternion.identity;
                model = go.transform;
                changed = true;
            }

            var animator = model.GetComponent<Animator>();
            if (animator == null)
            {
                animator = model.gameObject.AddComponent<Animator>();
                changed = true;
            }
            AnimatorController ac = EnsureController();
            if (ac != null && animator.runtimeAnimatorController != ac)
            {
                animator.runtimeAnimatorController = ac;
                changed = true;
            }
            if (animator.applyRootMotion || animator.cullingMode != AnimatorCullingMode.AlwaysAnimate)
            {
                animator.applyRootMotion = false;
                animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                changed = true;
            }

            if (teacher.GetComponent<FaceMoodController>() == null)
            {
                teacher.AddComponent<FaceMoodController>();
                changed = true;
            }

            Camera cam = scene.GetRootGameObjects().SelectMany(g => g.GetComponentsInChildren<Camera>(true)).FirstOrDefault();
            if (cam != null)
            {
                var framing = cam.GetComponent<TeacherFraming>();
                if (framing == null)
                {
                    framing = cam.gameObject.AddComponent<TeacherFraming>();
                    changed = true;
                }
                if (framing.Teacher != teacher.transform)
                {
                    framing.Teacher = teacher.transform;
                    changed = true;
                }
                framing.Apply();
            }
            changed |= TeacherClassroomSetup.Configure(scene, teacher); // Faz 7: gerçek tahta
            changed |= TeacherLook.ConfigureScene(scene);
            changed |= TeacherPhoneDemoSetup.Configure(scene, teacher, cam, ac);
            return changed;
        }

        /// <summary>Açık sahnedeki öğretmen modelini değiştirir (ör. ekran görüntüsü için kadın öğretmen).</summary>
        public static GameObject SwapDemoModel(Scene scene, string modelPath)
        {
            GameObject teacher = scene.GetRootGameObjects().First(g => g.name == "Teacher");
            foreach (Animator old in teacher.GetComponentsInChildren<Animator>(true))
            {
                Object.DestroyImmediate(old.gameObject);
            }
            ConfigureDemoScene(scene, modelPath);
            return teacher.GetComponentInChildren<Animator>(true).gameObject;
        }

        /// <summary>Kurulumun ürettiği dosyalar (CI bunları artefakt olarak yükler).</summary>
        public static IEnumerable<string> GeneratedAssets()
        {
            yield return ControllerPath;
            yield return MaskPath;
            yield return ProjectSetup.DemoScenePath;
            yield return ProjectSetup.UrpAssetPath;
            yield return ProjectSetup.UrpRendererPath;
            foreach (string guid in AssetDatabase.FindAssets("t:Material", new[] { "Assets/Characters" }))
            {
                yield return AssetDatabase.GUIDToAssetPath(guid);
            }
        }
    }
}
