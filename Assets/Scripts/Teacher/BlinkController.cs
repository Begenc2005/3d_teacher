using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// eyeBlinkLeft / eyeBlinkRight blendshape'leriyle rastgele aralıklı, doğal göz kırpma.
    /// İnsanlar dakikada ~15–20 kez göz kırpar; aralık varsayılan 2–6 sn, bazen çift kırpma.
    /// İki göz her zaman aynı karede, aynı ağırlıkla kırpılır (tek bir ağırlık hesaplanır ve
    /// <see cref="ApplyBlink"/> ile iki şekle birlikte yazılır; tek göz kırpma yoktur).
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

        /// <summary>Son karede iki göze yazılan ortak ağırlık (0 = açık, 1 = kapalı).</summary>
        public float CurrentWeight { get; private set; }

        private void Awake()
        {
            RebindShapes();
        }

        /// <summary>Şekilleri yeniden bulur (model değişince ya da testlerde).</summary>
        public void RebindShapes()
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
            BlinkNow(Time.time);
        }

        /// <summary>Verilen zamanda bir kez göz kırpmayı başlatır.</summary>
        public void BlinkNow(float now)
        {
            if (!IsBlinking)
            {
                _blinkStart = now;
            }
        }

        private void LateUpdate()
        {
            Tick(Time.time);
        }

        /// <summary>Bir kare ilerletir ve ortak ağırlığı iki göze birlikte yazar.</summary>
        public void Tick(float now)
        {
            if (_shapes == null || !_shapes.HasAny)
            {
                return;
            }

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

            CurrentWeight = w;
            ApplyBlink(_shapes, w);
        }

        /// <summary>
        /// Tek ağırlığı iki göze birlikte yazar (sıra: eyeBlinkLeft, eyeBlinkRight). Göz kırpma
        /// başka hiçbir yerde tek göze yazılmaz.
        /// </summary>
        public static void ApplyBlink(BlendShapeSet shapes, float weight01)
        {
            if (shapes == null)
            {
                return;
            }
            if (shapes.Has(Left))
            {
                shapes.SetWeight01(Left, weight01);
            }
            if (shapes.Has(Right))
            {
                shapes.SetWeight01(Right, weight01);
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
