using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Bir sunucu paketini oynatır: sesi başlatır, vizemleri VisemeDriver'a verir ve jest/bakış işaretlerini
    /// AudioSource.time'a göre zamanı geldikçe GestureController / GazeController'a iletir.
    /// Konuşma süresince GestureController talk_1/2/3 döngüsünü çalar.
    ///
    /// Ses: <see cref="Play(TeacherPacket, AudioClip)"/> klibi çağırandan alır; <see cref="LoadAndPlay"/> ve
    /// <see cref="LoadAndPlayFile"/> paketteki "audio" alanından sesi kendisi yükler (TeacherAudioLoader:
    /// StreamingAssets veya URL, .ogg).
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class TeacherPacketPlayer : MonoBehaviour
    {
        private const string Tag = "TeacherPacketPlayer";

        [SerializeField] private AudioSource audioSource;
        [SerializeField] private VisemeDriver visemeDriver;
        [SerializeField] private GestureController gestureController;
        [SerializeField] private GazeController gazeController;

        [Tooltip("Replik bitince bakışı öğrenciye döndür.")]
        [SerializeField] private bool lookAtStudentWhenDone = true;

        private readonly List<int> _fired = new List<int>();
        private TeacherPacket _packet;
        private CueCursor _gestureCursor;
        private CueCursor _gazeCursor;
        private bool _paused;

        public TeacherPacket CurrentPacket => _packet;
        public bool IsPlaying => _packet != null;

        private void Awake()
        {
            if (audioSource == null)
            {
                audioSource = GetComponentInChildren<AudioSource>();
            }
            if (visemeDriver == null)
            {
                visemeDriver = GetComponentInChildren<VisemeDriver>();
            }
            if (gestureController == null)
            {
                gestureController = GetComponentInChildren<GestureController>();
            }
            if (gazeController == null)
            {
                gazeController = GetComponentInChildren<GazeController>();
            }

            if (audioSource == null)
            {
                Debug.LogWarning($"[{Tag}] AudioSource yok; paketler oynatılamaz.", this);
            }
            if (visemeDriver != null && visemeDriver.AudioSource == null)
            {
                visemeDriver.AudioSource = audioSource;
            }
        }

        /// <summary>
        /// JSON paketini ayrıştırır, "audio" sesini yükler (<paramref name="baseUrl"/> boşsa StreamingAssets) ve oynatır.
        /// <paramref name="done"/>: oynatma başladıysa true.
        /// </summary>
        public Coroutine LoadAndPlay(string json, string baseUrl = null, Action<bool> done = null)
        {
            return StartCoroutine(LoadAndPlayRoutine(json, baseUrl, done));
        }

        /// <summary>
        /// Paket dosyasını (StreamingAssets'e göre yol ya da tam adres) yükleyip oynatır. Ses, paketle aynı
        /// klasörde aranır (paketin "audio" alanı tam adres değilse).
        /// </summary>
        public Coroutine LoadAndPlayFile(string packetPath, Action<bool> done = null)
        {
            return StartCoroutine(LoadFileRoutine(packetPath, done));
        }

        /// <summary>
        /// Faz 7: paket dosyasını ve sesini önceden yükler (ses TeacherAudioLoader önbelleğine girer); ilk
        /// oynatmada ses indirme/çözme takılması olmaz. Hata sessizce yutulur (oynatırken yeniden denenir).
        /// </summary>
        public static IEnumerator Preload(string packetPath)
        {
            string uri = TeacherAudioLoader.ResolveUri(packetPath);
            string json = null;
            yield return TeacherAudioLoader.LoadText(uri, t => json = t, _ => { });
            if (json == null)
            {
                yield break;
            }
            PacketParseResult parsed = PacketParser.Parse(json);
            if (parsed.Packet == null || string.IsNullOrEmpty(parsed.Packet.audio))
            {
                yield break;
            }
            int slash = uri.LastIndexOf('/');
            string folder = slash >= 0 ? uri.Substring(0, slash + 1) : null;
            yield return TeacherAudioLoader.Load(TeacherAudioLoader.ResolveUri(parsed.Packet.audio, folder), _ => { }, _ => { });
        }

        private IEnumerator LoadFileRoutine(string packetPath, Action<bool> done)
        {
            string uri = TeacherAudioLoader.ResolveUri(packetPath);
            string json = null;
            yield return TeacherAudioLoader.LoadText(uri, t => json = t);
            if (json == null)
            {
                done?.Invoke(false);
                yield break;
            }
            int slash = uri.LastIndexOf('/');
            string folder = slash >= 0 ? uri.Substring(0, slash + 1) : null;
            yield return LoadAndPlayRoutine(json, folder, done);
        }

        private IEnumerator LoadAndPlayRoutine(string json, string baseUrl, Action<bool> done)
        {
            TeacherPacket packet = PacketParser.ParseAndLog(json, this);
            if (packet == null)
            {
                done?.Invoke(false);
                yield break;
            }
            string uri = TeacherAudioLoader.ResolveUri(packet.audio, baseUrl);
            AudioClip clip = null;
            yield return TeacherAudioLoader.Load(uri, c => clip = c);
            bool ok = clip != null && Play(packet, clip);
            done?.Invoke(ok);
        }

        /// <summary>JSON paketini ayrıştırıp oynatır. Ayrıştırma başarısızsa false.</summary>
        public bool PlayJson(string json, AudioClip clip)
        {
            TeacherPacket packet = PacketParser.ParseAndLog(json, this);
            return packet != null && Play(packet, clip);
        }

        public bool Play(TeacherPacket packet, AudioClip clip)
        {
            if (packet == null)
            {
                Debug.LogWarning($"[{Tag}] Paket null.", this);
                return false;
            }
            if (audioSource == null)
            {
                Debug.LogWarning($"[{Tag}] AudioSource yok; paket oynatılamadı.", this);
                return false;
            }
            if (clip == null)
            {
                Debug.LogWarning($"[{Tag}] \"{packet.audio}\" için AudioClip verilmedi; paket oynatılamadı.", this);
                return false;
            }

            Stop();

            _packet = packet;
            _gestureCursor = new CueCursor(Times(packet.gestures));
            _gazeCursor = new CueCursor(Times(packet.gaze));

            if (visemeDriver != null)
            {
                visemeDriver.SetPacket(packet);
            }

            audioSource.clip = clip;
            audioSource.time = 0f;
            audioSource.Play();
            _paused = false;

            DispatchCues(0f);
            return true;
        }

        public void Pause()
        {
            if (_packet != null && audioSource != null && audioSource.isPlaying)
            {
                audioSource.Pause();
                _paused = true;
            }
        }

        public void Resume()
        {
            if (_packet != null && _paused && audioSource != null)
            {
                audioSource.UnPause();
                _paused = false;
            }
        }

        public void Stop()
        {
            bool wasPlaying = _packet != null;
            if (audioSource != null && audioSource.isPlaying)
            {
                audioSource.Stop();
            }
            if (wasPlaying)
            {
                Finish();
            }
        }

        private void Update()
        {
            if (_packet == null || _paused || audioSource == null)
            {
                return;
            }

            if (!audioSource.isPlaying)
            {
                Finish();
                return;
            }

            if (gestureController != null)
            {
                gestureController.SetTalking(true);
            }
            DispatchCues(audioSource.time);
        }

        private void DispatchCues(float time)
        {
            _fired.Clear();
            _gestureCursor.Advance(time, _fired);
            foreach (int i in _fired)
            {
                if (gestureController != null)
                {
                    gestureController.Play(_packet.gestures[i].g);
                }
            }

            _fired.Clear();
            _gazeCursor.Advance(time, _fired);
            foreach (int i in _fired)
            {
                if (gazeController != null)
                {
                    gazeController.LookAt(_packet.gaze[i].to);
                }
            }
        }

        private void Finish()
        {
            _packet = null;
            _paused = false;
            if (visemeDriver != null)
            {
                visemeDriver.Clear();
            }
            if (gestureController != null)
            {
                gestureController.SetTalking(false);
            }
            if (lookAtStudentWhenDone && gazeController != null)
            {
                gazeController.LookAtStudent();
            }
        }

        private static float[] Times(GestureCue[] cues)
        {
            var times = new float[cues?.Length ?? 0];
            for (int i = 0; i < times.Length; i++)
            {
                times[i] = cues[i].t;
            }
            return times;
        }

        private static float[] Times(GazeCue[] cues)
        {
            var times = new float[cues?.Length ?? 0];
            for (int i = 0; i < times.Length; i++)
            {
                times[i] = cues[i].t;
            }
            return times;
        }
    }
}
