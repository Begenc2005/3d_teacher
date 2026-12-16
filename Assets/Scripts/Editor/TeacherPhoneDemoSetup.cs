using System.Linq;
using UmmanMekdep.Teacher.Demo;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace UmmanMekdep.Teacher.Editor
{
    /// <summary>
    /// TeacherDemo sahnesine telefon demosunu (TeacherPhoneDemo) ekler ve referanslarını bağlar: iki öğretmenin
    /// LOD0/LOD1 modelleri, Animator Controller, öğretmen kamerası ve başlangıç öğretmeni. APK bu sahneyle açılır.
    /// </summary>
    public static class TeacherPhoneDemoSetup
    {
        public const string ObjectName = "Phone Demo";

        public static string ModelPath(string character, int lod) =>
            $"Assets/Characters/{character}/{character}_LOD{lod}.fbx";

        /// <summary>Açık sahnede telefon demosunu kurar; değiştiyse true.</summary>
        public static bool Configure(Scene scene, GameObject teacher, Camera cam, AnimatorController controller)
        {
            bool changed = false;
            GameObject go = scene.GetRootGameObjects().FirstOrDefault(g => g.name == ObjectName);
            if (go == null)
            {
                go = new GameObject(ObjectName);
                SceneManager.MoveGameObjectToScene(go, scene);
                changed = true;
            }
            var demo = go.GetComponent<TeacherPhoneDemo>();
            if (demo == null)
            {
                demo = go.AddComponent<TeacherPhoneDemo>();
                changed = true;
            }

            changed |= Assign(ref demo.maleLod0, Load(ModelPath("TeacherMale", 0)));
            changed |= Assign(ref demo.maleLod1, Load(ModelPath("TeacherMale", 1)));
            changed |= Assign(ref demo.femaleLod0, Load(ModelPath("TeacherFemale", 0)));
            changed |= Assign(ref demo.femaleLod1, Load(ModelPath("TeacherFemale", 1)));
            if (controller != null && demo.controller != controller)
            {
                demo.controller = controller;
                changed = true;
            }
            if (cam != null && demo.teacherCamera != cam)
            {
                demo.teacherCamera = cam;
                changed = true;
            }
            if (teacher != null && demo.initialTeacher != teacher)
            {
                demo.initialTeacher = teacher;
                changed = true;
            }
            // Faz 7b: açılışta yalnız kullanılan varyantlar, kademeli ısıtılır (WarmupAllShaders yok)
            ShaderVariantCollection svc = TeacherShaderVariants.Ensure(scene,
                new[] { demo.maleLod0, demo.maleLod1, demo.femaleLod0, demo.femaleLod1 });
            if (demo.shaderVariants != svc)
            {
                demo.shaderVariants = svc;
                changed = true;
            }
            if (changed)
            {
                EditorUtility.SetDirty(demo);
            }
            return changed;
        }

        private static GameObject Load(string path) => AssetDatabase.LoadAssetAtPath<GameObject>(path);

        private static bool Assign(ref GameObject field, GameObject value)
        {
            if (value == null || field == value)
            {
                return false;
            }
            field = value;
            return true;
        }
    }
}
