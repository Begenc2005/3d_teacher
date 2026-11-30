using System;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Sunucudan gelen tek replik paketi. Alan adları JSON ile birebir aynıdır (JsonUtility).
    /// <code>
    /// {"audio":"reply_0412.ogg",
    ///  "visemes":[{"t":0.00,"v":"sil"},{"t":0.08,"v":"SS"}],
    ///  "gestures":[{"t":0.0,"g":"greet"}],
    ///  "gaze":[{"t":2.3,"to":"board"}]}
    /// </code>
    /// Tüm zamanlar saniye cinsindendir ve ses dosyasının başından ölçülür.
    /// </summary>
    [Serializable]
    public sealed class TeacherPacket
    {
        public string audio;
        public VisemeCue[] visemes = Array.Empty<VisemeCue>();
        public GestureCue[] gestures = Array.Empty<GestureCue>();
        public GazeCue[] gaze = Array.Empty<GazeCue>();
    }

    [Serializable]
    public struct VisemeCue
    {
        /// <summary>Başlangıç zamanı (sn).</summary>
        public float t;

        /// <summary>Vizem kodu, ör. "aa" (blendshape adı "viseme_aa").</summary>
        public string v;

        public VisemeCue(float t, string v)
        {
            this.t = t;
            this.v = v;
        }

        public override string ToString() => $"{t:0.###}:{v}";
    }

    [Serializable]
    public struct GestureCue
    {
        public float t;

        /// <summary>Klip adı, ör. "point_board".</summary>
        public string g;

        public GestureCue(float t, string g)
        {
            this.t = t;
            this.g = g;
        }

        public override string ToString() => $"{t:0.###}:{g}";
    }

    [Serializable]
    public struct GazeCue
    {
        public float t;

        /// <summary>"student" veya "board".</summary>
        public string to;

        public GazeCue(float t, string to)
        {
            this.t = t;
            this.to = to;
        }

        public override string ToString() => $"{t:0.###}:{to}";
    }
}
