using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Networking;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Paketteki "audio" alanından sesi yükler (UnityWebRequest, .ogg Vorbis; .wav/.mp3 da olur).
    ///
    /// Adres çözümü (<see cref="ResolveUri"/>):
    ///  - "audio" tam adresse (http://, https://, file://, jar:file://, content://) olduğu gibi kullanılır.
    ///  - <c>baseUrl</c> verildiyse ona göre: "https://sunucu/ses/" + "reply_0412.ogg".
    ///  - Yoksa StreamingAssets altında: <c>Application.streamingAssetsPath/reply_0412.ogg</c>. Android'de bu yol
    ///    APK'nın içindedir (jar:file://...!/assets) ve yalnızca UnityWebRequest ile okunur; diğer platformlarda
    ///    başına file:// eklenir.
    ///
    /// Asla istisna fırlatmaz: hata <c>onError</c>'a ileti olarak gider ve bir kez uyarı loglanır.
    /// </summary>
    public static class TeacherAudioLoader
    {
        private const string Tag = "TeacherAudioLoader";

        /// <summary>Yüklenmiş klipler (adres -> klip). Aynı ses ikinci kez indirilmez.</summary>
        private static readonly Dictionary<string, AudioClip> Cache = new Dictionary<string, AudioClip>();

        public static bool HasScheme(string s)
        {
            if (string.IsNullOrEmpty(s))
            {
                return false;
            }
            int i = s.IndexOf("://", StringComparison.Ordinal);
            if (i <= 0)
            {
                return s.StartsWith("jar:", StringComparison.OrdinalIgnoreCase);
            }
            for (int k = 0; k < i; k++)
            {
                char c = s[k];
                if (!(char.IsLetterOrDigit(c) || c == '+' || c == '-' || c == '.' || c == ':'))
                {
                    return false;
                }
            }
            return true;
        }

        /// <summary>
        /// "audio" değerini yüklenebilir adrese çevirir. <paramref name="streamingAssetsPath"/> verilmezse
        /// <see cref="Application.streamingAssetsPath"/> kullanılır (testlerde verilir). Boş ad için null.
        /// </summary>
        public static string ResolveUri(string audio, string baseUrl = null, string streamingAssetsPath = null)
        {
            if (string.IsNullOrWhiteSpace(audio))
            {
                return null;
            }
            audio = audio.Trim().Replace('\\', '/');
            if (HasScheme(audio))
            {
                return audio;
            }
            if (!string.IsNullOrEmpty(baseUrl))
            {
                return Join(baseUrl.Trim().Replace('\\', '/'), EscapePath(audio));
            }

            string root = (streamingAssetsPath ?? Application.streamingAssetsPath).Replace('\\', '/');
            if (HasScheme(root))
            {
                return Join(root, EscapePath(audio)); // Android: jar:file://...!/assets
            }
            string path = Join(root, audio);
            if (path.StartsWith("/"))
            {
                return "file://" + EscapePath(path);
            }
            return "file:///" + EscapePath(path); // Windows: C:/...
        }

        private static string Join(string a, string b)
        {
            return a.TrimEnd('/') + "/" + b.TrimStart('/');
        }

        /// <summary>Yol parçalarındaki boşluk ve özel karakterleri kaçırır ('/' ve ':' korunur).</summary>
        private static string EscapePath(string path)
        {
            string[] parts = path.Split('/');
            for (int i = 0; i < parts.Length; i++)
            {
                if (parts[i].Length > 0 && !(i == 0 && parts[i].EndsWith(":")))
                {
                    parts[i] = Uri.EscapeDataString(Uri.UnescapeDataString(parts[i]));
                }
            }
            return string.Join("/", parts);
        }

        /// <summary>Dosya uzantısından ses türü (sorgu dizesi yok sayılır).</summary>
        public static AudioType AudioTypeFor(string uri)
        {
            if (string.IsNullOrEmpty(uri))
            {
                return AudioType.UNKNOWN;
            }
            string s = uri;
            int q = s.IndexOfAny(new[] { '?', '#' });
            if (q >= 0)
            {
                s = s.Substring(0, q);
            }
            s = s.ToLowerInvariant();
            if (s.EndsWith(".ogg") || s.EndsWith(".oga"))
            {
                return AudioType.OGGVORBIS;
            }
            if (s.EndsWith(".wav"))
            {
                return AudioType.WAV;
            }
            if (s.EndsWith(".mp3"))
            {
                return AudioType.MPEG;
            }
            return AudioType.UNKNOWN;
        }

        /// <summary>Önbellekteki klip (yoksa null).</summary>
        public static AudioClip Cached(string uri) =>
            uri != null && Cache.TryGetValue(uri, out AudioClip c) && c != null ? c : null;

        /// <summary>Önbelleği boşaltır (klipler yok edilmez).</summary>
        public static void ClearCache() => Cache.Clear();

        /// <summary>
        /// Sesi yükler (eşyordam). Başarıda <paramref name="onLoaded"/>, aksi hâlde <paramref name="onError"/>
        /// (ileti) çağrılır; ikisinden biri mutlaka bir kez çağrılır.
        /// </summary>
        public static IEnumerator Load(string uri, Action<AudioClip> onLoaded, Action<string> onError = null,
            int timeoutSeconds = 20)
        {
            if (string.IsNullOrEmpty(uri))
            {
                Fail(onError, "ses adresi boş");
                yield break;
            }
            AudioClip cached = Cached(uri);
            if (cached != null)
            {
                onLoaded?.Invoke(cached);
                yield break;
            }

            AudioType type = AudioTypeFor(uri);
            if (type == AudioType.UNKNOWN)
            {
                type = AudioType.OGGVORBIS; // paketlerin biçimi (kılavuz bölüm 1)
            }

            UnityWebRequest request = UnityWebRequestMultimedia.GetAudioClip(uri, type);
            request.timeout = Mathf.Max(1, timeoutSeconds);
            var handler = (DownloadHandlerAudioClip)request.downloadHandler;
            handler.streamAudio = false;
            handler.compressed = false; // kısa replikler: bellekte çözülmüş PCM, AudioSource.time kesin

            UnityWebRequestAsyncOperation op = request.SendWebRequest();
            while (!op.isDone)
            {
                yield return null;
            }

            try
            {
                if (request.result != UnityWebRequest.Result.Success)
                {
                    Fail(onError, $"\"{uri}\" yüklenemedi: {request.error}");
                    yield break;
                }
                AudioClip clip = DownloadHandlerAudioClip.GetContent(request);
                if (clip == null || clip.length <= 0f)
                {
                    Fail(onError, $"\"{uri}\" çözülemedi (boş ses)");
                    yield break;
                }
                clip.name = FileName(uri);
                Cache[uri] = clip;
                onLoaded?.Invoke(clip);
            }
            finally
            {
                request.Dispose();
            }
        }

        /// <summary>Metin dosyası (paket JSON'u) yükler: StreamingAssets veya URL. Hata ise null ile döner.</summary>
        public static IEnumerator LoadText(string uri, Action<string> onLoaded, Action<string> onError = null,
            int timeoutSeconds = 20)
        {
            if (string.IsNullOrEmpty(uri))
            {
                Fail(onError, "adres boş");
                yield break;
            }
            using (UnityWebRequest request = UnityWebRequest.Get(uri))
            {
                request.timeout = Mathf.Max(1, timeoutSeconds);
                UnityWebRequestAsyncOperation op = request.SendWebRequest();
                while (!op.isDone)
                {
                    yield return null;
                }
                if (request.result != UnityWebRequest.Result.Success)
                {
                    Fail(onError, $"\"{uri}\" yüklenemedi: {request.error}");
                    yield break;
                }
                onLoaded?.Invoke(request.downloadHandler.text);
            }
        }

        public static string FileName(string uri)
        {
            string s = uri;
            int q = s.IndexOfAny(new[] { '?', '#' });
            if (q >= 0)
            {
                s = s.Substring(0, q);
            }
            int slash = s.LastIndexOf('/');
            return Uri.UnescapeDataString(slash >= 0 ? s.Substring(slash + 1) : s);
        }

        private static void Fail(Action<string> onError, string message)
        {
            Debug.LogWarning($"[{Tag}] {message}");
            onError?.Invoke(message);
        }
    }
}
