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
    /// </summary>
    [DisallowMultipleComponent]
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

        private readonly WarnOnce _warn = new WarnOnce();
        private EyeState _left;
        private EyeState _right;
        private string _target = TeacherNames.GazeStudent;
        private Transform _characterRoot;

        public string CurrentTarget => _target;

        public bool HasEyes => _left != null || _right != null;

        private sealed class EyeState
        {
            public Transform Bone;
            public Quaternion RestLocalRotation;
            public Vector3 LocalForwardAxis; // kemik uzayında "ileri"
            public Vector3 CurrentParentDir; // ebeveyn uzayında yumuşatılmış bakış yönü
        }

        private void Start()
        {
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
            if (!HasEyes)
            {
                return;
            }

            float k = 1f - Mathf.Exp(-Time.deltaTime / Mathf.Max(0.001f, shiftTime));
            UpdateEye(_left, k);
            UpdateEye(_right, k);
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

            return _target == TeacherNames.GazeBoard
                ? ComputeBoardDirection(studentDir, up, boardYaw, boardPitch)
                : studentDir;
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

            // Bind/rest pozunda gözler karakterin önüne bakar; kemiğin yerel "ileri" eksenini buradan çıkarırız.
            Vector3 forwardWorld = _characterRoot.forward;
            return new EyeState
            {
                Bone = bone,
                RestLocalRotation = bone.localRotation,
                LocalForwardAxis = (Quaternion.Inverse(bone.rotation) * forwardWorld).normalized,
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
