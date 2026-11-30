using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// eyeBlinkLeft / eyeBlinkRight blendshape'leriyle rastgele aralıklı, doğal göz kırpma.
    /// İnsanlar dakikada ~15–20 kez göz kırpar; aralık varsayılan 2–6 sn, bazen çift kırpma.
    /// Blendshape'ler yoksa tek uyarı loglar ve hiçbir şey yapmaz.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class BlinkController : MonoBehaviour
    {
        private const string Tag = "BlinkController";
        private const int Left = 0;
        private const int Right = 1;

        [Tooltip("Boşsa searchRoot altındaki tüm SkinnedMeshRenderer'lar taranır.")]
        [SerializeField] private SkinnedMeshRenderer[] targetRenderers = new SkinnedMeshRenderer[0];

        [SerializeField] private Transform searchRoot;

        [Header("Aralık (sn)")]
        [Min(0.2f)] [SerializeField] private float minInterval = 2f;
        [Min(0.2f)] [SerializeField] private float maxInterval = 6f;
        [Range(0f, 1f)] [SerializeField] private float doubleBlinkChance = 0.15f;

        [Header("Kırpma eğrisi (sn)")]
        [Range(0.02f, 0.2f)] [SerializeField] private float closeDuration = 0.06f;
        [Range(0f, 0.2f)] [SerializeField] private float closedHold = 0.03f;
        [Range(0.04f, 0.4f)] [SerializeField] private float openDuration = 0.12f;
        [Range(0f, 1f)] [SerializeField] private float blinkWeight = 1f;

        private BlendShapeSet _shapes;
        private float _nextBlinkTime;
        private float _blinkStart = -1f;
        private bool _pendingDouble;

        public bool IsBlinking => _blinkStart >= 0f;

        private void Awake()
        {
            _shapes = BlendShapeSet.Find(
                new[] { TeacherNames.EyeBlinkLeft, TeacherNames.EyeBlinkRight },
                searchRoot != null ? searchRoot : transform,
                targetRenderers,
                this,
                Tag);
        }

        private void OnEnable()
        {
            ScheduleNext(Time.time);
        }

        /// <summary>Hemen bir kez göz kırpar (ör. bakış yönü değişirken doğal görünür).</summary>
        public void BlinkNow()
        {
            if (!IsBlinking)
            {
                _blinkStart = Time.time;
            }
        }

        private void LateUpdate()
        {
            if (_shapes == null || !_shapes.HasAny)
            {
                return;
            }

            float now = Time.time;
            if (!IsBlinking && now >= _nextBlinkTime)
            {
                _blinkStart = now;
            }

            float w = 0f;
            if (IsBlinking)
            {
                float elapsed = now - _blinkStart;
                float total = closeDuration + closedHold + openDuration;
                if (elapsed >= total)
                {
                    _blinkStart = -1f;
                    if (_pendingDouble)
                    {
                        _pendingDouble = false;
                        _nextBlinkTime = now + Random.Range(0.08f, 0.18f);
                    }
                    else
                    {
                        ScheduleNext(now);
                    }
                }
                else
                {
                    w = BlinkCurve(elapsed, closeDuration, closedHold, openDuration) * blinkWeight;
                }
            }

            if (_shapes.Has(Left))
            {
                _shapes.SetWeight01(Left, w);
            }
            if (_shapes.Has(Right))
            {
                _shapes.SetWeight01(Right, w);
            }
        }

        private void ScheduleNext(float now)
        {
            float lo = Mathf.Min(minInterval, maxInterval);
            float hi = Mathf.Max(minInterval, maxInterval);
            _nextBlinkTime = now + Random.Range(lo, hi);
            _pendingDouble = Random.value < doubleBlinkChance;
        }

        /// <summary>
        /// Kırpma eğrisi (0 = açık, 1 = kapalı): hızlı kapanma, kısa bekleme, daha yavaş açılma.
        /// </summary>
        public static float BlinkCurve(float elapsed, float close, float hold, float open)
        {
            if (elapsed <= 0f)
            {
                return 0f;
            }
            if (elapsed < close)
            {
                float x = elapsed / close;
                return x * x; // hızlanarak kapanır
            }
            elapsed -= close;
            if (elapsed < hold)
            {
                return 1f;
            }
            elapsed -= hold;
            if (elapsed < open)
            {
                float x = 1f - elapsed / open;
                return x * x * (3f - 2f * x); // yumuşak açılır
            }
            return 0f;
        }
    }
}
