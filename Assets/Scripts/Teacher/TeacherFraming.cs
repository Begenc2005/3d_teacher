using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Öğretmen kamerası (kılavuz bölüm 7): göz hizasında, dikey görüş açısı 27° (≈50 mm, yüz bozulmaz).
    /// Pencerenin en/boy oranına göre açıyı değil UZAKLIĞI değiştirir: istenen bölge (baş üstü → alt sınır,
    /// omuz genişliği ± pay) hem yükseklik hem genişlik olarak sığacak kadar geri çekilir ve bölgenin ortasına bakar.
    ///
    ///  - Telefon (dar, ≈1:1,85): genişlik bağlayıcıdır → baş, omuzlar, göğüs ve jest yapan eller.
    ///  - Tablet (≈3:4): bele kadar.
    ///
    /// Değerler Tools/blender/anim/framing.py ile aynıdır (jest klipleri bu kadraja göre denetlenir:
    /// eller pencerenin içinde kalır). Öğretmen kökü (ayak tabanı) <see cref="teacher"/> konumundadır ve +Z'ye
    /// (kameraya) bakar.
    ///
    /// Faz 5c: öğretmenlerin boyu farklı (kadın ~1,64 m, erkek ~1,75 m). Kadraj değerleri erkeğe göre metre
    /// cinsindendir; <see cref="scaleToTeacher"/> açıkken hepsi öğretmenin bağlama (dinlenme) pozundaki baş kemiği
    /// yüksekliği / <see cref="ReferenceHeadHeight"/> oranıyla ölçeklenir. Böylece her öğretmen pencerede aynı
    /// oranda görünür; oran poza (jestlere) bağlı değildir. Erkekte oran 1'dir.
    /// </summary>
    [ExecuteAlways]
    [RequireComponent(typeof(Camera))]
    public sealed class TeacherFraming : MonoBehaviour
    {
        public const float DefaultEyeHeight = 1.55f;
        public const float DefaultVerticalFov = 27f;
        public const float DefaultTop = 1.84f;
        public const float DefaultBottom = 0.98f;
        public const float DefaultHalfWidth = 0.27f;

        /// <summary>Kadraj değerlerinin ayarlandığı öğretmenin (TeacherMale) bağlama pozunda baş kemiği yüksekliği (m).</summary>
        public const float ReferenceHeadHeight = 1.5914f;

        [Tooltip("Öğretmenin kökü (ayak tabanı). Boşsa dünya orijini.")]
        [SerializeField] private Transform teacher;

        [Tooltip("Kamera yüksekliği (göz hizası, m).")]
        [SerializeField] private float eyeHeight = DefaultEyeHeight;

        [Tooltip("Dikey görüş açısı (derece); 24 mm sensörde ≈50 mm odak.")]
        [Range(15f, 45f)] [SerializeField] private float verticalFov = DefaultVerticalFov;

        [Tooltip("Görünmesi gereken en üst nokta (m): baş üstü + pay.")]
        [SerializeField] private float top = DefaultTop;

        [Tooltip("Görünmesi gereken en alt nokta (m): bel.")]
        [SerializeField] private float bottom = DefaultBottom;

        [Tooltip("Görünmesi gereken yarı genişlik (m): omuzlar + pay.")]
        [SerializeField] private float halfWidth = DefaultHalfWidth;

        [Tooltip("Kadrajı öğretmenin boyuna göre ölçekle (baş kemiği yüksekliği / referans).")]
        [SerializeField] private bool scaleToTeacher = true;

        private Camera _camera;
        private Animator _scaledFor;
        private float _scale = 1f;

        public Transform Teacher
        {
            get => teacher;
            set => teacher = value;
        }

        /// <summary>Verilen en/boy oranı için görünen bölge: alt ve üst (m, öğretmen kökünde) ve yarı genişlik.</summary>
        public static void Region(float aspect, float top, float bottom, float halfWidth,
            out float z0, out float z1, out float hw)
        {
            float h = Mathf.Max(0.01f, top - bottom);
            float w = 2f * halfWidth;
            aspect = Mathf.Max(0.05f, aspect);
            if (w / h > aspect)
            {
                h = w / aspect; // genişlik bağlayıcı: bölge aşağı doğru uzar
            }
            else
            {
                w = h * aspect;
            }
            z1 = top;
            z0 = top - h;
            hw = w * 0.5f;
        }

        /// <summary>Kameranın öğretmen köküne göre konumu ve baktığı nokta (yerel, öğretmen +Z'ye bakar).</summary>
        public static void Solve(float aspect, float eyeHeight, float verticalFov, float top, float bottom,
            float halfWidth, out Vector3 position, out Vector3 target)
        {
            Region(aspect, top, bottom, halfWidth, out float z0, out float z1, out _);
            float h = z1 - z0;
            float dist = h * 0.5f / Mathf.Tan(verticalFov * 0.5f * Mathf.Deg2Rad);
            position = new Vector3(0f, eyeHeight, dist);
            target = new Vector3(0f, 0.5f * (z0 + z1), 0f);
        }

        private void OnEnable()
        {
            _camera = GetComponent<Camera>();
            Apply();
        }

        private void LateUpdate()
        {
            Apply();
        }

        /// <summary>Kamerayı şu anki en/boy oranına göre yerleştirir.</summary>
        public void Apply()
        {
            if (_camera == null)
            {
                _camera = GetComponent<Camera>();
            }
            ApplyForAspect(_camera.aspect);
        }

        public void ApplyForAspect(float aspect)
        {
            if (_camera == null)
            {
                _camera = GetComponent<Camera>();
            }
            Transform root = teacher;
            float k = scaleToTeacher ? ScaleFor(root) : 1f;
            Solve(aspect, eyeHeight * k, verticalFov, top * k, bottom * k, halfWidth * k, out Vector3 pos, out Vector3 target);
            Vector3 p = root != null ? root.TransformPoint(pos) : pos;
            Vector3 t = root != null ? root.TransformPoint(target) : target;
            Vector3 up = root != null ? root.up : Vector3.up;
            transform.SetPositionAndRotation(p, Quaternion.LookRotation(t - p, up));
            _camera.fieldOfView = verticalFov;
        }

        /// <summary>Şu anki öğretmen modeli için kadraj ölçeği (model değişince yeniden hesaplanır).</summary>
        public float ScaleFor(Transform root)
        {
            Animator animator = root != null ? root.GetComponentInChildren<Animator>() : null;
            if (animator != _scaledFor)
            {
                _scaledFor = animator;
                _scale = TeacherScale(root, animator);
            }
            return _scale;
        }

        /// <summary>
        /// Baş kemiğinin bağlama pozundaki yüksekliği (öğretmen kökünde) / <see cref="ReferenceHeadHeight"/>.
        /// Bağlama pozu derinin bindpose matrisinden okunur: canlandırmadan bağımsızdır. %1'den küçük fark 1 sayılır.
        /// </summary>
        public static float TeacherScale(Transform root, Animator animator)
        {
            if (root == null || animator == null || !animator.isHuman)
            {
                return 1f;
            }
            Transform head = animator.GetBoneTransform(HumanBodyBones.Head);
            if (head == null)
            {
                return 1f;
            }
            foreach (SkinnedMeshRenderer smr in root.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                Mesh mesh = smr.sharedMesh;
                if (mesh == null)
                {
                    continue;
                }
                Transform[] bones = smr.bones;
                Matrix4x4[] bind = mesh.bindposes;
                for (int i = 0; i < bones.Length && i < bind.Length; i++)
                {
                    if (bones[i] != head)
                    {
                        continue;
                    }
                    Matrix4x4 world = smr.transform.localToWorldMatrix * bind[i].inverse;
                    float y = root.InverseTransformPoint(world.GetColumn(3)).y;
                    float k = y / ReferenceHeadHeight;
                    if (k < 0.5f || k > 1.5f)
                    {
                        return 1f;
                    }
                    return Mathf.Abs(k - 1f) < 0.01f ? 1f : k;
                }
            }
            return 1f;
        }
    }
}
