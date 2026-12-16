using System.Collections.Generic;

namespace UmmanMekdep.Teacher.Demo
{
    /// <summary>
    /// Faz 7: telefon demosunun bütün arayüz metinleri tek tabloda. Varsayılan dil İngilizce ("en").
    /// Türkmence ("tk") ve Rusça ("ru") için aynı anahtarlarla tablo doldurmak yeterlidir: eksik anahtar
    /// İngilizceye düşer. Biçimli metinler string.Format yer tutucuları ({0}, {1}) kullanır.
    /// </summary>
    public static class UiStrings
    {
        public enum Key
        {
            MaleTeacher,
            FemaleTeacher,
            Lod0,
            Lod1,
            TargetFps,       // {0} = 30 / 60
            SampleSentence,
            Board,
            FpsLine,         // {0} = FPS, {1} = en uzun kare (ms)
            TargetLine,      // {0} = hedef FPS, {1} = LOD, {2} = ses gecikmesi telafisi (ms)
            FpsInEditor,
            Gesture,         // {0} = klip adı
            GestureFailed,   // {0} = klip adı
            Loading,         // {0} = cümle
            Playing,         // {0} = cümle
            SamplesDone,
            NoTeacher,
            LoadFailed,      // {0} = paket yolu
            ModelMissing,    // {0} = cinsiyet, {1} = LOD
            TeacherStatus,   // {0} = öğretmen, {1} = LOD, {2} = üçgen sayısı
            AutoThirty,      // düşük uç: 30 FPS'e geçildi
            Starting,        // Faz 7b: açılış ekranı (ilk kare)
        }

        public const string English = "en";
        public const string Turkmen = "tk";
        public const string Russian = "ru";

        /// <summary>Etkin dil kodu. Tablo yoksa ya da anahtar eksikse İngilizce kullanılır.</summary>
        public static string Language { get; set; } = English;

        private static readonly Dictionary<string, Dictionary<Key, string>> Tables =
            new Dictionary<string, Dictionary<Key, string>>
            {
                [English] = new Dictionary<Key, string>
                {
                    [Key.MaleTeacher] = "Male teacher",
                    [Key.FemaleTeacher] = "Female teacher",
                    [Key.Lod0] = "LOD0",
                    [Key.Lod1] = "LOD1 (light)",
                    [Key.TargetFps] = "Target {0} FPS",
                    [Key.SampleSentence] = "Sample sentence (TK + RU)",
                    [Key.Board] = "Board",
                    [Key.FpsLine] = "FPS {0:0.0}  ·  longest frame {1:0} ms",
                    [Key.TargetLine] = "target {0}  ·  LOD{1}  ·  audio latency {2:0} ms",
                    [Key.FpsInEditor] = "FPS (measured on the phone)",
                    [Key.Gesture] = "Gesture: {0}",
                    [Key.GestureFailed] = "Gesture could not be played: {0}",
                    [Key.Loading] = "Loading: {0}",
                    [Key.Playing] = "Playing: {0}",
                    [Key.SamplesDone] = "Sample sentences finished.",
                    [Key.NoTeacher] = "No teacher.",
                    [Key.LoadFailed] = "Packet/audio could not be loaded: {0}",
                    [Key.ModelMissing] = "Model not assigned: {0} LOD{1}",
                    [Key.TeacherStatus] = "{0} · LOD{1} · {2:N0} triangles",
                    [Key.AutoThirty] = "Slow device: target set to 30 FPS",
                    [Key.Starting] = "Loading…",
                },
                // İleride: [Turkmen] = new Dictionary<Key, string> { [Key.MaleTeacher] = "...", ... },
                //          [Russian] = new Dictionary<Key, string> { ... },
            };

        /// <summary>Etkin dildeki metin (yoksa İngilizce, o da yoksa anahtar adı).</summary>
        public static string Get(Key key)
        {
            if (Tables.TryGetValue(Language ?? English, out Dictionary<Key, string> t) && t.TryGetValue(key, out string s))
            {
                return s;
            }
            return Tables[English].TryGetValue(key, out s) ? s : key.ToString();
        }

        public static string Format(Key key, params object[] args) =>
            string.Format(System.Globalization.CultureInfo.InvariantCulture, Get(key), args);

        /// <summary>Bir dilde tanımlı anahtarlar (test: İngilizce tablo eksiksiz mi).</summary>
        public static IReadOnlyCollection<Key> KeysOf(string language) =>
            Tables.TryGetValue(language, out Dictionary<Key, string> t) ? t.Keys : (IReadOnlyCollection<Key>)new Key[0];

        /// <summary>Yeni dil tablosu ekler ya da değiştirir (ör. sunucudan gelen çeviriler).</summary>
        public static void SetTable(string language, IDictionary<Key, string> table)
        {
            Tables[language] = new Dictionary<Key, string>(table);
        }
    }
}
