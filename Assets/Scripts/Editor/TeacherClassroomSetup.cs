using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace UmmanMekdep.Teacher.Editor
{
    /// <summary>
    /// Faz 7: demo sahnesine sınıfı (gerçek 3D tahta, öğretmen masası, zemin, arka duvar) kurar. Tahta öğretmenin sağında, hafif
    /// arkasındadır (TeacherBoard ölçüleri; point_board klibi bu noktaya göre pişirilmiştir). Malzemeler
    /// Assets/Settings/Classroom altında URP Lit varlıklarıdır (mat: tahta tebeşir yüzeyi gibi parlamaz).
    /// Sahnede "Classroom" kökü varsa ve tahtası doğruysa dokunmaz.
    /// </summary>
    public static class TeacherClassroomSetup
    {
        public const string ObjectName = "Classroom";
        public const string MaterialFolder = "Assets/Settings/Classroom";

        /// <summary>Sınıf geometrisinin sürümü: değişince sahnedeki eski kök yeniden kurulur.</summary>
        private const string Version = "Classroom v2"; // v2: öğretmen masası

        private static readonly (string name, Color color, float smooth)[] Materials =
        {
            ("BoardSurface", TeacherBoard.SurfaceColor, 0.08f),
            ("BoardFrame", TeacherBoard.FrameColor, 0.25f),
            ("Floor", new Color(0.52f, 0.43f, 0.34f, 1f), 0.15f),
            ("Wall", new Color(0.86f, 0.85f, 0.8f, 1f), 0.05f),
            ("Desk", new Color(0.56f, 0.41f, 0.27f, 1f), 0.2f),
        };

        /// <summary>Açık sahnede sınıfı kurar; değiştiyse true.</summary>
        public static bool Configure(Scene scene, GameObject teacher)
        {
            GameObject[] roots = scene.GetRootGameObjects();
            GameObject existing = roots.FirstOrDefault(g => g.name == ObjectName);
            if (existing != null)
            {
                var b = existing.GetComponentInChildren<TeacherBoard>(true);
                Transform tag = existing.transform.Find(Version);
                if (b != null && tag != null && PlacedAt(existing.transform, teacher))
                {
                    return false;
                }
                Object.DestroyImmediate(existing);
            }

            Material[] mats = Materials.Select(m => EnsureMaterial(m.name, m.color, m.smooth)).ToArray();
            TeacherBoard board = TeacherBoard.Build(null, mats[0], mats[1], mats[2], mats[3], mats[4]);
            GameObject root = board.TeacherRoot.gameObject;
            SceneManager.MoveGameObjectToScene(root, scene);
            if (teacher != null)
            {
                root.transform.SetPositionAndRotation(teacher.transform.position, teacher.transform.rotation);
            }
            var marker = new GameObject(Version);
            marker.transform.SetParent(root.transform, false);
            foreach (Transform t in root.GetComponentsInChildren<Transform>(true))
            {
                t.gameObject.isStatic = false; // ışık haritası yok; gerçek zamanlı ışık
            }
            Debug.Log("[TeacherClassroomSetup] Sınıf kuruldu (3D tahta, zemin, duvar).");
            return true;
        }

        private static bool PlacedAt(Transform root, GameObject teacher)
        {
            if (teacher == null)
            {
                return true;
            }
            return (root.position - teacher.transform.position).sqrMagnitude < 1e-6f &&
                   Quaternion.Angle(root.rotation, teacher.transform.rotation) < 0.01f;
        }

        private static Material EnsureMaterial(string name, Color color, float smoothness)
        {
            string path = $"{MaterialFolder}/{name}.mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (mat == null)
            {
                EnsureFolder(MaterialFolder);
                Shader shader = Shader.Find("Universal Render Pipeline/Lit");
                mat = new Material(shader) { name = name };
                AssetDatabase.CreateAsset(mat, path);
            }
            bool changed = false;
            if (mat.HasProperty("_BaseColor") && mat.GetColor("_BaseColor") != color)
            {
                mat.SetColor("_BaseColor", color);
                changed = true;
            }
            if (mat.HasProperty("_Smoothness") && !Mathf.Approximately(mat.GetFloat("_Smoothness"), smoothness))
            {
                mat.SetFloat("_Smoothness", smoothness);
                changed = true;
            }
            if (mat.HasProperty("_SpecularHighlights") && mat.GetFloat("_SpecularHighlights") > 0.5f && name != "BoardFrame")
            {
                mat.SetFloat("_SpecularHighlights", 0f);
                mat.EnableKeyword("_SPECULARHIGHLIGHTS_OFF");
                changed = true;
            }
            if (mat.HasProperty("_EnvironmentReflections") && mat.GetFloat("_EnvironmentReflections") > 0.5f)
            {
                mat.SetFloat("_EnvironmentReflections", 0f);
                mat.EnableKeyword("_ENVIRONMENTREFLECTIONS_OFF");
                changed = true;
            }
            if (changed)
            {
                EditorUtility.SetDirty(mat);
                AssetDatabase.SaveAssetIfDirty(mat);
            }
            return mat;
        }

        private static void EnsureFolder(string path)
        {
            if (AssetDatabase.IsValidFolder(path))
            {
                return;
            }
            string parent = System.IO.Path.GetDirectoryName(path)?.Replace('\\', '/');
            if (!string.IsNullOrEmpty(parent) && !AssetDatabase.IsValidFolder(parent))
            {
                EnsureFolder(parent);
            }
            AssetDatabase.CreateFolder(parent, System.IO.Path.GetFileName(path));
        }
    }
}
