using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Sıcak dinlenme yüzü ve jestlere göre mimik (mantık: <see cref="FaceMood"/>).
    ///
    /// - Dinlenmede sürekli hafif gülümseme (mouthSmileLeft/Right) ve göz kısma (eyeSquintLeft/Right);
    ///   değerler Inspector'dan ayarlanır.
    /// - GestureController'daki tek seferlik jest (greet, praise, think, encourage) veya dinleme
    ///   durumu ruh hâlini belirler; <see cref="SetMood"/> ile elle de tetiklenebilir.
    /// - VisemeDriver'ın o karedeki ağırlıklarına bakar: konuşurken gülümseme kısılır, mouthPress sıfırlanır.
    /// - Konuşurken yanak/göz çevresi ve kaş vurgusu (FaceMood) ile baş kemiğine küçük iniş/salınım eklenir
    ///   (Animator'ın yazdığı pozun üstüne, her kare yeniden; birikmez).
    /// - Göz kırpmaya dokunmaz (BlinkController). LateUpdate'te yazar: Animator'daki yüz eğrilerinin üzerine geçer.
    /// Blendshape'ler eksikse tek uyarı loglar ve o kanalları atlar.
    /// </summary>
    [DisallowMultipleComponent]
    [DefaultExecutionOrder(100)] // VisemeDriver'dan sonra: aynı karedeki vizem ağırlıklarını okur
    public sealed class FaceMoodController : MonoBehaviour
    {
        private const string Tag = "FaceMoodController";

        [Tooltip("Boşsa searchRoot altındaki tüm SkinnedMeshRenderer'lar taranır.")]
        [SerializeField] private SkinnedMeshRenderer[] targetRenderers = new SkinnedMeshRenderer[0];

        [SerializeField] private Transform searchRoot;

        [Tooltip("Boşsa aynı nesnede/çocuklarda aranır. Ruh hâli jestlerden okunur.")]
        [SerializeField] private GestureController gestures;

        [Tooltip("Boşsa aynı nesnede/çocuklarda aranır. Konuşurken gülümseme kısılır.")]
        [SerializeField] private VisemeDriver visemes;

        [Header("Dinlenme yüzü")]
        [Range(0f, 0.4f)] [SerializeField] private float restSmile = 0.2f;
        [Range(0f, 0.3f)] [SerializeField] private float restSquint = 0.08f;
        [Range(0f, 0.3f)] [SerializeField] private float restBrowInnerUp = 0.06f;

        [Header("Ruh hâlleri")]
        [Range(0f, 1f)] [SerializeField] private float greetSmile = 0.65f;
        [Range(0f, 1f)] [SerializeField] private float praiseSmile = 0.8f;
        [Range(0f, 1f)] [SerializeField] private float encourageSmile = 0.4f;
        [Range(0f, 1f)] [SerializeField] private float listenBrowInnerUp = 0.25f;
        [Range(0f, 1f)] [SerializeField] private float thinkPress = 0.3f;

        [Header("Geçiş ve konuşma")]
        [Range(0.02f, 1f)] [SerializeField] private float smoothTime = 0.18f;
        [Range(0f, 1f)] [SerializeField] private float talkingSmileScale = 0.45f;
        [Range(0f, 1f)] [SerializeField] private float talkingSmileCap = 0.3f;

        [Tooltip("Konuşurken baş mikro hareketi (vurguda hafif iniş, yavaş salınım).")]
        [SerializeField] private bool speechHeadMotion = true;

        [Tooltip("Çene kemiğini her karede bağlama (bind) pozunda tutar. Ağız vizem/mimik blendshape'leriyle oynar; " +
                 "Humanoid çene kası ağzı yana çekip gülümsemeyi asimetrik (sırıtma) gösterebiliyordu.")]
        [SerializeField] private bool lockJaw = true;

        [Tooltip("SetMood ile tetiklenen ruh hâlinin varsayılan süresi (sn).")]
        [Range(0.2f, 6f)] [SerializeField] private float defaultHold = 2f;

        private FaceMood _mood;
        private BlendShapeSet[] _channels;
        private Transform _head;
        private Transform _jaw;
        private Quaternion _jawRestLocal = Quaternion.identity;
        private FaceMood.Mood _manual = FaceMood.Mood.Rest;
        private float _manualUntil = -1f;

        public FaceMood Logic => _mood;

        public FaceMood.Mood CurrentMood { get; private set; }

        /// <summary>Son karede Animator'ın çeneyi bağlama pozundan saptırdığı açı (derece; kilitlemeden önce).</summary>
        public float JawDeviationDegrees { get; private set; }

        private void Awake()
        {
            _mood = new FaceMood(BuildSettings());
            if (gestures == null)
            {
                gestures = GetComponentInChildren<GestureController>();
            }
            if (visemes == null)
            {
                visemes = GetComponentInChildren<VisemeDriver>();
            }
            RebindShapes();
        }

        /// <summary>Model değişince blendshape eşlemesini yeniler.</summary>
        public void RebindShapes()
        {
            Transform root = searchRoot != null ? searchRoot : transform;
            _channels = new BlendShapeSet[FaceMood.ChannelCount];
            for (int i = 0; i < FaceMood.ChannelCount; i++)
            {
                _channels[i] = BlendShapeSet.Find(FaceMood.ShapeNames[i], root, targetRenderers, this, Tag);
            }
            _head = null;
            Animator anim = root.GetComponentInChildren<Animator>();
            if (anim != null && anim.isHuman)
            {
                _head = anim.GetBoneTransform(HumanBodyBones.Head);
            }
            if (_head == null)
            {
                _head = FindByName(root, "mixamorig:Head");
            }
            _jaw = anim != null && anim.isHuman ? anim.GetBoneTransform(HumanBodyBones.Jaw) : null;
            if (_jaw == null)
            {
                _jaw = FindByName(root, "mixamorig:Jaw");
            }
            if (_jaw != null)
            {
                _jawRestLocal = _jaw.parent != null &&
                                TryBindRotation(root, _jaw, out Quaternion jawBind) &&
                                TryBindRotation(root, _jaw.parent, out Quaternion parentBind)
                    ? Quaternion.Inverse(parentBind) * jawBind
                    : _jaw.localRotation;
            }
        }

        private static Transform FindByName(Transform root, string name)
        {
            foreach (Transform t in root.GetComponentsInChildren<Transform>(true))
            {
                if (t.name == name)
                {
                    return t;
                }
            }
            return null;
        }

        /// <summary>Kemiğin bağlama (bind) pozundaki dünya döndürmesi: deri ağının bindpose'undan.</summary>
        public static bool TryBindRotation(Transform root, Transform bone, out Quaternion rotation)
        {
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
                    rotation = Quaternion.LookRotation(fwd, up);
                    return true;
                }
            }
            rotation = Quaternion.identity;
            return false;
        }

        /// <summary>Çeneyi bağlama pozuna geri koyar (Animator'ın yazdığı pozun üstüne).</summary>
        private void WriteJaw()
        {
            if (_jaw == null)
            {
                return;
            }
            JawDeviationDegrees = Quaternion.Angle(_jaw.localRotation, _jawRestLocal);
            if (lockJaw)
            {
                _jaw.localRotation = _jawRestLocal;
            }
        }

        /// <summary>Ruh hâlini elle tetikler (hold sn sürer; 0 veya negatif = varsayılan süre).</summary>
        public void SetMood(FaceMood.Mood mood, float hold = 0f)
        {
            _manual = mood;
            _manualUntil = Time.time + (hold > 0f ? hold : defaultHold);
        }

        private FaceMood.Mood ResolveMood()
        {
            if (Time.time < _manualUntil)
            {
                return _manual;
            }
            if (gestures != null)
            {
                FaceMood.Mood m = FaceMood.MoodForGesture(gestures.CurrentOneShot);
                if (m != FaceMood.Mood.Rest)
                {
                    return m;
                }
                if (gestures.IsListening && !gestures.IsTalking)
                {
                    return FaceMood.Mood.Listen;
                }
            }
            return FaceMood.Mood.Rest;
        }

        private float SpeechOpenness()
        {
            if (visemes == null)
            {
                return 0f;
            }
            float max = 0f;
            for (int i = 1; i < TeacherNames.VisemeCount; i++) // 0 = sil
            {
                max = Mathf.Max(max, visemes.GetCurrentWeight(i));
            }
            return max;
        }

        private void LateUpdate()
        {
            if (_mood == null)
            {
                return;
            }
            CurrentMood = ResolveMood();
            _mood.Step(Time.deltaTime, CurrentMood, SpeechOpenness());
            WriteShapes();
            WriteHead();
            WriteJaw();
        }

        /// <summary>
        /// Ruh hâlini geçişsiz uygular ve blendshape'lere hemen yazar. Düzenleme modunda da çalışır
        /// (Update yokken: editör önizlemesi, CI ekran görüntüleri) ve model değiştiyse şekilleri yeniden bağlar.
        /// </summary>
        public void ApplyNow(FaceMood.Mood mood = FaceMood.Mood.Rest)
        {
            if (_mood == null)
            {
                _mood = new FaceMood(BuildSettings());
            }
            RebindShapes();
            _mood.Snap(mood);
            CurrentMood = mood;
            WriteShapes();
            WriteJaw();
        }

        /// <summary>
        /// Oyundaki gibi bir adım ilerletir (yumuşak geçişler) ve hemen yazar. Düzenleme modunda kare kare
        /// önizleme (CI videosu) için; önce bir kez <see cref="ApplyNow"/> çağrılıp şekiller bağlanmalı.
        /// </summary>
        public void StepNow(float deltaTime, FaceMood.Mood mood, float speechOpenness)
        {
            if (_mood == null)
            {
                ApplyNow(mood);
                return;
            }
            CurrentMood = mood;
            _mood.Step(deltaTime, mood, speechOpenness);
            WriteShapes();
            WriteHead();
            WriteJaw();
        }

        /// <summary>Konuşma baş hareketini (FaceMood.HeadPitch/Yaw/Roll) öğretmen eksenlerinde başa ekler.</summary>
        private void WriteHead()
        {
            if (!speechHeadMotion || _head == null || _mood == null)
            {
                return;
            }
            Transform b = transform;
            Quaternion q = Quaternion.AngleAxis(_mood.HeadYaw, b.up) * Quaternion.AngleAxis(_mood.HeadPitch, b.right) *
                           Quaternion.AngleAxis(_mood.HeadRoll, b.forward);
            _head.rotation = q * _head.rotation;
        }

        private void WriteShapes()
        {
            if (_channels == null)
            {
                return;
            }
            for (int i = 0; i < FaceMood.ChannelCount; i++)
            {
                BlendShapeSet set = _channels[i];
                float w = _mood.Get((FaceMood.Channel)i);
                for (int j = 0; j < set.Count; j++)
                {
                    if (set.Has(j))
                    {
                        set.SetWeight01(j, w);
                    }
                }
            }
        }

        private FaceMood.Settings BuildSettings()
        {
            return new FaceMood.Settings
            {
                RestSmile = restSmile,
                RestSquint = restSquint,
                RestBrowInnerUp = restBrowInnerUp,
                GreetSmile = greetSmile,
                PraiseSmile = praiseSmile,
                EncourageSmile = encourageSmile,
                ListenBrowInnerUp = listenBrowInnerUp,
                ThinkPress = thinkPress,
                SmoothTime = smoothTime,
                TalkingSmileScale = talkingSmileScale,
                TalkingSmileCap = talkingSmileCap,
            };
        }

        private void OnValidate()
        {
            // Oyun sırasında Inspector'dan değiştirilen değerler hemen geçerli olsun.
            if (_mood != null)
            {
                FaceMood.Settings s = _mood.Config;
                FaceMood.Settings n = BuildSettings();
                s.RestSmile = n.RestSmile;
                s.RestSquint = n.RestSquint;
                s.RestBrowInnerUp = n.RestBrowInnerUp;
                s.GreetSmile = n.GreetSmile;
                s.PraiseSmile = n.PraiseSmile;
                s.EncourageSmile = n.EncourageSmile;
                s.ListenBrowInnerUp = n.ListenBrowInnerUp;
                s.ThinkPress = n.ThinkPress;
                s.SmoothTime = n.SmoothTime;
                s.TalkingSmileScale = n.TalkingSmileScale;
                s.TalkingSmileCap = n.TalkingSmileCap;
            }
        }
    }
}
