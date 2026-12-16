using System.Collections.Generic;
using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Faz 7a (varsayılan): KOMPOZİSYON kadrajı (<see cref="Rest"/>, <see cref="ForGesture"/>). Kamera yatay (eğim 0),
    /// dikey görüş açısı 27°. Dinlenmede baş tepesi görünümün üstünden %10 aşağıda, masanın üst (arka) kenarı alttan
    /// %19 yukarıda: öğretmenin belüstü görünümün ~%71'i. Yatayda tahtanın iç kenarı ekranın ~%38'inde, öğretmen
    /// merkezin biraz sağında (%53–60). Bir jestin el/dirsek/omuz/baş noktaları (klip başına dış bükey zarf,
    /// <see cref="TeacherFramingBounds.ClipHull"/>) bu pencereye sığmazsa (telefonda yalnız point_board) kamera aynı
    /// yerde kalıp görüş açısını açar ve tahtaya kayar; 0,4 sn yumuşak geçişle (<see cref="EaseTime"/>), jest bitince geri
    /// gelir. Kamera konumu yalnız yatayda değiştiği için masanın gövde kesiğini örtmesi her durumda aynıdır.
    ///
    /// Faz 7 (<see cref="composition"/> kapalı, <see cref="autoFit"/> açık): kadraj 12 klibin tüm karelerindeki baş, omuz, dirsek ve el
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

        [Header("Faz 7a: kompozisyon")]
        [Tooltip("Dinlenme kompozisyonu + jest başına yumuşak genişleme (kapalıysa Faz 7 otomatik kadrajı).")]
        [SerializeField] private bool composition = true;

        // ---- Faz 7a kompozisyon ölçüleri (görünümün oranı olarak; u soldan, v alttan)
        /// <summary>Dinlenmede baş tepesi (v): üstten %10 aşağıda.</summary>
        public const float RestHeadTopV = 0.90f;
        /// <summary>Masanın üst arka kenarı (v): alttan %19 yukarıda.</summary>
        public const float RestDeskV = 0.19f;
        /// <summary>Tahta çerçevesinin iç (öğretmen tarafı) kenarı (u): ekranın ~%38'i tahta.</summary>
        public const float BoardEdgeU = 0.38f;
        /// <summary>Öğretmen kökünün ekrandaki yeri (u) bu aralıkta kalır: merkezin biraz sağı.</summary>
        public const float TeacherUMin = 0.53f, TeacherUMax = 0.60f;
        /// <summary>Bir klip dinlenme penceresine bu payla sığıyorsa kamera değişmez.</summary>
        public const float FitMargin = 0.02f;
        /// <summary>Genişleyen kadrajda noktaların kenara en az uzaklığı.</summary>
        public const float WidenMargin = 0.04f;
        public const float MaxFov = 45f;
        /// <summary>Kadraj geçişi (sn, smoothstep).</summary>
        public const float EaseTime = 0.4f;
        /// <summary>Daralma bu kadar gecikir: önceki jest geçişle (0,3 sn) sönerken eller pencerede kalır.</summary>
        public const float NarrowDelay = 0.3f;

        /// <summary>Kamera çekimi (öğretmen kökünde): yatay konum, yükseklik, uzaklık (+Z) ve dikey görüş açısı.</summary>
        public readonly struct Shot
        {
            public readonly float X, Height, Distance, Fov;

            public Shot(float x, float height, float distance, float fov)
            {
                X = x;
                Height = height;
                Distance = distance;
                Fov = fov;
            }

            public Vector3 LocalPosition => new Vector3(X, Height, Distance);

            /// <summary>Kamera yerel +Z'den öğretmene (-Z) bakar.</summary>
            public static Quaternion LocalRotation => Quaternion.Euler(0f, 180f, 0f);

            public static Shot Lerp(Shot a, Shot b, float t) => new Shot(Mathf.Lerp(a.X, b.X, t), Mathf.Lerp(a.Height, b.Height, t),
                Mathf.Lerp(a.Distance, b.Distance, t), Mathf.Lerp(a.Fov, b.Fov, t));

            public bool Same(Shot o) => Mathf.Abs(X - o.X) < 1e-4f && Mathf.Abs(Height - o.Height) < 1e-4f &&
                                        Mathf.Abs(Distance - o.Distance) < 1e-4f && Mathf.Abs(Fov - o.Fov) < 1e-3f;

            /// <summary>Öğretmen kökündeki noktanın görünümdeki yeri (u soldan, v alttan; 0..1 içeride).</summary>
            public Vector2 Viewport(Vector3 p, float aspect)
            {
                float ty = Mathf.Tan(0.5f * Fov * Mathf.Deg2Rad);
                float tx = ty * aspect;
                float depth = Distance - p.z;
                return new Vector2(0.5f - (p.x - X) / (2f * tx * depth), 0.5f + (p.y - Height) / (2f * ty * depth));
            }

            public override string ToString() =>
                $"x {X:0.000} y {Height:0.000} z {Distance:0.000} fov {Fov:0.00}";
        }

        /// <summary>Ease: 3t² − 2t³.</summary>
        public static float Smooth(float t)
        {
            t = Mathf.Clamp01(t);
            return t * t * (3f - 2f * t);
        }

        /// <summary>
        /// Dinlenme çekimi: baş tepesi <see cref="RestHeadTopV"/>, masa kenarı <see cref="RestDeskV"/>'de (iki denklem: uzaklık
        /// ve yükseklik); yatayda tahta kenarı <see cref="BoardEdgeU"/>'da, öğretmen <see cref="TeacherUMin"/>–<see cref="TeacherUMax"/>.
        /// </summary>
        public static Shot Rest(Vector3 headTop, float aspect, float fov = DefaultVerticalFov)
        {
            aspect = Mathf.Max(0.05f, aspect);
            float ty = Mathf.Tan(0.5f * fov * Mathf.Deg2Rad);
            float tx = ty * aspect;
            float a = 2f * (RestHeadTopV - 0.5f) * ty;
            float b = 2f * (0.5f - RestDeskV) * ty;
            float d = (headTop.y - TeacherBoard.DeskTop + a * headTop.z + b * TeacherBoard.DeskZ0) / (a + b);
            float h = headTop.y - a * (d - headTop.z);
            float edge = TeacherBoard.SurfaceX0 - TeacherBoard.FrameWidth;
            float x = edge - (0.5f - BoardEdgeU) * 2f * tx * (d - TeacherBoard.SurfaceZ);
            float s = Mathf.Clamp(0.5f + x / (2f * tx * d), TeacherUMin, TeacherUMax);
            x = (s - 0.5f) * 2f * tx * d;
            return new Shot(x, h, d, fov);
        }

        /// <summary>Bütün noktalar görünümde, kenarlara en az <paramref name="margin"/> uzaklıkta mı?</summary>
        public static bool Fits(Vector3[] points, Shot shot, float aspect, float margin)
        {
            foreach (Vector3 p in points)
            {
                Vector2 v = shot.Viewport(p, aspect);
                if (v.x < margin || v.x > 1f - margin || v.y < margin || v.y > 1f - margin)
                {
                    return false;
                }
            }
            return true;
        }

        /// <summary>
        /// Noktaları <see cref="WidenMargin"/> payla sığdıran en küçük görüş açısı (0,25° adım) ve en yakın yatay kayma;
        /// kamera konumu (yükseklik, uzaklık) değişmez.
        /// </summary>
        public static Shot Widen(List<Vector3> points, Shot rest, float aspect)
        {
            float m = WidenMargin;
            for (float fov = rest.Fov + 0.25f; fov <= MaxFov + 1e-3f; fov += 0.25f)
            {
                float ty = Mathf.Tan(0.5f * fov * Mathf.Deg2Rad);
                float tx = ty * aspect;
                float lo = float.MinValue, hi = float.MaxValue;
                bool vOk = true;
                foreach (Vector3 p in points)
                {
                    float depth = rest.Distance - p.z;
                    float k = (0.5f - m) * 2f * tx * depth;
                    lo = Mathf.Max(lo, p.x - k);
                    hi = Mathf.Min(hi, p.x + k);
                    if (Mathf.Abs(p.y - rest.Height) > (0.5f - m) * 2f * ty * depth)
                    {
                        vOk = false;
                        break;
                    }
                }
                if (vOk && lo <= hi)
                {
                    return new Shot(Mathf.Clamp(rest.X, lo, hi), rest.Height, rest.Distance, fov);
                }
            }
            return new Shot(rest.X, rest.Height, rest.Distance, MaxFov);
        }

        /// <summary>Öğretmen adının anahtarı ("TeacherFemale" / "TeacherMale"; kök ya da doğrudan çocuk adından).</summary>
        public static string TeacherKey(Transform teacherRoot)
        {
            if (teacherRoot == null)
            {
                return null;
            }
            foreach (string key in TeacherFramingBounds.RestHeadTop.Keys)
            {
                if (teacherRoot.name.StartsWith(key))
                {
                    return key;
                }
                for (int i = 0; i < teacherRoot.childCount; i++)
                {
                    if (teacherRoot.GetChild(i).name.StartsWith(key))
                    {
                        return key;
                    }
                }
            }
            return null;
        }

        /// <summary>Öğretmenin dinlenme çekimi (anahtar bilinmiyorsa kadın ölçüleri).</summary>
        public static Shot Rest(string teacherKey, float aspect)
        {
            if (teacherKey == null || !TeacherFramingBounds.RestHeadTop.TryGetValue(teacherKey, out Vector3 top))
            {
                top = TeacherFramingBounds.RestHeadTop["TeacherFemale"];
            }
            return Rest(top, aspect);
        }

        /// <summary>
        /// Jestin çekimi: klibin zarfı dinlenme penceresine <see cref="FitMargin"/> ile sığıyorsa dinlenme çekimi; sığmıyorsa
        /// zarf + dinlenmeye sığan bütün kliplerin zarfı birlikte sığacak kadar genişletilmiş çekim (geçişte önceki jestin
        /// pozu da pencerede kalır).
        /// </summary>
        public static Shot ForGesture(string teacherKey, string clip, float aspect)
        {
            Shot rest = Rest(teacherKey, aspect);
            if (clip == null || teacherKey == null ||
                !TeacherFramingBounds.ClipHull.TryGetValue(teacherKey, out Dictionary<string, Vector3[]> hulls) ||
                !hulls.TryGetValue(clip, out Vector3[] hull) || Fits(hull, rest, aspect, FitMargin))
            {
                return rest;
            }
            var pts = new List<Vector3>(hull);
            foreach (KeyValuePair<string, Vector3[]> kv in hulls)
            {
                if (kv.Key != clip && Fits(kv.Value, rest, aspect, FitMargin))
                {
                    pts.AddRange(kv.Value);
                }
            }
            return Widen(pts, rest, aspect);
        }

        /// <summary>
        /// Jest dinlenmeden başladıktan <paramref name="t"/> sn sonraki çekim (genişleme hemen, <see cref="EaseTime"/>'da).
        /// Çalışma anındaki geçişin (Step) testlerde kullanılan biçimi.
        /// </summary>
        public static Shot ShotAt(Shot rest, Shot gesture, float t) => Shot.Lerp(rest, gesture, Smooth(t / EaseTime));

        // ---- çalışma anı durumu
        private Shot _from, _to, _now;
        private bool _hasShot;
        private float _easeT, _delay;
        private float _lastAspect = -1f;
        private string _lastKey, _lastClip;
        private Transform _gestureRoot;
        private GestureController _gestures;

        /// <summary>Önizleme/test: jest adı verilirse GestureController yerine bu kullanılır.</summary>
        public string GestureOverride { get; set; }

        /// <summary>Şu anki çekim (öğretmen kökünde).</summary>
        public Shot Current => _now;

        public const float DefaultMargin = 0.08f;
        // Faz 7: kamera yatay, oturan öğrencinin göz hizasına yakın (telefonda ~0,9–1,0 m, tablette ~1,25 m): üst gövde
        // modellerinin kesiği öğretmen masasının arkasında kalır, öğretmen öğrenciye hafif yukarıdan bakar.
        public const float DefaultPitch = 0f;

        /// <summary>Tahta noktasının çevresinde kadraja katılan yarı genişlik/yükseklik (m).</summary>
        public static readonly Vector3 BoardPointPad = new Vector3(0.06f, 0.06f, 0f);

        private Camera _camera;

        public bool Composition
        {
            get => composition;
            set => composition = value;
        }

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

        /// <summary>
        /// Çekimi hedefe göre ilerletir: hedef genişse geçiş hemen, darsa <see cref="NarrowDelay"/> sonra başlar;
        /// <see cref="EaseTime"/> sn smoothstep. Kamerayı yerleştirir.
        /// </summary>
        public void Step(float aspect, string gesture, float dt)
        {
            string key = TeacherKey(teacher);
            Shot target = TargetFor(key, gesture, aspect);
            if (!_hasShot || key != _lastKey || Mathf.Abs(aspect - _lastAspect) > 1e-4f)
            {
                Snap(target);
            }
            else if (!target.Same(_to))
            {
                _from = _now;
                _to = target;
                _easeT = 0f;
                _delay = target.Fov < _now.Fov - 0.01f ? NarrowDelay : 0f;
            }
            else if (_delay > 0f)
            {
                _delay -= dt;
            }
            else
            {
                _easeT += dt;
            }
            _lastKey = key;
            _lastAspect = aspect;
            _now = _easeT >= EaseTime ? _to : Shot.Lerp(_from, _to, Smooth(_easeT / EaseTime));
            Place(_now);
        }

        /// <summary>Geçişsiz: jestin çekimine hemen geçer (düzenleme modu, önizlemeler).</summary>
        public void ApplyForAspect(float aspect, string gesture)
        {
            if (!composition)
            {
                ApplyForAspect(aspect);
                return;
            }
            string key = TeacherKey(teacher);
            Snap(TargetFor(key, gesture, aspect));
            _lastKey = key;
            _lastAspect = aspect;
            Place(_now);
        }

        private Shot TargetFor(string key, string gesture, float aspect)
        {
            if (_hasShot && key == _lastKey && gesture == _lastClip && Mathf.Abs(aspect - _lastAspect) < 1e-4f)
            {
                return _to;
            }
            _lastClip = gesture;
            return ForGesture(key, gesture, aspect);
        }

        private void Snap(Shot s)
        {
            _from = _to = _now = s;
            _easeT = EaseTime;
            _delay = 0f;
            _hasShot = true;
        }

        private void Place(Shot s)
        {
            if (_camera == null)
            {
                _camera = GetComponent<Camera>();
            }
            Transform root = teacher;
            Vector3 p = root != null ? root.TransformPoint(s.LocalPosition) : s.LocalPosition;
            Quaternion r = root != null ? root.rotation * Shot.LocalRotation : Shot.LocalRotation;
            transform.SetPositionAndRotation(p, r);
            _camera.fieldOfView = s.Fov;
        }

        private string CurrentGesture()
        {
            if (GestureOverride != null)
            {
                return GestureOverride;
            }
            if (_gestureRoot != teacher)
            {
                _gestureRoot = teacher;
                _gestures = teacher != null ? teacher.GetComponentInChildren<GestureController>() : null;
            }
            return _gestures != null ? _gestures.CurrentState : null;
        }

        public void ApplyForAspect(float aspect)
        {
            if (_camera == null)
            {
                _camera = GetComponent<Camera>();
            }
            Transform root = teacher;
            if (composition && TeacherKey(root) != null)
            {
                if (Application.isPlaying)
                {
                    Step(aspect, CurrentGesture(), Time.deltaTime);
                }
                else
                {
                    ApplyForAspect(aspect, CurrentGesture());
                }
                return;
            }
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
