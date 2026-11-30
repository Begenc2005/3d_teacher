using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Model ve sunucu olmadan zinciri denemek için demo: örnek bir paketi, paket süresince
    /// üretilmiş sessize yakın bir ses klibiyle TeacherPacketPlayer üzerinden oynatır.
    /// Model eklenmemişse bileşenlerin uyarıları konsolda görünür; hiçbir şey çökmemelidir.
    /// </summary>
    public sealed class TeacherDemo : MonoBehaviour
    {
        /// <summary>Kılavuzdaki örnek paketin genişletilmiş hali («Salam! Geliň, bilelikde çözeliň.» benzeri ritim).</summary>
        public const string SamplePacketJson =
            "{\"audio\":\"demo.ogg\"," +
            "\"visemes\":[" +
            "{\"t\":0.00,\"v\":\"sil\"},{\"t\":0.08,\"v\":\"SS\"},{\"t\":0.15,\"v\":\"aa\"},{\"t\":0.28,\"v\":\"DD\"}," +
            "{\"t\":0.36,\"v\":\"aa\"},{\"t\":0.50,\"v\":\"PP\"},{\"t\":0.62,\"v\":\"sil\"},{\"t\":0.90,\"v\":\"kk\"}," +
            "{\"t\":0.98,\"v\":\"E\"},{\"t\":1.08,\"v\":\"DD\"},{\"t\":1.16,\"v\":\"ih\"},{\"t\":1.26,\"v\":\"nn\"}," +
            "{\"t\":1.40,\"v\":\"sil\"},{\"t\":1.60,\"v\":\"PP\"},{\"t\":1.68,\"v\":\"ih\"},{\"t\":1.78,\"v\":\"DD\"}," +
            "{\"t\":1.86,\"v\":\"ih\"},{\"t\":1.96,\"v\":\"kk\"},{\"t\":2.04,\"v\":\"E\"},{\"t\":2.14,\"v\":\"DD\"}," +
            "{\"t\":2.22,\"v\":\"E\"},{\"t\":2.32,\"v\":\"CH\"},{\"t\":2.44,\"v\":\"oh\"},{\"t\":2.56,\"v\":\"SS\"}," +
            "{\"t\":2.64,\"v\":\"E\"},{\"t\":2.76,\"v\":\"DD\"},{\"t\":2.84,\"v\":\"ih\"},{\"t\":2.94,\"v\":\"nn\"}," +
            "{\"t\":3.10,\"v\":\"sil\"}]," +
            "\"gestures\":[{\"t\":0.0,\"g\":\"greet\"},{\"t\":2.4,\"g\":\"point_board\"}]," +
            "\"gaze\":[{\"t\":2.3,\"to\":\"board\"},{\"t\":4.0,\"to\":\"student\"}]}";

        [SerializeField] private TeacherPacketPlayer player;
        [SerializeField] private bool playOnStart = true;

        [Tooltip("0 veya altı: tekrar yok.")]
        [SerializeField] private float repeatEvery = 6f;

        [Tooltip("Üretilen klibin süresi (sn); gaze işaretinin 4.0'da çalışması için paketten uzun.")]
        [SerializeField] private float clipLength = 4.5f;

        private AudioClip _clip;
        private float _nextPlay = float.PositiveInfinity;

        private void Start()
        {
            if (player == null)
            {
                player = GetComponent<TeacherPacketPlayer>();
            }
            if (player == null)
            {
                Debug.LogWarning("[TeacherDemo] TeacherPacketPlayer yok.", this);
                enabled = false;
                return;
            }

            _clip = CreateMurmurClip(clipLength);
            if (playOnStart)
            {
                _nextPlay = Time.time;
            }
        }

        private void Update()
        {
            if (Time.time < _nextPlay)
            {
                return;
            }
            player.PlayJson(SamplePacketJson, _clip);
            _nextPlay = repeatEvery > 0f ? Time.time + Mathf.Max(repeatEvery, clipLength) : float.PositiveInfinity;
        }

        /// <summary>Gerçek ses yerine çok kısık bir uğultu (AudioSource.time ilerlesin diye).</summary>
        private static AudioClip CreateMurmurClip(float seconds)
        {
            const int rate = 22050;
            int samples = Mathf.Max(1, Mathf.CeilToInt(seconds * rate));
            var data = new float[samples];
            for (int i = 0; i < samples; i++)
            {
                float t = (float)i / rate;
                float envelope = 0.5f + 0.5f * Mathf.Sin(t * 2f * Mathf.PI * 4f);
                data[i] = 0.02f * envelope * Mathf.Sin(t * 2f * Mathf.PI * 180f);
            }
            AudioClip clip = AudioClip.Create("teacher_demo_murmur", samples, 1, rate, false);
            clip.SetData(data, 0);
            return clip;
        }
    }
}
