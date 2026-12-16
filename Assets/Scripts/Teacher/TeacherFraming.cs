using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Faz 7 (varsayılan, <see cref="autoFit"/>): kadraj 12 klibin tüm karelerindeki baş, omuz, dirsek ve el
    /// (parmak uçları) noktalarının birleşik sınırlarından (<see cref="TeacherFramingBounds"/>, Blender'da
    /// framing_bounds.py ile ölçülür) ve tahtada gösterilen noktadan (<see cref="TeacherBoard.LocalPoint"/>) her
    /// eksende %8 payla otomatik hesaplanır (<see cref="SolveBounds"/>): kamera yatay bakar (pitch 0, öğrenci göz hizası),
    /// kutunun 8 köşesi görüş piramidine girecek en yakın uzaklığa çekilir, yatayda ortalanır, dikeyde başın üstü
    /// pencerenin üstüne dayanır (artan yükseklik aşağıda kalır). Öğretmen ekranda sağda, tahta solda görünür.
    ///
    /// Eski bölge kadrajı (aşağıdaki açıklama) autoFit kapalıyken ya da öğretmenin sınırları bilinmiyorsa kullanılır.
    ///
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

        [Header("Faz 7: otomatik kadraj")]
        [Tooltip("Kadrajı kliplerin el/dirsek/omuz/baş sınırlarından hesapla (TeacherFramingBounds).")]
        [SerializeField] private bool autoFit = true;

        [Tooltip("Sınırlara her yanda eklenen pay (kapsamın oranı).")]
        [Range(0f, 0.3f)] [SerializeField] private float fitMargin = DefaultMargin;

        [Tooltip("Kameranın aşağı bakış açısı (derece).")]
        [Range(-10f, 20f)] [SerializeField] private float fitPitch = DefaultPitch;

        [Tooltip("Tahtada gösterilen nokta da kadrajda kalsın (point_board).")]
        [SerializeField] private bool includeBoardPoint = true;

        public const float DefaultMargin = 0.08f;
        // Faz 7: kamera yatay, oturan öğrencinin göz hizasına yakın (telefonda ~0,9–1,0 m, tablette ~1,25 m): üst gövde
        // modellerinin kesiği öğretmen masasının arkasında kalır, öğretmen öğrenciye hafif yukarıdan bakar.
        public const float DefaultPitch = 0f;

        /// <summary>Tahta noktasının çevresinde kadraja katılan yarı genişlik/yükseklik (m).</summary>
        public static readonly Vector3 BoardPointPad = new Vector3(0.06f, 0.06f, 0f);

        private Camera _camera;

        public bool AutoFit
        {
            get => autoFit;
            set => autoFit = value;
        }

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

        /// <summary>
        /// Öğretmen adına göre birleşik sınırlar ("TeacherFemale..." / "TeacherMale..."): kökün kendisi ya da
        /// doğrudan çocuklarından birinin adı anahtarla başlıyorsa. Bulunamazsa false.
        /// </summary>
        public static bool TryGetBounds(Transform teacherRoot, out TeacherFramingBounds.Bounds3 bounds)
        {
            bounds = default;
            if (teacherRoot == null)
            {
                return false;
            }
            foreach (var kv in TeacherFramingBounds.ByTeacher)
            {
                if (teacherRoot.name.StartsWith(kv.Key))
                {
                    bounds = kv.Value;
                    return true;
                }
                for (int i = 0; i < teacherRoot.childCount; i++)
                {
                    if (teacherRoot.GetChild(i).name.StartsWith(kv.Key))
                    {
                        bounds = kv.Value;
                        return true;
                    }
                }
            }
            return false;
        }

        /// <summary>Sınırlar + (isteğe bağlı) tahta noktası, her eksende kapsamın <paramref name="margin"/> kadarı payla.</summary>
        public static void FitBox(TeacherFramingBounds.Bounds3 b, bool includeBoard, float margin,
            out Vector3 min, out Vector3 max)
        {
            min = b.Min;
            max = b.Max;
            if (includeBoard)
            {
                min = Vector3.Min(min, TeacherBoard.LocalPoint - BoardPointPad);
                max = Vector3.Max(max, TeacherBoard.LocalPoint + BoardPointPad);
            }
            Vector3 e = max - min;
            min -= margin * e;
            max += margin * e;
        }

        /// <summary>
        /// Kutunun (öğretmen kökünde) 8 köşesini görüş piramidine sığdıran kamera konumu ve dönüşü (yerel).
        /// Kamera öğretmene (-Z) <paramref name="pitch"/> derece aşağı bakar. Uzaklık kapalı biçimde: her eksen için
        /// d = (max(p - t·f) - min(p + t·f)) / 2t. Yatayda ortalanır, dikeyde kutunun üstü pencerenin üstüne dayanır.
        /// </summary>
        public static void SolveBounds(Vector3 min, Vector3 max, float aspect, float verticalFov, float pitch,
            out Vector3 position, out Quaternion rotation)
        {
            rotation = Quaternion.Euler(pitch, 180f, 0f);
            Vector3 r = rotation * Vector3.right;
            Vector3 u = rotation * Vector3.up;
            Vector3 f = rotation * Vector3.forward;
            float ty = Mathf.Tan(0.5f * verticalFov * Mathf.Deg2Rad);
            float tx = ty * Mathf.Max(0.05f, aspect);

            float rLo = float.MinValue, rHi = float.MaxValue, uLo = float.MinValue, uHi = float.MaxValue;
            var corners = new Vector3[8];
            for (int i = 0; i < 8; i++)
            {
                corners[i] = new Vector3((i & 1) == 0 ? min.x : max.x, (i & 2) == 0 ? min.y : max.y, (i & 4) == 0 ? min.z : max.z);
            }
            foreach (Vector3 p in corners)
            {
                float pr = Vector3.Dot(p, r), pu = Vector3.Dot(p, u), pf = Vector3.Dot(p, f);
                rLo = Mathf.Max(rLo, pr - tx * pf);
                rHi = Mathf.Min(rHi, pr + tx * pf);
                uLo = Mathf.Max(uLo, pu - ty * pf);
                uHi = Mathf.Min(uHi, pu + ty * pf);
            }
            float d = Mathf.Max((rLo - rHi) / (2f * tx), (uLo - uHi) / (2f * ty));
            // d: kameranın ileri eksende kutunun gerisinde durduğu uzaklık (kamera f ekseninde -d'de)
            float cr = 0.5f * ((rLo - tx * d) + (rHi + tx * d));
            float cu = uLo - ty * d;
            position = cr * r + cu * u - d * f;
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
            if (autoFit && TryGetBounds(root, out TeacherFramingBounds.Bounds3 bounds))
            {
                FitBox(bounds, includeBoardPoint, fitMargin, out Vector3 min, out Vector3 max);
                SolveBounds(min, max, aspect, verticalFov, fitPitch, out Vector3 lp, out Quaternion lr);
                transform.SetPositionAndRotation(root.TransformPoint(lp), root.rotation * lr);
                _camera.fieldOfView = verticalFov;
                return;
            }
            Solve(aspect, eyeHeight, verticalFov, top, bottom, halfWidth, out Vector3 pos, out Vector3 target);
            Vector3 p = root != null ? root.TransformPoint(pos) : pos;
            Vector3 t = root != null ? root.TransformPoint(target) : target;
            Vector3 up = root != null ? root.up : Vector3.up;
            transform.SetPositionAndRotation(p, Quaternion.LookRotation(t - p, up));
            _camera.fieldOfView = verticalFov;
        }
    }
}
