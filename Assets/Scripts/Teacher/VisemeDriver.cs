using System.Collections.Generic;
using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Ses çalma zamanına (AudioSource.time) göre 15 vizem blendshape'ini sürer.
    /// Paketteki kod "aa" -> blendshape "viseme_aa". Eksik blendshape'ler uyarıyla atlanır.
    ///
    /// LateUpdate'te yazar; böylece Animator'ın (ör. praise/greet içindeki gülümseme) üzerine geçer.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class VisemeDriver : MonoBehaviour
    {
        private const string Tag = "VisemeDriver";

        [Tooltip("Repliğin çalındığı ses kaynağı. Zamanlama bunun .time değerine göredir.")]
        [SerializeField] private AudioSource audioSource;

        [Tooltip("Boşsa searchRoot altındaki tüm SkinnedMeshRenderer'lar taranır (baş, dişler, dil).")]
        [SerializeField] private SkinnedMeshRenderer[] targetRenderers = new SkinnedMeshRenderer[0];

        [Tooltip("Blendshape aramasının kökü. Boşsa bu nesne.")]
        [SerializeField] private Transform searchRoot;

        [Header("Ağırlık (kılavuz: %60–90)")]
        [Range(0f, 1f)] [SerializeField] private float minWeight = VisemeTimeline.DefaultMinWeight;
        [Range(0f, 1f)] [SerializeField] private float maxWeight = VisemeTimeline.DefaultMaxWeight;

        [Header("Zamanlama")]
        [Tooltip("Komşu vizemler arası yumuşak geçiş süresi (sn).")]
        [Range(0.01f, 0.3f)] [SerializeField] private float blendTime = VisemeTimeline.DefaultBlendTime;

        [Tooltip("Ses çıkış gecikmesi telafisi (sn). Pozitif değer ağzı sese göre geciktirir (bazı Android cihazlarda gerekli).")]
        [Range(-0.3f, 0.3f)] [SerializeField] private float audioLatency;

        [Tooltip("Ses durunca ağzın nötre dönme süresi (sn).")]
        [Range(0.01f, 0.5f)] [SerializeField] private float releaseTime = 0.12f;

        private readonly float[] _target = new float[TeacherNames.VisemeCount];
        private readonly float[] _current = new float[TeacherNames.VisemeCount];
        private BlendShapeSet _shapes;
        private VisemeTimeline _timeline;
        private readonly WarnOnce _warn = new WarnOnce();

        public AudioSource AudioSource
        {
            get => audioSource;
            set => audioSource = value;
        }

        public VisemeTimeline Timeline => _timeline;

        /// <summary>Son karede uygulanan ağırlıklar (0..1), salt okunur kopya için.</summary>
        public float GetCurrentWeight(int visemeIndex) => _current[visemeIndex];

        private void Awake()
        {
            RebindShapes();
        }

        /// <summary>Model değiştiğinde (ör. yeni görünüm takıldığında) blendshape eşlemesini yeniler.</summary>
        public void RebindShapes()
        {
            _shapes = BlendShapeSet.Find(
                TeacherNames.VisemeBlendShapes,
                searchRoot != null ? searchRoot : transform,
                targetRenderers,
                this,
                Tag);
        }

        /// <summary>Yeni repliğin vizem listesini yükler. Ses çalmaya başlatıldığında sürmeye başlar.</summary>
        public void SetCues(IReadOnlyList<VisemeCue> cues)
        {
            _timeline = new VisemeTimeline(cues, minWeight, maxWeight, blendTime);
        }

        public void SetPacket(TeacherPacket packet)
        {
            SetCues(packet?.visemes);
        }

        /// <summary>Vizem listesini bırakır; ağız nötre döner.</summary>
        public void Clear()
        {
            _timeline = null;
        }

        private void LateUpdate()
        {
            if (_shapes == null || !_shapes.HasAny)
            {
                return;
            }

            bool playing = _timeline != null && audioSource != null && audioSource.isPlaying;

            if (_timeline != null && audioSource == null)
            {
                _warn.Warn("no-audio", $"[{Tag}] AudioSource atanmamış; vizemler sürülemiyor.", this);
            }

            if (playing)
            {
                _timeline.Sample(audioSource.time - audioLatency, _target);
                for (int i = 0; i < _current.Length; i++)
                {
                    _current[i] = _target[i];
                }
            }
            else
            {
                // Ses yokken/durunca ağızı yumuşakça nötre (tüm vizemler 0) döndür.
                float step = Time.deltaTime / Mathf.Max(0.01f, releaseTime);
                for (int i = 0; i < _current.Length; i++)
                {
                    _current[i] = Mathf.MoveTowards(_current[i], 0f, step);
                }
            }

            for (int i = 0; i < _current.Length; i++)
            {
                if (_shapes.Has(i))
                {
                    _shapes.SetWeight01(i, _current[i]);
                }
            }
        }

        private void OnValidate()
        {
            if (maxWeight < minWeight)
            {
                maxWeight = minWeight;
            }
        }
    }
}
