using System;
using System.Collections.Generic;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Kodda kullanılan TÜM adların tek kaynağı. Adlar docs/kilavuz.md ile harfi harfine aynıdır
    /// (bölüm 4: vizemler, bölüm 5: mimikler, bölüm 6: klipler). Model, Animator veya sunucu
    /// paketi bu adlardan saparsa ilgili bileşen uyarı loglar ve o parçayı atlar.
    /// </summary>
    public static class TeacherNames
    {
        // ------------------------------------------------------------------
        // Vizemler (kılavuz bölüm 4, Oculus/Meta standardı)
        // Paketteki kod "aa" -> blendshape "viseme_aa".
        // ------------------------------------------------------------------

        public const string VisemePrefix = "viseme_";

        public const string VisemeSil = "viseme_sil";
        public const string VisemePP = "viseme_PP";
        public const string VisemeFF = "viseme_FF";
        public const string VisemeTH = "viseme_TH";
        public const string VisemeDD = "viseme_DD";
        public const string Visemekk = "viseme_kk";
        public const string VisemeCH = "viseme_CH";
        public const string VisemeSS = "viseme_SS";
        public const string Visemenn = "viseme_nn";
        public const string VisemeRR = "viseme_RR";
        public const string Visemeaa = "viseme_aa";
        public const string VisemeE = "viseme_E";
        public const string Visemeih = "viseme_ih";
        public const string Visemeoh = "viseme_oh";
        public const string Visemeou = "viseme_ou";

        /// <summary>Paket kodu "sil" (sessizlik). Tanınmayan kodlar buna dönüştürülür.</summary>
        public const string SilenceCode = "sil";

        /// <summary>Paketteki 15 vizem kodu. Sıra, <see cref="VisemeBlendShapes"/> ile aynıdır.</summary>
        public static readonly string[] VisemeCodes =
        {
            "sil", "PP", "FF", "TH", "DD", "kk", "CH", "SS", "nn", "RR", "aa", "E", "ih", "oh", "ou",
        };

        /// <summary>Modeldeki 15 vizem blendshape adı. İndeks = vizem indeksi.</summary>
        public static readonly string[] VisemeBlendShapes =
        {
            VisemeSil, VisemePP, VisemeFF, VisemeTH, VisemeDD, Visemekk, VisemeCH, VisemeSS,
            Visemenn, VisemeRR, Visemeaa, VisemeE, Visemeih, Visemeoh, Visemeou,
        };

        public static int VisemeCount => VisemeCodes.Length;

        // ------------------------------------------------------------------
        // Mimikler (kılavuz bölüm 5, Apple ARKit adları)
        // ------------------------------------------------------------------

        public const string EyeBlinkLeft = "eyeBlinkLeft";
        public const string EyeBlinkRight = "eyeBlinkRight";
        public const string EyeSquintLeft = "eyeSquintLeft";
        public const string EyeSquintRight = "eyeSquintRight";
        public const string BrowInnerUp = "browInnerUp";
        public const string BrowOuterUpLeft = "browOuterUpLeft";
        public const string BrowOuterUpRight = "browOuterUpRight";
        public const string BrowDownLeft = "browDownLeft";
        public const string BrowDownRight = "browDownRight";
        public const string MouthSmileLeft = "mouthSmileLeft";
        public const string MouthSmileRight = "mouthSmileRight";
        public const string MouthPressLeft = "mouthPressLeft";
        public const string MouthPressRight = "mouthPressRight";

        public static readonly string[] ExpressionBlendShapes =
        {
            EyeBlinkLeft, EyeBlinkRight, EyeSquintLeft, EyeSquintRight, BrowInnerUp,
            BrowOuterUpLeft, BrowOuterUpRight, BrowDownLeft, BrowDownRight,
            MouthSmileLeft, MouthSmileRight, MouthPressLeft, MouthPressRight,
        };

        // ------------------------------------------------------------------
        // Animasyon klipleri / Animator durumları (kılavuz bölüm 6)
        // Animator'daki durum (state) adları klip adlarıyla aynı olmalıdır.
        // ------------------------------------------------------------------

        public const string IdleBreathe = "idle_breathe";
        public const string Talk1 = "talk_1";
        public const string Talk2 = "talk_2";
        public const string Talk3 = "talk_3";
        public const string Listen = "listen";
        public const string Greet = "greet";
        public const string PointBoard = "point_board";
        public const string Explain = "explain";
        public const string Think = "think";
        public const string Nod = "nod";
        public const string Praise = "praise";
        public const string Encourage = "encourage";

        /// <summary>Konuşma sırasında dönüşümlü çalınan döngü klipleri.</summary>
        public static readonly string[] TalkClips = { Talk1, Talk2, Talk3 };

        /// <summary>Sunucunun paketteki "gestures" listesiyle çağırabileceği klipler.</summary>
        public static readonly string[] CueGestures =
        {
            Listen, Greet, PointBoard, Explain, Think, Nod, Praise, Encourage,
        };

        /// <summary>Kılavuzdaki 12 klibin tamamı.</summary>
        public static readonly string[] AllClips =
        {
            IdleBreathe, Talk1, Talk2, Talk3, Listen, Greet, PointBoard, Explain, Think, Nod, Praise, Encourage,
        };

        /// <summary>Döngü olarak çalınan klipler (bitince kendiliğinden kapanmaz).</summary>
        public static readonly string[] LoopingClips = { IdleBreathe, Talk1, Talk2, Talk3, Listen };

        // Animator katman adları (Animator Controller hazırlanırken bu adlar kullanılmalı).
        public const string BaseLayer = "Base Layer";
        public const string GestureLayer = "Gestures";

        // ------------------------------------------------------------------
        // Bakış hedefleri (paketteki "gaze[].to")
        // ------------------------------------------------------------------

        public const string GazeStudent = "student";
        public const string GazeBoard = "board";

        public static readonly string[] GazeTargets = { GazeStudent, GazeBoard };

        // ------------------------------------------------------------------
        // Kemikler (kılavuz bölüm 3: Unity Humanoid, Mixamo adları)
        // Önce Humanoid eşlemesi (HumanBodyBones.LeftEye/RightEye) denenir; yoksa ad ile aranır.
        // Ücretsiz modellerde sık görülen varyantlar da listede.
        // ------------------------------------------------------------------

        public static readonly string[] LeftEyeBoneNames =
        {
            "mixamorig:LeftEye", "mixamorig_LeftEye", "LeftEye", "Eye_L", "eye.L", "EyeLeft", "Left_Eye",
        };

        public static readonly string[] RightEyeBoneNames =
        {
            "mixamorig:RightEye", "mixamorig_RightEye", "RightEye", "Eye_R", "eye.R", "EyeRight", "Right_Eye",
        };

        // ------------------------------------------------------------------
        // Yardımcılar
        // ------------------------------------------------------------------

        private static readonly Dictionary<string, int> VisemeIndexByCode = BuildIndex(VisemeCodes, StringComparer.Ordinal);
        private static readonly Dictionary<string, int> VisemeIndexByCodeIgnoreCase = BuildIndex(VisemeCodes, StringComparer.OrdinalIgnoreCase);

        /// <summary>"aa" -> "viseme_aa". Kod doğrulanmaz.</summary>
        public static string VisemeCodeToBlendShape(string code) => VisemePrefix + code;

        /// <summary>Kodu tam eşleşmeyle (büyük/küçük harf duyarlı) arar. Bulunamazsa -1.</summary>
        public static int VisemeIndexOf(string code)
        {
            return code != null && VisemeIndexByCode.TryGetValue(code, out int i) ? i : -1;
        }

        /// <summary>Kodu büyük/küçük harf duyarsız arar ("AA" -> "aa"). 15 kod bu şekilde de benzersizdir.</summary>
        public static int VisemeIndexOfIgnoreCase(string code)
        {
            return code != null && VisemeIndexByCodeIgnoreCase.TryGetValue(code, out int i) ? i : -1;
        }

        public static bool IsKnownVisemeCode(string code) => VisemeIndexOf(code) >= 0;

        public static bool IsCueGesture(string name) => Array.IndexOf(CueGestures, name) >= 0;

        public static bool IsKnownClip(string name) => Array.IndexOf(AllClips, name) >= 0;

        public static bool IsLoopingClip(string name) => Array.IndexOf(LoopingClips, name) >= 0;

        public static bool IsGazeTarget(string name) => Array.IndexOf(GazeTargets, name) >= 0;

        private static Dictionary<string, int> BuildIndex(string[] items, StringComparer comparer)
        {
            var dict = new Dictionary<string, int>(items.Length, comparer);
            for (int i = 0; i < items.Length; i++)
            {
                dict[items[i]] = i;
            }
            return dict;
        }
    }
}
