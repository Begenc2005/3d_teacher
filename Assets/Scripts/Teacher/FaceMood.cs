using System;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Öğretmenin yüz ruh hâli: saf mantık (Unity'ye bağımlı değil, EditMode'da test edilir).
    ///
    /// Sürdüğü 11 mimik (göz kırpma hariç; onu BlinkController yapar):
    /// mouthSmileL/R, eyeSquintL/R, browInnerUp, browOuterUpL/R, browDownL/R, mouthPressL/R.
    /// Sol ve sağ her zaman eşit yazılır (simetrik, sıcak ifade).
    ///
    /// - Dinlenme: sürekli hafif sıcak yüz (varsayılan gülümseme %18, göz kısma %7).
    /// - Jestlere göre: greet/praise belirgin gülümseme, listen hafif browInnerUp, think hafif
    ///   mouthPress + kaş, encourage yumuşak gülümseme.
    /// - Geçişler üstel yumuşatmayla (zaman sabiti <see cref="Settings.SmoothTime"/>).
    /// - Konuşurken (vizem açıklığı) gülümseme kısılır ve mouthPress sıfırlanır: dudak şekilleri
    ///   vizemlerle toplandığında kırılmaz.
    /// - Faz 4b, "konuşan maske" olmasın: konuşurken yanak/göz çevresi ağızla birlikte çalışır (açık vizemde
    ///   hafif eyeSquint = yanak kalkar), hece vurgularında (açıklığın ani artışı) iç kaş kısa süre kalkar;
    ///   baş vurgularda hafifçe öne iner ve konuşma boyunca yavaşça salınır (<see cref="HeadPitch"/> vb.,
    ///   derece; FaceMoodController baş kemiğine ekler). Konuşma bitince hepsi yumuşakça söner.
    /// </summary>
    public sealed class FaceMood
    {
        public enum Mood
        {
            Rest,
            Greet,
            Praise,
            Listen,
            Think,
            Encourage,
        }

        /// <summary>Sürülen kanallar. Sıra <see cref="ShapeNames"/> ile aynıdır.</summary>
        public enum Channel
        {
            Smile,
            Squint,
            BrowInnerUp,
            BrowOuterUp,
            BrowDown,
            Press,
        }

        public const int ChannelCount = 6;

        /// <summary>Kanal -> blendshape adları (sol, sağ). browInnerUp tek şekildir.</summary>
        public static readonly string[][] ShapeNames =
        {
            new[] { TeacherNames.MouthSmileLeft, TeacherNames.MouthSmileRight },
            new[] { TeacherNames.EyeSquintLeft, TeacherNames.EyeSquintRight },
            new[] { TeacherNames.BrowInnerUp },
            new[] { TeacherNames.BrowOuterUpLeft, TeacherNames.BrowOuterUpRight },
            new[] { TeacherNames.BrowDownLeft, TeacherNames.BrowDownRight },
            new[] { TeacherNames.MouthPressLeft, TeacherNames.MouthPressRight },
        };

        [Serializable]
        public sealed class Settings
        {
            /// <summary>Dinlenme gülümsemesi (kılavuz turu: %15–20).</summary>
            public float RestSmile = 0.2f;

            /// <summary>Dinlenme göz kısması (%5–10).</summary>
            public float RestSquint = 0.08f;

            /// <summary>Dinlenmede çok hafif iç kaş kaldırma: yüz açık ve yumuşak görünür (sert değil).</summary>
            public float RestBrowInnerUp = 0.06f;

            public float GreetSmile = 0.65f;
            public float PraiseSmile = 0.8f;
            public float EncourageSmile = 0.4f;
            public float ListenBrowInnerUp = 0.25f;
            public float ThinkPress = 0.3f;
            public float ThinkBrowInnerUp = 0.15f;
            public float ThinkBrowDown = 0.1f;

            /// <summary>Hedefe yaklaşma zaman sabiti (sn): ~3 katında hedefin %95'ine varılır.</summary>
            public float SmoothTime = 0.18f;

            /// <summary>Tam açık konuşmada gülümsemenin çarpanı (0..1).</summary>
            public float TalkingSmileScale = 0.45f;

            /// <summary>Konuşurken gülümsemenin mutlak üst sınırı (dudak kırılmasın).</summary>
            public float TalkingSmileCap = 0.3f;

            /// <summary>Konuşurken göz çevresi: tam açık vizemde eklenen eyeSquint (yanak kalkar).</summary>
            public float SpeechSquint = 0.12f;

            /// <summary>Hece vurgusunda eklenen browInnerUp tepe değeri.</summary>
            public float SpeechBrow = 0.18f;

            /// <summary>Vurguda başın öne inişi (derece, tepe).</summary>
            public float SpeechNodDegrees = 2.2f;

            /// <summary>Konuşma boyunca baş salınımı (derece): sapma, yuvarlanma.</summary>
            public float SpeechSwayYaw = 1.6f;
            public float SpeechSwayRoll = 1.0f;
        }

        private readonly float[] _current = new float[ChannelCount];
        private readonly float[] _target = new float[ChannelCount];
        private readonly float[] _speech = new float[ChannelCount]; // konuşma katkısı (yumuşatılmış, _current'a eklenir)

        private float _active;      // konuşma etkinliği (açıklığın yavaş zarfı, 0..1)
        private float _slowOpen;    // açıklığın yavaş ortalaması (vurgu = ani artış)
        private float _accent;      // vurgu zarfı (hızlı yükselir, yavaş söner)
        private float _nod;         // baş öne iniş (vurgudan, yumuşatılmış)
        private float _phase;       // salınım zamanı (yalnız konuşurken ilerler)

        /// <summary>Konuşmadan gelen baş mikro hareketi (derece, baş kemiğinin dinlenmesine göre eklenir).</summary>
        public float HeadPitch { get; private set; }
        public float HeadYaw { get; private set; }
        public float HeadRoll { get; private set; }

        public FaceMood(Settings settings = null)
        {
            Config = settings ?? new Settings();
            Snap(Mood.Rest);
        }

        public Settings Config { get; }

        /// <summary>Kanalın son değeri (0..1): ruh hâli + konuşma katkısı.</summary>
        public float Get(Channel c) => Clamp01(_current[(int)c] + _speech[(int)c]);

        /// <summary>Paketteki jest adını ruh hâline çevirir. Bilinmeyen/konuşma klipleri dinlenmedir.</summary>
        public static Mood MoodForGesture(string gesture)
        {
            switch (gesture)
            {
                case TeacherNames.Greet: return Mood.Greet;
                case TeacherNames.Praise: return Mood.Praise;
                case TeacherNames.Listen: return Mood.Listen;
                case TeacherNames.Think: return Mood.Think;
                case TeacherNames.Encourage: return Mood.Encourage;
                default: return Mood.Rest;
            }
        }

        /// <summary>Ruh hâlinin hedef değerleri (konuşma etkisi uygulanmadan).</summary>
        public void TargetsFor(Mood mood, float[] into)
        {
            Settings s = Config;
            Array.Clear(into, 0, ChannelCount);
            into[(int)Channel.Smile] = s.RestSmile;
            into[(int)Channel.Squint] = s.RestSquint;
            into[(int)Channel.BrowInnerUp] = s.RestBrowInnerUp;
            switch (mood)
            {
                case Mood.Greet:
                    into[(int)Channel.Smile] = s.GreetSmile;
                    into[(int)Channel.Squint] = s.RestSquint + 0.08f;
                    into[(int)Channel.BrowOuterUp] = 0.12f;
                    break;
                case Mood.Praise:
                    into[(int)Channel.Smile] = s.PraiseSmile;
                    into[(int)Channel.Squint] = s.RestSquint + 0.12f;
                    into[(int)Channel.BrowInnerUp] = 0.1f;
                    break;
                case Mood.Encourage:
                    into[(int)Channel.Smile] = s.EncourageSmile;
                    into[(int)Channel.BrowInnerUp] = 0.2f;
                    break;
                case Mood.Listen:
                    into[(int)Channel.BrowInnerUp] = s.ListenBrowInnerUp;
                    break;
                case Mood.Think:
                    into[(int)Channel.Smile] = s.RestSmile * 0.5f;
                    into[(int)Channel.Press] = s.ThinkPress;
                    into[(int)Channel.BrowInnerUp] = s.ThinkBrowInnerUp;
                    into[(int)Channel.BrowDown] = s.ThinkBrowDown;
                    into[(int)Channel.Squint] = s.RestSquint + 0.05f;
                    break;
            }
        }

        /// <summary>Geçişsiz olarak ruh hâline atlar (başlangıçta).</summary>
        public void Snap(Mood mood)
        {
            TargetsFor(mood, _target);
            Array.Copy(_target, _current, ChannelCount);
            Array.Clear(_speech, 0, ChannelCount);
            _active = _slowOpen = _accent = _nod = _phase = 0f;
            HeadPitch = HeadYaw = HeadRoll = 0f;
        }

        /// <summary>
        /// Bir kare ilerletir. <paramref name="speechOpenness"/>: 0 = sessiz, 1 = tam açık vizem
        /// (ör. o karedeki en büyük vizem ağırlığı, sil hariç).
        /// </summary>
        public void Step(float dt, Mood mood, float speechOpenness)
        {
            Settings s = Config;
            TargetsFor(mood, _target);

            float open = Clamp01(speechOpenness);
            if (open > 0f)
            {
                // konuşurken: gülümseme kısılır (ağız şekilleri ile toplam dudakları germesin),
                // dudak bastırma vizemlerle çakışır -> sıfırlanır.
                float scale = 1f - (1f - s.TalkingSmileScale) * open;
                float smile = _target[(int)Channel.Smile] * scale;
                float cap = s.TalkingSmileCap + (1f - open) * (1f - s.TalkingSmileCap);
                _target[(int)Channel.Smile] = Math.Min(smile, cap);
                _target[(int)Channel.Press] *= 1f - open;
            }

            float k = dt <= 0f ? 0f : 1f - (float)Math.Exp(-dt / Math.Max(1e-3f, s.SmoothTime));
            for (int i = 0; i < ChannelCount; i++)
            {
                _current[i] = Clamp01(_current[i] + (_target[i] - _current[i]) * k);
            }
            StepSpeech(dt, open);
        }

        private static float Ease(float dt, float tau) => dt <= 0f ? 0f : 1f - (float)Math.Exp(-dt / tau);

        /// <summary>Konuşma mikro hareketi: yanak/göz çevresi, kaş vurgusu, baş inişi ve salınımı.</summary>
        private void StepSpeech(float dt, float open)
        {
            if (dt <= 0f)
            {
                return;
            }
            Settings s = Config;
            // etkinlik: hece aralarında düşmesin (hızlı yükselir, ~0,6 sn'de söner)
            _active += (Math.Min(1f, open * 2.5f) - _active) * Ease(dt, open * 2.5f > _active ? 0.08f : 0.6f);
            // vurgu: açıklık yavaş ortalamasını belirgin aşınca (vurgulu hece) hızla yükselir, yavaşça söner
            float rise = Math.Max(0f, open - _slowOpen - 0.12f) * 2.5f;
            _slowOpen += (open - _slowOpen) * Ease(dt, 0.35f);
            _accent += (Math.Min(1f, rise) - _accent) * Ease(dt, rise > _accent ? 0.05f : 0.35f);
            _phase += dt * _active;

            float squint = s.SpeechSquint * (0.35f * _active + 0.65f * open);
            float brow = s.SpeechBrow * _accent;
            float kk = Ease(dt, 0.06f);
            _speech[(int)Channel.Squint] += (squint - _speech[(int)Channel.Squint]) * kk;
            _speech[(int)Channel.BrowInnerUp] += (brow - _speech[(int)Channel.BrowInnerUp]) * kk;

            // baş: vurguda öne iniş (yumuşatılmış), konuşma boyunca birbirine kilitlenmeyen iki yavaş salınım
            _nod += (_accent - _nod) * Ease(dt, 0.12f);
            const double Tau = 2.0 * Math.PI;
            HeadPitch = s.SpeechNodDegrees * _nod + 0.5f * _active * (float)Math.Sin(Tau * 0.31 * _phase);
            HeadYaw = s.SpeechSwayYaw * _active * (float)Math.Sin(Tau * 0.23 * _phase + 0.7);
            HeadRoll = s.SpeechSwayRoll * _active * (float)Math.Sin(Tau * 0.17 * _phase + 2.1);
        }

        private static float Clamp01(float v) => v < 0f ? 0f : (v > 1f ? 1f : v);
    }
}
