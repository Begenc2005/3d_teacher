using System.Collections.Generic;
using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Animator'daki klipleri adıyla tetikler (kılavuz bölüm 6).
    ///
    /// Beklenen Animator Controller yapısı (durum adları = klip adları):
    ///  - "Base Layer": varsayılan durum idle_breathe (döngü). Her zaman çalışır.
    ///  - "Gestures" katmanı (Override, tercihen üst gövde maskesi): talk_1, talk_2, talk_3, listen,
    ///    greet, point_board, explain, think, nod, praise, encourage durumları. Geçişler gerekmez;
    ///    bu bileşen CrossFade ile kendisi geçer ve katman ağırlığını yönetir.
    /// "Gestures" katmanı yoksa her şey taban katmanda oynatılır ve boşta idle_breathe'e dönülür.
    ///
    /// Öncelik: tek seferlik jest &gt; konuşma döngüsü (talk_1/2/3) &gt; listen &gt; boşta (yalnız idle_breathe).
    /// Animator, controller veya durum eksikse uyarı loglanır, çökmez.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class GestureController : MonoBehaviour
    {
        private const string Tag = "GestureController";

        /// <summary>Bir jestin "takılı kaldığını" varsaymadan önce beklenecek en uzun süre (sn).</summary>
        private const float OneShotTimeout = 12f;

        [SerializeField] private Animator animator;

        [SerializeField] private string gestureLayerName = TeacherNames.GestureLayer;

        [Tooltip("Durumlar arası geçiş süresi (sn); kılavuz: 0,25–0,4.")]
        [Range(0f, 1f)] [SerializeField] private float crossFadeTime = 0.3f;

        [Tooltip("Jest katmanının açılıp kapanma süresi (sn); ağırlık smoothstep eğrisiyle (yumuşak başlar, yumuşak biter).")]
        [Range(0.01f, 1f)] [SerializeField] private float layerFadeTime = 0.35f;

        [Tooltip("talk_1/2/3 rastgele sırayla (aynısı art arda gelmeden) mı, sırayla mı?")]
        [SerializeField] private bool randomTalkOrder = true;

        private readonly WarnOnce _warn = new WarnOnce();
        private readonly HashSet<string> _available = new HashSet<string>();
        private readonly List<string> _talkStates = new List<string>();
        private readonly System.Random _random = new System.Random();

        private bool _ready;
        private int _layer = -1;
        private bool _usingBaseLayer;
        private bool _talking;
        private bool _listening;
        private string _oneShot;
        private string _current;
        private float _currentStart;
        private int _talkIndex = -1;
        private float _layerWeight;
        private float _layerT; // doğrusal ilerleme; ağırlık = smoothstep(_layerT)

        public bool IsTalking => _talking;
        public bool IsListening => _listening;
        public string CurrentState => _current;
        public string CurrentOneShot => _oneShot;

        /// <summary>
        /// Tek seferlik jestin klip içindeki ilerlemesi (0..1; geçişteyken hedef durumunki). Jest yoksa ya da
        /// Animator hazır değilse -1. GazeController point_board'da tahtaya bakış penceresini bundan okur.
        /// </summary>
        public float CurrentNormalizedTime
        {
            get
            {
                if (!_ready || animator == null || _oneShot == null)
                {
                    return -1f;
                }
                int layer = _oneShot == TeacherNames.IdleBreathe ? 0 : _layer;
                int hash = Animator.StringToHash(_oneShot);
                if (animator.IsInTransition(layer))
                {
                    AnimatorStateInfo next = animator.GetNextAnimatorStateInfo(layer);
                    if (next.shortNameHash == hash)
                    {
                        return Mathf.Clamp01(next.normalizedTime);
                    }
                }
                AnimatorStateInfo info = animator.GetCurrentAnimatorStateInfo(layer);
                return info.shortNameHash == hash ? Mathf.Clamp01(info.normalizedTime) : -1f;
            }
        }

        private void Start()
        {
            // kol yardımcı (twist) kemikleri Animator'dan sonra sürülmeli (sahnede elle kurulmuş öğretmenler dahil)
            if (GetComponent<ArmHelperBones>() == null)
            {
                gameObject.AddComponent<ArmHelperBones>();
            }
            Initialize();
        }

        private void Initialize()
        {
            _ready = false;
            _available.Clear();
            _talkStates.Clear();

            if (animator == null)
            {
                animator = GetComponentInChildren<Animator>();
            }
            if (animator == null)
            {
                Debug.LogWarning($"[{Tag}] Animator bulunamadı; jestler devre dışı (henüz model yok mu?).", this);
                return;
            }
            if (animator.runtimeAnimatorController == null)
            {
                Debug.LogWarning($"[{Tag}] Animator'a Animator Controller atanmamış; jestler devre dışı.", animator);
                return;
            }

            _layer = string.IsNullOrEmpty(gestureLayerName) ? -1 : animator.GetLayerIndex(gestureLayerName);
            _usingBaseLayer = _layer < 0;
            if (_usingBaseLayer)
            {
                Debug.LogWarning($"[{Tag}] \"{gestureLayerName}\" katmanı yok; jestler taban katmanda oynatılacak.", animator);
                _layer = 0;
            }

            var missing = new List<string>();
            foreach (string clip in TeacherNames.AllClips)
            {
                int layer = clip == TeacherNames.IdleBreathe ? 0 : _layer;
                if (HasState(layer, clip))
                {
                    _available.Add(clip);
                }
                else
                {
                    missing.Add(clip);
                }
            }
            foreach (string talk in TeacherNames.TalkClips)
            {
                if (_available.Contains(talk))
                {
                    _talkStates.Add(talk);
                }
            }

            if (missing.Count > 0)
            {
                Debug.LogWarning(
                    $"[{Tag}] Animator'da {missing.Count}/{TeacherNames.AllClips.Length} durum eksik, bunlar atlanacak: {string.Join(", ", missing)}.",
                    animator);
            }

            if (_available.Contains(TeacherNames.IdleBreathe))
            {
                animator.Play(TeacherNames.IdleBreathe, 0);
            }
            if (!_usingBaseLayer)
            {
                _layerWeight = 0f;
                _layerT = 0f;
                animator.SetLayerWeight(_layer, 0f);
            }

            _current = null;
            _ready = true;
        }

        /// <summary>Öğretmen konuşuyor mu? true iken talk_1/2/3 döngüsü çalar.</summary>
        public void SetTalking(bool talking)
        {
            _talking = talking;
            if (talking)
            {
                _listening = false;
            }
        }

        /// <summary>Öğrenci konuşuyor/yazıyor: listen döngüsü.</summary>
        public void SetListening(bool listening)
        {
            _listening = listening;
        }

        /// <summary>
        /// Paketteki jest adını oynatır ("greet", "point_board" ...). "listen" dinleme moduna geçirir.
        /// Bilinmeyen ya da Animator'da olmayan adlar uyarıyla atlanır; false döner.
        /// </summary>
        public bool Play(string gesture)
        {
            if (!TeacherNames.IsCueGesture(gesture))
            {
                string why = TeacherNames.IsKnownClip(gesture) ? "otomatik yönetilir" : "bilinmeyen jest";
                _warn.Warn("cue:" + gesture, $"[{Tag}] \"{gesture}\" tetiklenemez ({why}).", this);
                return false;
            }

            if (gesture == TeacherNames.Listen)
            {
                SetListening(true);
                return _ready && _available.Contains(gesture);
            }

            if (!_ready)
            {
                _warn.Warn("not-ready", $"[{Tag}] Animator hazır değil; jestler atlanıyor.", this);
                return false;
            }

            if (!_available.Contains(gesture))
            {
                _warn.Warn("missing:" + gesture, $"[{Tag}] Animator'da \"{gesture}\" durumu yok, atlandı.", animator);
                return false;
            }

            _oneShot = gesture;
            CrossFade(gesture);
            return true;
        }

        /// <summary>
        /// Önizleme (demo düğmeleri): 12 klipten herhangi birini bir kez oynatır. Döngü klipleri (talk_1..3,
        /// listen) bir tur çalar; idle_breathe tüm jestleri bırakır. Paketlerde <see cref="Play"/> kullanılır.
        /// </summary>
        public bool Preview(string clip)
        {
            if (!TeacherNames.IsKnownClip(clip))
            {
                _warn.Warn("preview:" + clip, $"[{Tag}] Bilinmeyen klip \"{clip}\".", this);
                return false;
            }
            if (clip == TeacherNames.IdleBreathe)
            {
                StopAll();
                return _ready;
            }
            if (!_ready || !_available.Contains(clip))
            {
                _warn.Warn("preview-missing:" + clip, $"[{Tag}] \"{clip}\" oynatılamadı (Animator hazır değil ya da durum yok).", this);
                return false;
            }
            _listening = false;
            _oneShot = clip;
            CrossFade(clip);
            return true;
        }

        /// <summary>Tüm jestleri bırakır, öğretmeni boşta (idle_breathe) bırakır.</summary>
        public void StopAll()
        {
            _oneShot = null;
            _talking = false;
            _listening = false;
        }

        private void Update()
        {
            if (!_ready || animator == null)
            {
                return;
            }

            if (_oneShot != null && IsFinished(_oneShot, OneShotTimeout))
            {
                _oneShot = null;
            }

            string desired = _oneShot;
            if (desired == null && _talking && _talkStates.Count > 0)
            {
                bool inTalk = _current != null && _talkStates.Contains(_current);
                desired = inTalk && !IsFinished(_current, float.MaxValue) ? _current : NextTalk();
            }
            if (desired == null && _listening && _available.Contains(TeacherNames.Listen))
            {
                desired = TeacherNames.Listen;
            }
            if (desired == null && _usingBaseLayer && _available.Contains(TeacherNames.IdleBreathe))
            {
                desired = TeacherNames.IdleBreathe;
            }

            if (desired != null && desired != _current)
            {
                CrossFade(desired);
            }

            if (!_usingBaseLayer)
            {
                float target = desired != null ? 1f : 0f;
                _layerT = Mathf.MoveTowards(_layerT, target, Time.deltaTime / layerFadeTime);
                _layerWeight = _layerT * _layerT * (3f - 2f * _layerT);
                animator.SetLayerWeight(_layer, _layerWeight);
                if (_layerWeight <= 0f && desired == null)
                {
                    _current = null; // katman kapandı; sonraki jest temiz başlasın
                }
            }
        }

        private void CrossFade(string state)
        {
            int layer = state == TeacherNames.IdleBreathe ? 0 : _layer;
            float fade = _current == null && !_usingBaseLayer ? 0f : crossFadeTime;
            animator.CrossFadeInFixedTime(state, fade, layer);
            _current = state;
            _currentStart = Time.time;
        }

        private string NextTalk()
        {
            int count = _talkStates.Count;
            if (count == 1)
            {
                _talkIndex = 0;
            }
            else if (randomTalkOrder)
            {
                int next = _random.Next(count - 1);
                if (_talkIndex >= 0 && next >= _talkIndex)
                {
                    next++; // aynı klip art arda gelmesin
                }
                _talkIndex = next;
            }
            else
            {
                _talkIndex = (_talkIndex + 1) % count;
            }
            return _talkStates[_talkIndex];
        }

        /// <summary>
        /// Durum bir döngüsünü tamamladı mı? (Döngü kliplerde normalizedTime 1'i geçer.)
        /// Sonuna crossFadeTime kala bitmiş sayılır ki geçiş donma olmadan başlasın.
        /// </summary>
        private bool IsFinished(string state, float timeout)
        {
            float elapsed = Time.time - _currentStart;
            if (_current != state)
            {
                return true;
            }
            if (elapsed > timeout)
            {
                return true;
            }
            if (elapsed < 0.1f)
            {
                return false;
            }

            int layer = state == TeacherNames.IdleBreathe ? 0 : _layer;
            if (animator.IsInTransition(layer))
            {
                return false;
            }

            AnimatorStateInfo info = animator.GetCurrentAnimatorStateInfo(layer);
            if (info.shortNameHash != Animator.StringToHash(state))
            {
                // Controller içindeki başka bir geçiş durumu değiştirmiş: bizim durumumuz bitmiş say.
                return true;
            }

            float length = Mathf.Max(0.01f, info.length);
            float endAt = 1f - Mathf.Min(0.5f, crossFadeTime / length);
            return info.normalizedTime >= endAt;
        }

        private bool HasState(int layer, string state)
        {
            if (animator.HasState(layer, Animator.StringToHash(state)))
            {
                return true;
            }
            string fullPath = animator.GetLayerName(layer) + "." + state;
            return animator.HasState(layer, Animator.StringToHash(fullPath));
        }
    }
}
