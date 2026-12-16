using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Göz kemiklerini iki hedefe döndürür (kılavuz bölüm 5 ve 7):
    ///  - "student": doğrudan kameraya (öğrenciye bakış).
    ///  - "board":   izleyiciye göre sola ve biraz aşağı (öğretmenin kendi sağı; tahta ekranda solda).
    /// Dönüş, gözün dinlenme yönüne göre maxAngle (20–25°) ile sınırlanır.
    ///
    /// Kemikler önce Humanoid eşlemesinden (HumanBodyBones.LeftEye/RightEye), yoksa adla
    /// (<see cref="TeacherNames.LeftEyeBoneNames"/>) aranır. Bulunamazsa uyarı loglanır ve bileşen boşta kalır.
    /// Animator'dan sonra çalışması için LateUpdate kullanır.
    ///
    /// Faz 4c: baş da öğrenciye döner. Jest klibinin baş pozu korunur; yüz yönü kameradan
    /// <see cref="headDeadZone"/>'dan fazla saparsa fazlasının <see cref="headWeight"/> kadarı boyun ve başa
    /// dağıtılarak geri alınır (küçük baş hareketleri, konuşma vurguları olduğu gibi kalır). point_board sırasında
    /// bakış kendiliğinden tahtaya gider ve baş klipteki gibi tahtaya döner; nod ve think'te baş kendi hareketini yapar
    /// (gözler yine öğrencide).
    ///
    /// Faz 7: sahnede gerçek tahta (<see cref="TeacherBoard"/>) varsa "board" yönü tahtada gösterilen noktadır
    /// (yaw/pitch yalnızca tahta yokken). point_board'da bakış yalnız klibin tahtaya döndüğü bölümde
    /// (<see cref="TeacherBoard.LookStart"/>..<see cref="TeacherBoard.LookEnd"/>) tahtadadır; sonra baş ve gözler
    /// öğrenciye döner (el hâlâ tahtayı gösterirken).
    /// </summary>
    [DisallowMultipleComponent]
    [DefaultExecutionOrder(50)] // Animator'dan sonra, FaceMoodController'ın konuşma baş hareketinden önce
    public sealed class GazeController : MonoBehaviour
    {
        private const string Tag = "GazeController";

        [Tooltip("Humanoid göz kemiklerini bulmak için (isteğe bağlı).")]
        [SerializeField] private Animator animator;

        [Tooltip("Boşsa otomatik bulunur.")]
        [SerializeField] private Transform leftEye;

        [SerializeField] private Transform rightEye;

        [Tooltip("Öğrenci = bu kamera. Boşsa Camera.main.")]
        [SerializeField] private Camera studentCamera;

        [Header("Sınırlar (kılavuz: 20–25°)")]
        [Range(5f, 25f)] [SerializeField] private float maxAngle = 25f;

        [Header("Tahta yönü (öğrenci yönüne göre)")]
        [Tooltip("İzleyiciye göre sola dönüş (derece). Öğretmenin kendi sağına denk gelir.")]
        [Range(0f, 25f)] [SerializeField] private float boardYaw = 20f;

        [Tooltip("Aşağı bakış (derece).")]
        [Range(0f, 20f)] [SerializeField] private float boardPitch = 8f;

        [Header("Hareket")]
        [Tooltip("Bakış değişiminin zaman sabiti (sn). Gözler hızlı (sakkadik) hareket eder.")]
        [Range(0.01f, 0.5f)] [SerializeField] private float shiftTime = 0.06f;

        [Header("Baş (Faz 4c)")]
        [Tooltip("Baş da öğrenciye döner (jest sırasında göz teması).")]
        [SerializeField] private bool aimHead = true;

        [Tooltip("Boş bırakılırsa aynı nesnede/çocuklarda aranır; point_board, nod, think buradan okunur.")]
        [SerializeField] private GestureController gestures;

        [Tooltip("Yüz yönünün kameradan bu kadar sapması (derece) serbest: klibin küçük baş hareketleri kalır.")]
        [Range(0f, 20f)] [SerializeField] private float headDeadZone = 5f;

        [Tooltip("Ölü bölgeyi aşan sapmanın geri alınan oranı.")]
        [Range(0f, 1f)] [SerializeField] private float headWeight = 0.8f;

        [Tooltip("Başa uygulanan en büyük düzeltme (derece).")]
        [Range(0f, 45f)] [SerializeField] private float headMaxCorrection = 30f;

        [Tooltip("Düzeltmenin boyna düşen payı (kalanı baş).")]
        [Range(0f, 1f)] [SerializeField] private float neckShare = 0.35f;

        [Tooltip("Öğrenciye bakarken başın yana yatıklığının (roll) geri alınan oranı; yatık baş ağzı eğik, " +
                 "gülümsemeyi sırıtma gibi gösterir (Faz 4d).")]
        [Range(0f, 1f)] [SerializeField] private float headLevelRoll = 0.75f;

        [Tooltip("Yatıklık düzeltmesinin en büyük değeri (derece).")]
        [Range(0f, 20f)] [SerializeField] private float headLevelMax = 10f;

        [Tooltip("Baş düzeltmesinin açılıp kapanma zaman sabiti (sn; jest değişince).")]
        [Range(0.01f, 1f)] [SerializeField] private float headBlendTime = 0.25f;

        private readonly WarnOnce _warn = new WarnOnce();
        private EyeState _left;
        private EyeState _right;
        private string _target = TeacherNames.GazeStudent;
        private Transform _characterRoot;
        private bool _initialized;
        private Transform _head;
        private Transform _neck;
        private Vector3 _headLocalForward;
        private Vector3 _headLocalUp;
        private float _headBlend = 1f;
        private BlinkController _blink;
        private float _lastShiftBlink = -10f;

        public string CurrentTarget => _target;

        public bool HasEyes => _left != null || _right != null;

        public bool HasHead => _head != null;

        /// <summary>Son karede bakışın gittiği hedef (paket hedefi veya point_board sırasında tahta).</summary>
        public string EffectiveTarget { get; private set; } = TeacherNames.GazeStudent;

        private sealed class EyeState
        {
            public Transform Bone;
            public Quaternion RestLocalRotation;
            public Vector3 LocalForwardAxis; // kemik uzayında "ileri"
            public Vector3 CurrentParentDir; // ebeveyn uzayında yumuşatılmış bakış yönü
        }

        private void Start()
        {
            EnsureInit();
        }

        private void EnsureInit()
        {
            if (_initialized)
            {
                return;
            }
            _initialized = true;
            if (gestures == null)
            {
                gestures = GetComponentInChildren<GestureController>();
            }
            if (animator == null)
            {
                animator = GetComponentInChildren<Animator>();
            }
            _characterRoot = animator != null ? animator.transform : transform;

            if (leftEye == null)
            {
                leftEye = FindEye(HumanBodyBones.LeftEye, TeacherNames.LeftEyeBoneNames);
            }
            if (rightEye == null)
            {
                rightEye = FindEye(HumanBodyBones.RightEye, TeacherNames.RightEyeBoneNames);
            }

            _left = CreateEye(leftEye);
            _right = CreateEye(rightEye);
            if (animator != null && animator.isHuman && animator.avatar != null)
            {
                _head = animator.GetBoneTransform(HumanBodyBones.Head);
                _neck = animator.GetBoneTransform(HumanBodyBones.Neck);
            }
            if (_head != null)
            {
                _headLocalForward = (Quaternion.Inverse(BindRotation(_head)) * _characterRoot.forward).normalized;
                _headLocalUp = (Quaternion.Inverse(BindRotation(_head)) * _characterRoot.up).normalized;
            }

            if (!HasEyes)
            {
                Debug.LogWarning(
                    $"[{Tag}] Göz kemikleri bulunamadı (Humanoid LeftEye/RightEye veya {string.Join(", ", TeacherNames.LeftEyeBoneNames)} ...). Bakış devre dışı.",
                    this);
            }
            else if (_left == null || _right == null)
            {
                Debug.LogWarning($"[{Tag}] Yalnızca bir göz kemiği bulundu ({(_left != null ? "sol" : "sağ")}).", this);
            }
        }

        /// <summary>Paketteki "to" değeriyle bakış hedefini değiştirir ("student" / "board").</summary>
        public bool LookAt(string target)
        {
            if (!TeacherNames.IsGazeTarget(target))
            {
                _warn.Warn("target:" + target, $"[{Tag}] Bilinmeyen bakış hedefi \"{target}\", yok sayıldı.", this);
                return false;
            }
            _target = target;
            return true;
        }

        public void LookAtStudent() => LookAt(TeacherNames.GazeStudent);

        public void LookAtBoard() => LookAt(TeacherNames.GazeBoard);

        private void LateUpdate()
        {
            StepNow(Time.deltaTime, gestures != null ? gestures.CurrentOneShot : null,
                gestures != null ? gestures.CurrentNormalizedTime : -1f);
        }

        /// <summary>
        /// Jest sırasında bakış tahtada mı? point_board'da yalnız tahtaya bakış bölümünde
        /// (<paramref name="normalizedTime"/> &lt; 0: bilinmiyor → tüm jest boyunca).
        /// </summary>
        public static bool GestureLooksAtBoard(string gesture, float normalizedTime)
        {
            if (gesture != TeacherNames.PointBoard)
            {
                return false;
            }
            return normalizedTime < 0f || (normalizedTime >= TeacherBoard.LookStart && normalizedTime <= TeacherBoard.LookEnd);
        }

        /// <summary>Jest başı kendisi mi yönetir (baş öğrenciye çevrilmez)?</summary>
        private static bool GestureOwnsHead(string gesture, float normalizedTime) =>
            gesture == TeacherNames.Nod || gesture == TeacherNames.Think ||
            (gesture == TeacherNames.PointBoard && (normalizedTime < 0f || normalizedTime <= TeacherBoard.LookEnd));

        /// <summary>
        /// Bir kare: önce baş, sonra gözler. <paramref name="gesture"/>: o an oynayan tek seferlik jest (yoksa null).
        /// Düzenleme modundaki önizlemeler de bunu çağırır (LateUpdate orada çalışmaz).
        /// </summary>
        public void StepNow(float deltaTime, string gesture, float normalizedTime = -1f)
        {
            EnsureInit();
            bool board = _target == TeacherNames.GazeBoard || GestureLooksAtBoard(gesture, normalizedTime);
            string effective = board ? TeacherNames.GazeBoard : TeacherNames.GazeStudent;
            if (effective != EffectiveTarget && Application.isPlaying)
            {
                // Faz 7: büyük bakış değişiminde (öğrenci ↔ tahta) insanlar çoğu zaman göz kırpar
                if (_blink == null)
                {
                    _blink = GetComponentInChildren<BlinkController>();
                }
                if (_blink != null && Time.time - _lastShiftBlink > 1.2f)
                {
                    _blink.BlinkNow();
                    _lastShiftBlink = Time.time;
                }
            }
            EffectiveTarget = effective;

            float want = aimHead && !board && !GestureOwnsHead(gesture, normalizedTime) ? 1f : 0f;
            float kb = 1f - Mathf.Exp(-Mathf.Max(0f, deltaTime) / Mathf.Max(0.001f, headBlendTime));
            _headBlend = Mathf.Lerp(_headBlend, want, kb);
            AimHead(_headBlend);

            if (!HasEyes)
            {
                return;
            }
            float k = 1f - Mathf.Exp(-Mathf.Max(0f, deltaTime) / Mathf.Max(0.001f, shiftTime));
            UpdateEye(_left, k);
            UpdateEye(_right, k);
        }

        /// <summary>Bakış ve baş düzeltmesini hemen hedefe oturtur (önizleme karesi).</summary>
        public void SettleNow(string gesture, float normalizedTime = -1f)
        {
            EnsureInit();
            bool board = _target == TeacherNames.GazeBoard || GestureLooksAtBoard(gesture, normalizedTime);
            _headBlend = aimHead && !board && !GestureOwnsHead(gesture, normalizedTime) ? 1f : 0f;
            StepNow(10f, gesture, normalizedTime);
        }

        private void AimHead(float blend)
        {
            if (_head == null || blend < 1e-3f)
            {
                return;
            }
            Vector3 eyes = EyeMidpoint();
            Vector3 face = _head.rotation * _headLocalForward;
            Vector3 toStudent = StudentDirection(eyes);
            Quaternion corr = HeadCorrection(face, toStudent, headWeight * blend, headDeadZone, headMaxCorrection);
            if (corr != Quaternion.identity)
            {
                Quaternion headWorld = _head.rotation;
                if (_neck != null && neckShare > 0f)
                {
                    _neck.rotation = Quaternion.Slerp(Quaternion.identity, corr, neckShare) * _neck.rotation;
                }
                _head.rotation = corr * headWorld;
            }
            face = _head.rotation * _headLocalForward;
            Quaternion level = RollCorrection(face, _head.rotation * _headLocalUp, _characterRoot.up,
                headLevelRoll * blend, headLevelMax);
            _head.rotation = level * _head.rotation;
        }

        /// <summary>
        /// Yatıklık düzeltmesi (dünya döndürmesi, yüz ekseni çevresinde): başın yukarısı <paramref name="up"/>
        /// ile dikeyin yüz eksenine dik düzlemdeki açısının <paramref name="weight"/> kadarı (en çok
        /// <paramref name="maxCorrection"/>) geri alınır. Baş eğimi (pitch) ve sapması (yaw) değişmez.
        /// </summary>
        public static Quaternion RollCorrection(Vector3 face, Vector3 up, Vector3 worldUp, float weight,
            float maxCorrection)
        {
            if (face.sqrMagnitude < 1e-8f || weight <= 0f)
            {
                return Quaternion.identity;
            }
            Vector3 a = Vector3.ProjectOnPlane(up, face);
            Vector3 b = Vector3.ProjectOnPlane(worldUp, face);
            if (a.sqrMagnitude < 1e-8f || b.sqrMagnitude < 1e-8f)
            {
                return Quaternion.identity;
            }
            float roll = Vector3.SignedAngle(a, b, face);
            float corr = Mathf.Clamp(roll * Mathf.Clamp01(weight), -maxCorrection, maxCorrection);
            return Mathf.Abs(corr) < 1e-3f ? Quaternion.identity : Quaternion.AngleAxis(corr, face);
        }

        /// <summary>
        /// Baş düzeltmesi (dünya döndürmesi): <paramref name="face"/> ile <paramref name="toTarget"/> arasındaki açı
        /// <paramref name="deadZone"/>'u aşıyorsa, fazlasının <paramref name="weight"/> kadarı (en çok
        /// <paramref name="maxCorrection"/>) en kısa yoldan geri alınır.
        /// </summary>
        public static Quaternion HeadCorrection(Vector3 face, Vector3 toTarget, float weight, float deadZone,
            float maxCorrection)
        {
            if (face.sqrMagnitude < 1e-8f || toTarget.sqrMagnitude < 1e-8f || weight <= 0f)
            {
                return Quaternion.identity;
            }
            float angle = Vector3.Angle(face, toTarget);
            if (angle <= deadZone || angle < 1e-3f)
            {
                return Quaternion.identity;
            }
            float corr = Mathf.Min((angle - deadZone) * Mathf.Clamp01(weight), maxCorrection);
            return Quaternion.Slerp(Quaternion.identity, Quaternion.FromToRotation(face, toTarget), corr / angle);
        }

        private Vector3 EyeMidpoint()
        {
            if (_left != null && _right != null)
            {
                return 0.5f * (_left.Bone.position + _right.Bone.position);
            }
            if (_left != null)
            {
                return _left.Bone.position;
            }
            if (_right != null)
            {
                return _right.Bone.position;
            }
            return _head.position;
        }

        private Vector3 StudentDirection(Vector3 from)
        {
            Camera cam = studentCamera != null ? studentCamera : Camera.main;
            if (cam == null)
            {
                return _characterRoot.forward;
            }
            Vector3 d = cam.transform.position - from;
            return d.sqrMagnitude < 1e-6f ? _characterRoot.forward : d.normalized;
        }

        /// <summary>
        /// Kemiğin bağlama (dinlenme) pozundaki dünya döndürmesi: deri bağlamasının bindpose'undan (önizlemede o an
        /// örneklenmiş pozdan bağımsız). Kemik hiçbir deride yoksa o anki döndürme.
        /// </summary>
        private Quaternion BindRotation(Transform bone)
        {
            Transform root = _characterRoot != null ? _characterRoot : transform;
            foreach (SkinnedMeshRenderer smr in root.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (smr.sharedMesh == null)
                {
                    continue;
                }
                Transform[] bones = smr.bones;
                Matrix4x4[] binds = smr.sharedMesh.bindposes;
                for (int i = 0; i < bones.Length && i < binds.Length; i++)
                {
                    if (bones[i] != bone)
                    {
                        continue;
                    }
                    Matrix4x4 m = smr.transform.localToWorldMatrix * binds[i].inverse;
                    Vector3 fwd = m.GetColumn(2);
                    Vector3 up = m.GetColumn(1);
                    if (fwd.sqrMagnitude < 1e-10f || up.sqrMagnitude < 1e-10f)
                    {
                        break;
                    }
                    return Quaternion.LookRotation(fwd, up);
                }
            }
            return bone.rotation;
        }

        private void UpdateEye(EyeState eye, float smoothing)
        {
            if (eye == null || eye.Bone == null)
            {
                return;
            }

            Transform parent = eye.Bone.parent;
            Quaternion parentRot = parent != null ? parent.rotation : Quaternion.identity;
            Quaternion baseWorldRot = parentRot * eye.RestLocalRotation;
            Vector3 baseForward = baseWorldRot * eye.LocalForwardAxis;

            Vector3 desired = ComputeTargetDirection(eye.Bone.position);
            desired = ClampDirection(baseForward, desired, maxAngle);

            Vector3 desiredParent = Quaternion.Inverse(parentRot) * desired;
            eye.CurrentParentDir = Vector3.Slerp(eye.CurrentParentDir, desiredParent, smoothing).normalized;

            Vector3 worldDir = parentRot * eye.CurrentParentDir;
            eye.Bone.rotation = Quaternion.FromToRotation(baseForward, worldDir) * baseWorldRot;
        }

        private Vector3 ComputeTargetDirection(Vector3 eyePosition)
        {
            Vector3 up = _characterRoot.up;
            Vector3 studentDir;

            Camera cam = studentCamera != null ? studentCamera : Camera.main;
            if (cam != null)
            {
                studentDir = (cam.transform.position - eyePosition).normalized;
                if (studentDir.sqrMagnitude < 1e-6f)
                {
                    studentDir = _characterRoot.forward;
                }
            }
            else
            {
                _warn.Warn("no-camera", $"[{Tag}] Kamera yok (studentCamera / Camera.main); öğrenci yönü olarak karakterin önü kullanılıyor.", this);
                studentDir = _characterRoot.forward;
            }

            if (EffectiveTarget != TeacherNames.GazeBoard)
            {
                return studentDir;
            }
            TeacherBoard board = TeacherBoard.Active;
            if (board != null)
            {
                Vector3 d = board.PointWorld - eyePosition;
                if (d.sqrMagnitude > 1e-6f)
                {
                    return d.normalized;
                }
            }
            return ComputeBoardDirection(studentDir, up, boardYaw, boardPitch);
        }

        /// <summary>
        /// Öğrenci yönünden tahta yönünü hesaplar: <paramref name="up"/> çevresinde +yaw (öğretmenin sağına =
        /// kameradan bakan izleyicinin soluna), ardından öğretmenin sağ ekseni çevresinde +pitch (aşağı).
        /// </summary>
        public static Vector3 ComputeBoardDirection(Vector3 studentDir, Vector3 up, float yawDegrees, float pitchDegrees)
        {
            Vector3 right = Vector3.Cross(up, studentDir);
            if (right.sqrMagnitude < 1e-6f)
            {
                return studentDir;
            }
            right.Normalize();
            Vector3 pitched = Quaternion.AngleAxis(pitchDegrees, right) * studentDir;
            return (Quaternion.AngleAxis(yawDegrees, up) * pitched).normalized;
        }

        /// <summary><paramref name="dir"/> yönünü <paramref name="baseForward"/> etrafında en fazla maxDegrees'lik koniye sınırlar.</summary>
        public static Vector3 ClampDirection(Vector3 baseForward, Vector3 dir, float maxDegrees)
        {
            if (dir.sqrMagnitude < 1e-8f)
            {
                return baseForward.normalized;
            }
            float angle = Vector3.Angle(baseForward, dir);
            if (angle <= maxDegrees)
            {
                return dir.normalized;
            }
            return Vector3.RotateTowards(baseForward.normalized, dir.normalized, maxDegrees * Mathf.Deg2Rad, 0f).normalized;
        }

        private EyeState CreateEye(Transform bone)
        {
            if (bone == null)
            {
                return null;
            }

            // Bind/rest pozunda gözler karakterin önüne bakar; kemiğin yerel "ileri" eksenini buradan çıkarırız
            // (bindpose'tan: önizlemede ilk çağrı örneklenmiş bir jest pozunda olabilir).
            Vector3 forwardWorld = _characterRoot.forward;
            return new EyeState
            {
                Bone = bone,
                RestLocalRotation = bone.localRotation,
                LocalForwardAxis = (Quaternion.Inverse(BindRotation(bone)) * forwardWorld).normalized,
                CurrentParentDir = bone.parent != null
                    ? (Quaternion.Inverse(bone.parent.rotation) * forwardWorld).normalized
                    : forwardWorld,
            };
        }

        private Transform FindEye(HumanBodyBones humanBone, string[] names)
        {
            if (animator != null && animator.isHuman && animator.avatar != null)
            {
                Transform t = animator.GetBoneTransform(humanBone);
                if (t != null)
                {
                    return t;
                }
            }

            Transform root = _characterRoot != null ? _characterRoot : transform;
            foreach (string name in names)
            {
                Transform t = FindDeep(root, name);
                if (t != null)
                {
                    return t;
                }
            }
            return null;
        }

        private static Transform FindDeep(Transform parent, string name)
        {
            if (parent.name == name)
            {
                return parent;
            }
            for (int i = 0; i < parent.childCount; i++)
            {
                Transform found = FindDeep(parent.GetChild(i), name);
                if (found != null)
                {
                    return found;
                }
            }
            return null;
        }
    }
}
