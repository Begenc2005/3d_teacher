using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace UmmanMekdep.Teacher.Editor
{
    /// <summary>
    /// Faz 7: demo sahnesine sınıfı (gerçek 3D tahta, öğretmen masası, zemin, arka duvar) kurar. Faz 7a: masa ince pahlı ahşap
    /// tabla + ön panel (DeskWood dokusu), duvar çok hafif sıcak dikey gradyan (WallGradient dokusu). Tahta öğretmenin sağında, hafif
    /// arkasındadır (TeacherBoard ölçüleri; point_board klibi bu noktaya göre pişirilmiştir). Malzemeler
    /// Assets/Settings/Classroom altında URP Lit varlıklarıdır (mat: tahta tebeşir yüzeyi gibi parlamaz).
    /// Sahnede "Classroom" kökü varsa ve tahtası doğruysa dokunmaz.
    /// </summary>
    public static class TeacherClassroomSetup
    {
        public const string ObjectName = "Classroom";
        public const string MaterialFolder = "Assets/Settings/Classroom";

        /// <summary>Sınıf geometrisinin sürümü: değişince sahnedeki eski kök yeniden kurulur.</summary>
        private const string Version = "Classroom v3b"; // v2: öğretmen masası; v3 (Faz 7a): ince ahşap tabla, sıcak duvar

        /// <summary>Faz 7a dokuları (Tools/classroom/make_textures.py üretir): ahşap damar ve sıcak, yumuşak duvar gradyanı.</summary>
        public const string WoodTexture = "Assets/Art/Classroom/DeskWood.png";
        public const string WallTexture = "Assets/Art/Classroom/WallGradient.png";

        private static readonly (string name, Color color, float smooth, string texture)[] Materials =
        {
            ("BoardSurface", TeacherBoard.SurfaceColor, 0.08f, null),
            ("BoardFrame", TeacherBoard.FrameColor, 0.25f, null),
            ("Floor", new Color(0.52f, 0.43f, 0.34f, 1f), 0.15f, null),
            // duvar önden doğrudan ışık alır: taban rengi ~0,37 doğrusal, aydınlanmış değer 1'in altında kalsın (yoksa
            // tonemapping öncesi kırpılır ve gradyan/ton düz griye döner — Faz 7'deki düz gri duvar)
            ("Wall", new Color(0.64f, 0.64f, 0.64f, 1f), 0.0f, WallTexture),
            ("Desk", Color.white, 0.3f, WoodTexture),
            ("DeskPanel", new Color(0.8f, 0.78f, 0.76f, 1f), 0.2f, WoodTexture),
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

            Material[] mats = Materials.Select(m => EnsureMaterial(m.name, m.color, m.smooth, m.texture)).ToArray();
            TeacherBoard board = TeacherBoard.Build(null, mats[0], mats[1], mats[2], mats[3], mats[4], mats[5]);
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
            Debug.Log("[TeacherClassroomSetup] Sınıf kuruldu (3D tahta, ahşap masa, zemin, sıcak duvar).");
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

        private static Material EnsureMaterial(string name, Color color, float smoothness, string texturePath)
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
            Texture2D tex = texturePath != null ? AssetDatabase.LoadAssetAtPath<Texture2D>(texturePath) : null;
            if (texturePath != null && tex == null)
            {
                Debug.LogWarning($"[TeacherClassroomSetup] doku yok: {texturePath}");
            }
            if (mat.HasProperty("_BaseMap") && mat.GetTexture("_BaseMap") != tex)
            {
                mat.SetTexture("_BaseMap", tex);
                changed = true;
            }
            // ahşap tabla ve tahta çerçevesi hafif parlar (cilalı); diğerleri mat
            bool specular = name == "BoardFrame" || name == "Desk";
            if (mat.HasProperty("_SpecularHighlights") && (mat.GetFloat("_SpecularHighlights") > 0.5f) != specular)
            {
                mat.SetFloat("_SpecularHighlights", specular ? 1f : 0f);
                if (specular)
                {
                    mat.DisableKeyword("_SPECULARHIGHLIGHTS_OFF");
                }
                else
                {
                    mat.EnableKeyword("_SPECULARHIGHLIGHTS_OFF");
                }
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
