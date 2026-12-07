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

        private Camera _camera;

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
            Solve(aspect, eyeHeight, verticalFov, top, bottom, halfWidth, out Vector3 pos, out Vector3 target);
            Transform root = teacher;
            Vector3 p = root != null ? root.TransformPoint(pos) : pos;
            Vector3 t = root != null ? root.TransformPoint(target) : target;
            Vector3 up = root != null ? root.up : Vector3.up;
            transform.SetPositionAndRotation(p, Quaternion.LookRotation(t - p, up));
            _camera.fieldOfView = verticalFov;
        }
    }
}
