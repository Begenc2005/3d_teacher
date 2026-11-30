using System;
using System.Collections.Generic;
using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>Ayrıştırma sonucu: başarı, temizlenmiş paket, ölümcül hata ve uyarılar.</summary>
    public sealed class PacketParseResult
    {
        public bool Success { get; }
        public TeacherPacket Packet { get; }
        public string Error { get; }
        public IReadOnlyList<string> Warnings { get; }

        internal PacketParseResult(bool success, TeacherPacket packet, string error, List<string> warnings)
        {
            Success = success;
            Packet = packet;
            Error = error;
            Warnings = warnings;
        }
    }

    /// <summary>
    /// Sunucu JSON paketini okur ve doğrular. Asla istisna fırlatmaz.
    ///
    /// Kurallar:
    ///  - Boş/bozuk JSON ölümcül hatadır (Success = false).
    ///  - Eksik diziler boş diziye çevrilir; eksik "audio" yalnızca uyarıdır.
    ///  - Negatif, NaN veya sonsuz zamanlı işaretler atılır.
    ///  - Bilinmeyen vizem kodu "sil" olur (zamanlama bozulmasın diye atılmaz).
    ///    Yalnızca büyük/küçük harfi farklı kod ("AA") düzeltilir.
    ///  - Bilinmeyen jest ve bakış hedefleri atılır. "talk_*" ve "idle_breathe"
    ///    GestureController tarafından otomatik yönetildiği için paket içinde yok sayılır.
    ///  - Her liste zamana göre (kararlı) sıralanır.
    /// </summary>
    public static class PacketParser
    {
        public static PacketParseResult Parse(string json)
        {
            var warnings = new List<string>();

            if (string.IsNullOrWhiteSpace(json))
            {
                return Fail("Paket boş.", warnings);
            }

            TeacherPacket raw;
            try
            {
                raw = JsonUtility.FromJson<TeacherPacket>(json);
            }
            catch (Exception e)
            {
                return Fail("Paket JSON olarak okunamadı: " + e.Message, warnings);
            }

            if (raw == null)
            {
                return Fail("Paket JSON olarak okunamadı.", warnings);
            }

            var packet = new TeacherPacket
            {
                audio = raw.audio,
                visemes = CleanVisemes(raw.visemes, warnings),
                gestures = CleanGestures(raw.gestures, warnings),
                gaze = CleanGaze(raw.gaze, warnings),
            };

            if (string.IsNullOrWhiteSpace(packet.audio))
            {
                warnings.Add("Pakette \"audio\" alanı yok veya boş.");
            }

            return new PacketParseResult(true, packet, null, warnings);
        }

        /// <summary>Parse + uyarı/hataları Unity konsoluna yazar. Başarısızsa null döner.</summary>
        public static TeacherPacket ParseAndLog(string json, UnityEngine.Object context = null)
        {
            PacketParseResult result = Parse(json);
            foreach (string w in result.Warnings)
            {
                Debug.LogWarning("[PacketParser] " + w, context);
            }
            if (!result.Success)
            {
                Debug.LogWarning("[PacketParser] " + result.Error, context);
                return null;
            }
            return result.Packet;
        }

        private static PacketParseResult Fail(string error, List<string> warnings)
        {
            return new PacketParseResult(false, null, error, warnings);
        }

        private static bool IsValidTime(float t, string list, int index, List<string> warnings)
        {
            if (float.IsNaN(t) || float.IsInfinity(t) || t < 0f)
            {
                warnings.Add($"{list}[{index}]: geçersiz zaman ({t}), atlandı.");
                return false;
            }
            return true;
        }

        private static VisemeCue[] CleanVisemes(VisemeCue[] input, List<string> warnings)
        {
            if (input == null || input.Length == 0)
            {
                return Array.Empty<VisemeCue>();
            }

            var list = new List<VisemeCue>(input.Length);
            for (int i = 0; i < input.Length; i++)
            {
                VisemeCue cue = input[i];
                if (!IsValidTime(cue.t, "visemes", i, warnings))
                {
                    continue;
                }

                string code = cue.v;
                if (TeacherNames.VisemeIndexOf(code) < 0)
                {
                    int loose = TeacherNames.VisemeIndexOfIgnoreCase(code);
                    if (loose >= 0)
                    {
                        string fixedCode = TeacherNames.VisemeCodes[loose];
                        warnings.Add($"visemes[{i}]: \"{code}\" kodu \"{fixedCode}\" olarak düzeltildi (büyük/küçük harf).");
                        code = fixedCode;
                    }
                    else
                    {
                        warnings.Add($"visemes[{i}]: bilinmeyen vizem kodu \"{code}\", \"{TeacherNames.SilenceCode}\" kullanıldı.");
                        code = TeacherNames.SilenceCode;
                    }
                }

                list.Add(new VisemeCue(cue.t, code));
            }

            SortByTime(list, c => c.t, "visemes", warnings);
            return list.ToArray();
        }

        private static GestureCue[] CleanGestures(GestureCue[] input, List<string> warnings)
        {
            if (input == null || input.Length == 0)
            {
                return Array.Empty<GestureCue>();
            }

            var list = new List<GestureCue>(input.Length);
            for (int i = 0; i < input.Length; i++)
            {
                GestureCue cue = input[i];
                if (!IsValidTime(cue.t, "gestures", i, warnings))
                {
                    continue;
                }

                if (TeacherNames.IsCueGesture(cue.g))
                {
                    list.Add(cue);
                }
                else if (TeacherNames.IsKnownClip(cue.g))
                {
                    warnings.Add($"gestures[{i}]: \"{cue.g}\" otomatik yönetilir (idle/talk döngüsü), yok sayıldı.");
                }
                else
                {
                    warnings.Add($"gestures[{i}]: bilinmeyen jest \"{cue.g}\", atlandı.");
                }
            }

            SortByTime(list, c => c.t, "gestures", warnings);
            return list.ToArray();
        }

        private static GazeCue[] CleanGaze(GazeCue[] input, List<string> warnings)
        {
            if (input == null || input.Length == 0)
            {
                return Array.Empty<GazeCue>();
            }

            var list = new List<GazeCue>(input.Length);
            for (int i = 0; i < input.Length; i++)
            {
                GazeCue cue = input[i];
                if (!IsValidTime(cue.t, "gaze", i, warnings))
                {
                    continue;
                }

                if (TeacherNames.IsGazeTarget(cue.to))
                {
                    list.Add(cue);
                }
                else
                {
                    warnings.Add($"gaze[{i}]: bilinmeyen bakış hedefi \"{cue.to}\", atlandı.");
                }
            }

            SortByTime(list, c => c.t, "gaze", warnings);
            return list.ToArray();
        }

        /// <summary>Kararlı sıralama (aynı zamanlı işaretlerin sırası korunur).</summary>
        private static void SortByTime<T>(List<T> list, Func<T, float> time, string name, List<string> warnings)
        {
            bool sorted = true;
            for (int i = 1; i < list.Count; i++)
            {
                if (time(list[i]) < time(list[i - 1]))
                {
                    sorted = false;
                    break;
                }
            }
            if (sorted)
            {
                return;
            }

            warnings.Add($"{name}: işaretler zamana göre sıralı değildi, sıralandı.");
            // Insertion sort: kararlı ve bu boyutlar (birkaç yüz öğe) için yeterli.
            for (int i = 1; i < list.Count; i++)
            {
                T item = list[i];
                float t = time(item);
                int j = i - 1;
                while (j >= 0 && time(list[j]) > t)
                {
                    list[j + 1] = list[j];
                    j--;
                }
                list[j + 1] = item;
            }
        }
    }
}
