using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Çalışırken bir öğretmen modelinden (FBX, Humanoid) tam bir öğretmen kurar: kök nesnede AudioSource,
    /// VisemeDriver, BlinkController, GazeController, GestureController, FaceMoodController, TeacherPacketPlayer,
    /// ArmHelperBones;
    /// modelin Animator'ında Teacher.controller. Öğretmen/LOD değiştirmek için eski kök yok edilip yenisi kurulur
    /// (aynı iskelet ve şekil adları sayesinde aynı kod iki öğretmende de çalışır).
    /// Bileşenler kök etkinleştirilmeden eklenir: Awake'leri model ve tüm bileşenler hazırken çalışır.
    /// </summary>
    public static class TeacherRigBuilder
    {
        public static GameObject Build(GameObject modelPrefab, RuntimeAnimatorController controller,
            Transform parent = null, string name = "Teacher")
        {
            if (modelPrefab == null)
            {
                Debug.LogWarning("[TeacherRigBuilder] Model verilmedi.");
                return null;
            }

            var root = new GameObject(name);
            root.SetActive(false);
            root.transform.SetParent(parent, false);

            GameObject model = Object.Instantiate(modelPrefab, root.transform);
            model.name = modelPrefab.name;
            model.transform.localPosition = Vector3.zero;
            model.transform.localRotation = Quaternion.identity;

            Animator animator = model.GetComponent<Animator>();
            if (animator == null)
            {
                animator = model.AddComponent<Animator>();
            }
            animator.runtimeAnimatorController = controller;
            animator.applyRootMotion = false;
            animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;

            var audio = root.AddComponent<AudioSource>();
            audio.playOnAwake = false;
            audio.spatialBlend = 0f;
            root.AddComponent<VisemeDriver>();
            root.AddComponent<BlinkController>();
            root.AddComponent<GazeController>();
            root.AddComponent<GestureController>();
            root.AddComponent<FaceMoodController>();
            root.AddComponent<TeacherPacketPlayer>();
            root.AddComponent<ArmHelperBones>();

            root.SetActive(true);
            return root;
        }

        /// <summary>Kökün altındaki tüm mesh'lerin toplam üçgen sayısı (LOD bütçesi göstergesi).</summary>
        public static int TriangleCount(GameObject root)
        {
            if (root == null)
            {
                return 0;
            }
            int sum = 0;
            foreach (SkinnedMeshRenderer smr in root.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                Mesh m = smr.sharedMesh;
                if (m == null)
                {
                    continue;
                }
                for (int i = 0; i < m.subMeshCount; i++)
                {
                    sum += (int)(m.GetIndexCount(i) / 3);
                }
            }
            foreach (MeshFilter mf in root.GetComponentsInChildren<MeshFilter>(true))
            {
                Mesh m = mf.sharedMesh;
                if (m == null)
                {
                    continue;
                }
                for (int i = 0; i < m.subMeshCount; i++)
                {
                    sum += (int)(m.GetIndexCount(i) / 3);
                }
            }
            return sum;
        }
    }
}
