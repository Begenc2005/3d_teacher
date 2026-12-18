using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 7d: anlamsal el ölçüsü. Her karede iki el için yalnız kemik konumlarından:
    /// - parmak yönü f = bilek -> orta parmak kökü; a = serçe kökü -> işaret kökü (f'ye dik, başparmak tarafı);
    /// - avuç normali n = elin eklem çerçevesinin avuç ekseni (parmak kökleri düzlemine dik, avuç içinden dışarı;
    ///   sağ elde f x a'nın tersi, sol elde kendisi: fiziksel, sağ el kuralıyla). Unity sol elli: Vector3.Cross fiziksel
    ///   çarpımın tersini verir, bu yüzden Unity'de n = s * Cross(f, a), s = +1 sağ, -1 sol;
    /// - başparmak t = başparmak ucu - avuç merkezi, avuç düzleminde ve f'ye dik: el tipi denetimi (f x t).n işareti
    ///   (fiziksel: sağ elde -, sol elde +; Unity'de s * Dot(Cross(f, t), n) > 0);
    /// - ön kol burulması (dirsekten ele, pronasyon - / supinasyon +, derece): dirsek menteşe ekseni e (dirsek
    ///   bükükken üst kol x ön kol; Humanoid'de ön kol yalnız menteşe + kendi ekseni çevresinde döner, bu yüzden bu,
    ///   üst kolun çerçevesindeki sabit eksenle aynıdır; kol düze yakınken, 10-25° arası, dinlenmede öğrenilmiş
    ///   sabit eksene geçilir) ön kola dik düzlemde
    ///   nötr (başparmak yukarı, avuç gövdeye/içe) yönü verir: ref = -s * e; burulma = ref'ten n'ye ön kol çevresindeki
    ///   açı (sağ elde sağ el kuralıyla +, sol elde aynalı). Avuç yukarı (ön kol önde) = +90, avuç aşağı = -90.
    /// Sözleşmeler <see cref="Check"/>: klibin "ana karelerinde" (jestin tutuşları: el dinlenmedeki yerinden en uzak
    /// konumunun yarısından fazla uzakta, dinlenme yüksekliğinin 5 cm'den fazla altında değil ve yavaş, &lt; 0,35 m/sn;
    /// yana sarkan el ve hızlı geçişler değil) el yönü, bütün karelerde burulma sınırı ve kareden kareye burulma
    /// sıçraması. Tools/blender/anim/clips_spec.py HAND_CONTRACT / HAND_LIMIT aynı türleri ve paylı sınırları kurar.
    /// </summary>
    public static class HandSemantics
    {
        public const float MaxTwist = 90f;          // ön kol toplam burulması (pronasyon/supinasyon)
        public const float MaxTwistStep = 15f;      // kareden kareye (30 kare/sn)
        public const float Wrap = 90f;              // bundan büyük kare sıçraması: ±180 atlaması
        public const float OpenUpCam = 0.3f;        // avuç·yukarı + avuç·kameraya
        public const float FingerToBody = 0.5f;     // parmak·(gövde merkezine doğru) üst sınırı
        public const float PalmToBody = 0.5f;       // avuç·(gövdeye doğru) üst sınırı (açık jestler)
        public const float PalmDown = 0.5f;         // avuç·aşağı üst sınırı (açık jestler)
        public const float GestureFraction = 0.5f;  // ana kare: dinlenmeden uzaklık >= bu oran * en büyük uzaklık
        public const float GestureMin = 0.12f;      // en büyük uzaklık bundan küçükse el jest yapmıyor (m)
        public const float GestureBelow = 0.05f;    // ana kare: avuç merkezi dinlenme yüksekliğinin bundan fazla altında değil (m)
        public const float GestureSpeed = 0.35f;    // ana kare: avuç merkezi hızı bundan küçük (m/sn; tutuş, geçiş değil)
        public const float Fps = 30f;
        public const float MaxCurl = 65f;           // point_board açık el: f ile orta parmak (kök->uç) arası açı
        // encourage hedef pozu: avuç YUKARI ve hafif öğrenciye, parmaklar öğrenciye, başparmak dışa/yukarı,
        // el bel-göğüs arası (kalça->boyun ekseninde oran)
        public const float OfferUp = 0.6f, OfferCam = 0f, OfferFingers = 0.3f, OfferLow = 0.2f, OfferHigh = 0.8f;
        /// <summary>encourage tek elli jesttir: davet eden el sağ el; öteki el yana sarkar (genel açık el kuralları).</summary>
        public const string OfferSide = "Right";
        // Faz 7d (inceleme): encourage'ın davetkâr eli açık ve rahat: parmaklar neredeyse düz (her parmakta, işaretten
        // serçeye, MCP + PIP + DIP bükümü toplamı; hedef MCP 5-15°, PIP 10-20°, DIP 5-10°), parmak uçları öğrenciye
        // (bilek -> orta parmak ucu · kamera, 3B), bilek hafif ekstansiyonda (0-20°), dirsek ~100-120° (iç açı;
        // kemik konumlarından ölçü payı ±5°). Telefonda görülen "pençe" (uçlar yukarı/öğretmene kıvrık) bunu bozar.
        public const float OfferCurlSum = 45f, OfferFingerCam = 0.5f, OfferWristExt = 20f;
        public const float OfferElbowLo = 95f, OfferElbowHi = 125f;

        public enum Kind
        {
            Rest,       // idle_breathe, listen, nod: eller birleşik dinlenmede; yalnız burulma kuralları
            Open,       // explain, encourage, praise, talk_*: avuç yukarı/öğrenciye açık
            Present,    // point_board: açık avuç tahtaya/öğrenciye sunar
            Heart,      // greet: sağ el kalpte, avuç göğse
            Chin,       // think: el çenede (yön serbest), burulma kuralları
        }

        public static Kind ContractFor(string clip)
        {
            switch (clip)
            {
                case TeacherNames.Explain:
                case TeacherNames.Encourage:
                case TeacherNames.Praise:
                case TeacherNames.Talk1:
                case TeacherNames.Talk2:
                case TeacherNames.Talk3:
                    return Kind.Open;
                case TeacherNames.PointBoard:
                    return Kind.Present;
                case TeacherNames.Greet:
                    return Kind.Heart;
                case TeacherNames.Think:
                    return Kind.Chin;
                default:
                    return Kind.Rest;
            }
        }

        public static string Describe(Kind k)
        {
            switch (k)
            {
                case Kind.Open:
                    return $"avuç·yukarı+avuç·kamera > {OpenUpCam}, avuç·gövde ≤ {PalmToBody}, avuç·aşağı ≤ {PalmDown}, parmak·gövde < {FingerToBody}";
                case Kind.Present:
                    return $"açık el (parmak kıvrımı ≤ {MaxCurl}°), max(avuç·kamera, avuç·tahta) > {OpenUpCam}, parmak·gövde < {FingerToBody}";
                case Kind.Heart:
                    return "avuç göğse (avuç·gövde ≥ 0,3)";
                case Kind.Chin:
                    return "el çenede: yön serbest";
                default:
                    return "dinlenme: yön serbest";
            }
        }

        /// <summary>Klibin sözleşmesi, klibe özgü ek koşullarla (günlük için).</summary>
        public static string DescribeClip(string clip)
        {
            string d = Describe(ContractFor(clip));
            if (clip == TeacherNames.Encourage)
            {
                d += $"; encourage ({OfferSide} el): avuç·yukarı ≥ {OfferUp}, avuç·kamera ≥ {OfferCam} (hafif öğrenciye), " +
                     $"parmak·öğrenci (yatay) > {OfferFingers}, başparmak dışa/yukarı, el bel-göğüs arası " +
                     $"(kalça->boyun oranı {OfferLow}..{OfferHigh}); açık el: parmak kıvrım toplamı (MCP+PIP+DIP) ≤ {OfferCurlSum}°, " +
                     $"parmak ucu·kamera ≥ {OfferFingerCam}, bilek ekstansiyonu ≤ {OfferWristExt}°, dirsek iç açısı " +
                     $"{OfferElbowLo}..{OfferElbowHi}° (~100-120)";
            }
            return d;
        }

        public struct Sample
        {
            public Vector3 N, F, T, C;
            public float Twist, Bend, Curl;
            public float UpCam, NCam, NUp, NBody, FBody, FCamH, NBoard, ThumbOutUp, Handed, Rise;
            /// <summary>Parmak bükümü (derece, avuca doğru +): [işaret, orta, yüzük, serçe][MCP, PIP, DIP].</summary>
            public float[,] Flex;
            /// <summary>En kıvrık parmağın MCP + PIP + DIP toplamı; bilek -> orta parmak ucu · kamera; bilek
            /// ekstansiyonu (+ = el sırtına doğru); dirsek iç açısı; parmak ucu ekseni varsayımının en büyük sapması.</summary>
            public float CurlSum, FingerCam, WristExt, Elbow, TipAxisError;

            public string FlexText()
            {
                if (Flex == null)
                {
                    return "-";
                }
                var parts = new List<string>();
                for (int i = 0; i < 4; i++)
                {
                    parts.Add($"{FingerNames[i]} {Flex[i, 0]:F0}/{Flex[i, 1]:F0}/{Flex[i, 2]:F0}");
                }
                return string.Join(", ", parts);
            }
        }

        public static readonly string[] FingerNames = { "işaret", "orta", "yüzük", "serçe" };

        /// <summary>a'dan b'ye bükülme açısı, k'ye dik düzlemde; + = n (avuç) tarafına (el kuralından bağımsız).</summary>
        public static float SignedFlex(Vector3 a, Vector3 b, Vector3 k, Vector3 n)
        {
            Vector3 ap = Vector3.ProjectOnPlane(a, k), bp = Vector3.ProjectOnPlane(b, k);
            float ang = Vector3.Angle(ap, bp);
            Vector3 side = Vector3.ProjectOnPlane(n, ap);
            return Vector3.Dot(bp, side) >= 0f ? ang : -ang;
        }

        /// <summary>Uç falanksın yönü: kemiğin kendi ekseni. Ara falanksın yerel çerçevesinde çocuğa (uç falanks) giden
        /// yön temel eksenlerden birine oturur (FBX: kemik ekseni Y); aynı yerel eksen uç falanksta parmak ucunu gösterir.
        /// Döndürülen: (dünya yönü, varsayımın sapması derece).</summary>
        public static (Vector3 dir, float err) TipDirection(Transform mid, Transform distal)
        {
            Vector3 loc = Quaternion.Inverse(mid.rotation) * (distal.position - mid.position).normalized;
            Vector3 ax = Vector3.zero;
            float best = -1f;
            foreach (Vector3 e in new[] { Vector3.right, Vector3.up, Vector3.forward })
            {
                float d = Vector3.Dot(loc, e);
                if (Mathf.Abs(d) > best)
                {
                    best = Mathf.Abs(d);
                    ax = d >= 0f ? e : -e;
                }
            }
            return (distal.rotation * ax, Vector3.Angle(loc, ax));
        }

        /// <summary>Geometrik menteşenin ağırlığı dirsek bükülmesi bu iki açı (derece) arasında 0'dan 1'e çıkar.</summary>
        public const float GeoBendFrom = 10f, GeoBendFull = 25f;

        /// <summary>Bir öğretmenin bir eli: kemikler ve üst kol çerçevesindeki dirsek menteşe ekseni.</summary>
        public sealed class Rig
        {
            public string Side;
            public float S;
            public Transform Upper, OtherUpper, Lower, Hand, Index, Middle, Little, ThumbTip, MiddleTip, Hips, Neck;
            /// <summary>[işaret, orta, yüzük, serçe][proksimal, orta, uç].</summary>
            public Transform[,] Fingers;
            public Vector3 HingeLocal;
            public bool HingeKnown;

            public static Rig Bind(Animator animator, bool left)
            {
                Transform B(HumanBodyBones l, HumanBodyBones r) => animator.GetBoneTransform(left ? l : r);
                var rig = new Rig
                {
                    Side = left ? "Left" : "Right",
                    S = left ? -1f : 1f,
                    Upper = B(HumanBodyBones.LeftUpperArm, HumanBodyBones.RightUpperArm),
                    OtherUpper = B(HumanBodyBones.RightUpperArm, HumanBodyBones.LeftUpperArm),
                    Lower = B(HumanBodyBones.LeftLowerArm, HumanBodyBones.RightLowerArm),
                    Hand = B(HumanBodyBones.LeftHand, HumanBodyBones.RightHand),
                    Index = B(HumanBodyBones.LeftIndexProximal, HumanBodyBones.RightIndexProximal),
                    Middle = B(HumanBodyBones.LeftMiddleProximal, HumanBodyBones.RightMiddleProximal),
                    Little = B(HumanBodyBones.LeftLittleProximal, HumanBodyBones.RightLittleProximal),
                    ThumbTip = B(HumanBodyBones.LeftThumbDistal, HumanBodyBones.RightThumbDistal),
                    MiddleTip = B(HumanBodyBones.LeftMiddleDistal, HumanBodyBones.RightMiddleDistal),
                    Hips = animator.GetBoneTransform(HumanBodyBones.Hips),
                    Neck = animator.GetBoneTransform(HumanBodyBones.Neck),
                };
                HumanBodyBones[] first = left
                    ? new[] { HumanBodyBones.LeftIndexProximal, HumanBodyBones.LeftMiddleProximal, HumanBodyBones.LeftRingProximal, HumanBodyBones.LeftLittleProximal }
                    : new[] { HumanBodyBones.RightIndexProximal, HumanBodyBones.RightMiddleProximal, HumanBodyBones.RightRingProximal, HumanBodyBones.RightLittleProximal };
                rig.Fingers = new Transform[4, 3];
                for (int i = 0; i < 4; i++)
                {
                    for (int j = 0; j < 3; j++)
                    {
                        // HumanBodyBones: her parmakta Proximal, Intermediate, Distal art arda
                        rig.Fingers[i, j] = animator.GetBoneTransform((HumanBodyBones)((int)first[i] + j));
                    }
                }
                return rig;
            }

            public bool Complete => Upper && OtherUpper && Lower && Hand && Index && Middle && Little && ThumbTip && MiddleTip && Hips && Neck &&
                                    Fingers.Cast<Transform>().All(t => t);

            /// <summary>Dirsek menteşe ekseni üst kolun çerçevesinde (dirsek bükükken ölçülür, sonra sabit). Kol düze yakınken
            /// (bükülme &lt; <see cref="GeoBendFull"/>) geometrik menteşe belirsizleşir; o zaman bu eksene geçilir.</summary>
            public bool LearnHinge(float minBend = GeoBendFrom)
            {
                Vector3 u = (Lower.position - Upper.position).normalized;
                Vector3 d = (Hand.position - Lower.position).normalized;
                if (Vector3.Angle(u, d) < minBend)
                {
                    return false;
                }
                HingeLocal = Quaternion.Inverse(Upper.rotation) * Vector3.Cross(u, d).normalized;
                HingeKnown = true;
                return true;
            }

            public Sample Measure(Vector3 camera, Vector3? board)
            {
                var s = new Sample();
                Vector3 h = Hand.position, md = Middle.position;
                Vector3 f = (md - h).normalized;
                Vector3 a = Index.position - Little.position;
                a = (a - f * Vector3.Dot(a, f)).normalized;
                Vector3 n = (S * Vector3.Cross(f, a)).normalized;
                Vector3 c = 0.5f * (h + md);
                s.N = n;
                s.F = f;
                s.C = c;
                // başparmak: avuç düzleminde, f'ye dik
                Vector3 t = ThumbTip.position - c;
                t -= n * Vector3.Dot(t, n);
                t -= f * Vector3.Dot(t, f);
                s.T = t.sqrMagnitude > 1e-8f ? t.normalized : Vector3.zero;
                s.Handed = S * Vector3.Dot(Vector3.Cross(f, s.T), n);
                // ön kol burulması
                Vector3 u = (Lower.position - Upper.position).normalized;
                Vector3 dd = (h - Lower.position).normalized;
                s.Bend = Vector3.Angle(u, dd);
                // menteşe: dirsek bükükken üst kol x ön kol (geometrik; Humanoid dirseği saf menteşedir, Blender tarafı
                // build_clips.hinge_axis aynı tanımı kullanır), kol düze yakınken öğrenilmiş eksen
                Vector3 geo = Vector3.Cross(u, dd);
                Vector3 hinge = geo.sqrMagnitude > 1e-12f ? geo.normalized : Vector3.zero;
                if (HingeKnown)
                {
                    Vector3 loc = Upper.rotation * HingeLocal;
                    loc = (loc - dd * Vector3.Dot(loc, dd)).normalized;
                    float tb = Mathf.Clamp01((s.Bend - GeoBendFrom) / (GeoBendFull - GeoBendFrom));
                    float w = tb * tb * tb * (tb * (6f * tb - 15f) + 10f);
                    hinge = hinge == Vector3.zero || w <= 0f ? loc : (hinge * w + loc * (1f - w)).normalized;
                }
                hinge = (hinge - dd * Vector3.Dot(hinge, dd)).normalized;
                Vector3 refv = S * hinge;                  // nötr: avuç içe (Unity Cross = -fiziksel menteşe)
                Vector3 nn = (n - dd * Vector3.Dot(n, dd)).normalized;
                float ang = Mathf.Atan2(-Vector3.Dot(Vector3.Cross(refv, nn), dd), Vector3.Dot(refv, nn)) * Mathf.Rad2Deg;
                s.Twist = S * ang;
                // yönler
                Vector3 up = Vector3.up;
                Vector3 cam = (camera - c).normalized;
                s.NUp = Vector3.Dot(n, up);
                s.NCam = Vector3.Dot(n, cam);
                s.UpCam = s.NUp + s.NCam;
                Vector3 hp = Hips.position, ax = Neck.position - hp;
                float k = Mathf.Clamp01(Vector3.Dot(c - hp, ax) / ax.sqrMagnitude);
                Vector3 toBody = (hp + ax * k - c).normalized;
                s.Rise = Vector3.Dot(c - hp, ax) / ax.sqrMagnitude;
                s.NBody = Vector3.Dot(n, toBody);
                s.FBody = Vector3.Dot(f, toBody);
                Vector3 camH = Vector3.ProjectOnPlane(cam, up).normalized;
                s.FCamH = Vector3.Dot(Vector3.ProjectOnPlane(f, up).normalized, camH);
                s.NBoard = board.HasValue ? Vector3.Dot(n, (board.Value - c).normalized) : 0f;
                Vector3 lateral = (Upper.position - OtherUpper.position).normalized;   // bu elin dışarısı
                s.ThumbOutUp = Vector3.Dot(s.T, lateral) + Vector3.Dot(s.T, up);
                Vector3 m2 = MiddleTip.position - md;
                s.Curl = m2.sqrMagnitude > 1e-8f ? Vector3.Angle(f, m2) : 0f;
                // parmak bükümleri: her eklemde parmağın kendi bükülme düzleminde (proksimal falanks x avuç normaline dik;
                // yana açılma sayılmaz): MCP = bilek->parmak kökü ile proksimal, PIP, DIP; uç yönü uç falanksın ekseni
                s.Flex = new float[4, 3];
                s.CurlSum = -999f;
                for (int i = 0; i < 4; i++)
                {
                    Transform p0 = Fingers[i, 0], p1 = Fingers[i, 1], p2 = Fingers[i, 2];
                    (Vector3 tipDir, float err) = TipDirection(p1, p2);
                    s.TipAxisError = Mathf.Max(s.TipAxisError, err);
                    Vector3[] seg = { p0.position - h, p1.position - p0.position, p2.position - p1.position, tipDir };
                    Vector3 kf = Vector3.Cross(seg[1], n).normalized;
                    float sum = 0f;
                    for (int j = 0; j < 3; j++)
                    {
                        s.Flex[i, j] = SignedFlex(seg[j], seg[j + 1], kf, n);
                        sum += s.Flex[i, j];
                    }
                    s.CurlSum = Mathf.Max(s.CurlSum, sum);
                    if (i == 1)
                    {
                        Vector3 tip = p2.position + tipDir * (p2.position - p1.position).magnitude;
                        s.FingerCam = Vector3.Dot((tip - h).normalized, cam);
                    }
                }
                // bilek: el (bilek -> orta parmak kökü) ön kola göre avuç düzleminde; + = el sırtına (ekstansiyon)
                Vector3 kw = Vector3.Cross(dd, n).normalized;
                s.WristExt = -SignedFlex(dd, f, kw, n);
                s.Elbow = 180f - s.Bend;
                return s;
            }
        }

        /// <summary>Bir klip, bir el: kare dizisi ve dinlenmedeki avuç merkezi (öğretmenin kök çerçevesinde).</summary>
        public sealed class Track
        {
            public string Side;
            public readonly List<Sample> Frames = new List<Sample>();
            public readonly List<Vector3> LocalCenters = new List<Vector3>();
            public Vector3 RestLocal;
        }

        public sealed class Report
        {
            public readonly List<string> Failures = new List<string>();
            public string Summary = "";
            public float MaxAbsTwist, MaxStep;
            public int GestureFrames;
        }

        /// <summary>Sözleşmeyi bir klibin bir elinde denetler.</summary>
        public static Report Check(string who, string clip, Track tr)
        {
            var rep = new Report();
            Kind kind = ContractFor(clip);
            int n = tr.Frames.Count;
            string tag = $"{who} {clip} {tr.Side}";
            if (n == 0)
            {
                rep.Failures.Add(tag + ": kare yok");
                return rep;
            }
            // burulma: bütün kareler
            int worstAt = 0, stepAt = 0;
            for (int i = 0; i < n; i++)
            {
                float tw = tr.Frames[i].Twist;
                if (Mathf.Abs(tw) > rep.MaxAbsTwist)
                {
                    rep.MaxAbsTwist = Mathf.Abs(tw);
                    worstAt = i;
                }
                if (i > 0)
                {
                    float step = Mathf.Abs(Mathf.DeltaAngle(tr.Frames[i - 1].Twist, tw));
                    if (step > rep.MaxStep)
                    {
                        rep.MaxStep = step;
                        stepAt = i;
                    }
                }
            }
            if (rep.MaxAbsTwist > MaxTwist)
            {
                rep.Failures.Add($"{tag}: ön kol burulması {tr.Frames[worstAt].Twist:F0}° (kare {worstAt}) > ±{MaxTwist}°");
            }
            if (rep.MaxStep > Wrap)
            {
                rep.Failures.Add($"{tag}: ±180 atlaması: burulma kare {stepAt - 1}->{stepAt} {tr.Frames[stepAt - 1].Twist:F0}° -> {tr.Frames[stepAt].Twist:F0}°");
            }
            else if (rep.MaxStep > MaxTwistStep)
            {
                rep.Failures.Add($"{tag}: burulma sıçraması {rep.MaxStep:F1}°/kare (kare {stepAt}) > {MaxTwistStep}°");
            }
            int badHand = Enumerable.Range(0, n).FirstOrDefault(i => tr.Frames[i].Handed <= 0f && tr.Frames[i].T != Vector3.zero);
            if (tr.Frames[badHand].Handed <= 0f && tr.Frames[badHand].T != Vector3.zero)
            {
                rep.Failures.Add($"{tag}: başparmak avucun yanlış tarafında (el tipi, kare {badHand}: {tr.Frames[badHand].Handed:F2})");
            }
            // ana kareler (tutuşlar): el dinlenmedeki yerinden en uzak konumunun GestureFraction'ı kadar uzakta,
            // dinlenme yüksekliğinin GestureBelow'dan fazla altında değil ve yavaş (merkezî fark, kök çerçevesinde)
            float dmax = tr.LocalCenters.Max(p => (p - tr.RestLocal).magnitude);
            var key = new List<int>();
            if (dmax >= GestureMin)
            {
                for (int i = 0; i < n; i++)
                {
                    Vector3 p = tr.LocalCenters[i];
                    int a = Mathf.Max(0, i - 1), b = Mathf.Min(n - 1, i + 1);
                    float speed = b > a ? (tr.LocalCenters[b] - tr.LocalCenters[a]).magnitude / (b - a) * Fps : 0f;
                    if ((p - tr.RestLocal).magnitude >= GestureFraction * dmax && p.y >= tr.RestLocal.y - GestureBelow &&
                        speed < GestureSpeed)
                    {
                        key.Add(i);
                    }
                }
            }
            rep.GestureFrames = key.Count;
            float minUpCam = 9f, maxFBody = -9f, maxNBody = -9f, minNBody = 9f, maxDown = -9f, minPresent = 9f, maxCurl = 0f;
            float minFCam = 9f, minThumb = 9f, minNUp = 9f, minNCam = 9f, minRise = 9f, maxRise = -9f;
            float maxCurlSum = -999f, minFingerCam = 9f, maxWristExt = -999f, minElbow = 999f, maxElbow = -999f;
            int curlAt = -1;
            foreach (int i in key)
            {
                Sample s = tr.Frames[i];
                minUpCam = Mathf.Min(minUpCam, s.UpCam);
                maxFBody = Mathf.Max(maxFBody, s.FBody);
                maxNBody = Mathf.Max(maxNBody, s.NBody);
                minNBody = Mathf.Min(minNBody, s.NBody);
                maxDown = Mathf.Max(maxDown, -s.NUp);
                minPresent = Mathf.Min(minPresent, Mathf.Max(s.NCam, s.NBoard));
                maxCurl = Mathf.Max(maxCurl, s.Curl);
                minFCam = Mathf.Min(minFCam, s.FCamH);
                minThumb = Mathf.Min(minThumb, s.ThumbOutUp);
                minNUp = Mathf.Min(minNUp, s.NUp);
                minNCam = Mathf.Min(minNCam, s.NCam);
                minRise = Mathf.Min(minRise, s.Rise);
                maxRise = Mathf.Max(maxRise, s.Rise);
                if (s.CurlSum > maxCurlSum)
                {
                    maxCurlSum = s.CurlSum;
                    curlAt = i;
                }
                minFingerCam = Mathf.Min(minFingerCam, s.FingerCam);
                maxWristExt = Mathf.Max(maxWristExt, s.WristExt);
                minElbow = Mathf.Min(minElbow, s.Elbow);
                maxElbow = Mathf.Max(maxElbow, s.Elbow);
            }
            string first = key.Count > 0 ? key[0].ToString() : "-", last = key.Count > 0 ? key[key.Count - 1].ToString() : "-";
            rep.Summary = $"{tag}: {n} kare, burulma en çok {rep.MaxAbsTwist:F0}°, sıçrama en çok {rep.MaxStep:F1}°/kare, " +
                          $"ana kare {key.Count} ({first}-{last})";
            if (key.Count == 0)
            {
                rep.Summary += " (jest yok)";
                return rep;
            }
            rep.Summary += $", avuç·yukarı+kamera en az {minUpCam:F2}, parmak·gövde en çok {maxFBody:F2}, avuç·gövde {minNBody:F2}..{maxNBody:F2}, " +
                           $"avuç·aşağı en çok {maxDown:F2}";
            switch (kind)
            {
                case Kind.Open:
                    if (minUpCam <= OpenUpCam)
                    {
                        rep.Failures.Add($"{tag}: avuç yukarı/öğrenciye değil (avuç·yukarı+avuç·kamera en az {minUpCam:F2} ≤ {OpenUpCam})");
                    }
                    if (maxNBody > PalmToBody)
                    {
                        rep.Failures.Add($"{tag}: avuç gövdeye dönük (avuç·gövde {maxNBody:F2} > {PalmToBody})");
                    }
                    if (maxDown > PalmDown)
                    {
                        rep.Failures.Add($"{tag}: avuç aşağı dönük (avuç·aşağı {maxDown:F2} > {PalmDown})");
                    }
                    if (maxFBody >= FingerToBody)
                    {
                        rep.Failures.Add($"{tag}: parmaklar gövdeye doğru (parmak·gövde {maxFBody:F2} ≥ {FingerToBody})");
                    }
                    if (clip == TeacherNames.Encourage && tr.Side == OfferSide)
                    {
                        rep.Summary += $", avuç·yukarı en az {minNUp:F2}, avuç·kamera en az {minNCam:F2}, " +
                                       $"parmak·öğrenci (yatay) en az {minFCam:F2}, başparmak dışa+yukarı en az {minThumb:F2}, " +
                                       $"yükseklik {minRise:F2}..{maxRise:F2}";
                        if (minNUp < OfferUp)
                        {
                            rep.Failures.Add($"{tag}: avuç yukarı değil (avuç·yukarı en az {minNUp:F2} < {OfferUp})");
                        }
                        if (minNCam < OfferCam)
                        {
                            rep.Failures.Add($"{tag}: avuç öğrenciden öteye dönük (avuç·kamera en az {minNCam:F2} < {OfferCam})");
                        }
                        if (minFCam <= OfferFingers)
                        {
                            rep.Failures.Add($"{tag}: parmaklar öğrenciye doğru değil (parmak·kamera yatay en az {minFCam:F2} ≤ {OfferFingers})");
                        }
                        if (minRise < OfferLow || maxRise > OfferHigh)
                        {
                            rep.Failures.Add($"{tag}: el bel-göğüs arasında değil (kalça->boyun oranı {minRise:F2}..{maxRise:F2})");
                        }
                        if (minThumb <= 0f)
                        {
                            rep.Failures.Add($"{tag}: başparmak dışa/yukarı değil ({minThumb:F2})");
                        }
                        // açık, davetkâr el (pençe değil)
                        rep.Summary += $", parmak kıvrım toplamı en çok {maxCurlSum:F0}° (kare {curlAt}: {tr.Frames[curlAt].FlexText()}), " +
                                       $"parmak ucu·kamera en az {minFingerCam:F2}, bilek ekstansiyonu en çok {maxWristExt:F0}°, " +
                                       $"dirsek {minElbow:F0}..{maxElbow:F0}°";
                        if (maxCurlSum > OfferCurlSum)
                        {
                            rep.Failures.Add($"{tag}: parmaklar pençe gibi kıvrık (parmak kıvrım toplamı {maxCurlSum:F0}° > {OfferCurlSum}°, " +
                                             $"kare {curlAt}: {tr.Frames[curlAt].FlexText()})");
                        }
                        if (minFingerCam < OfferFingerCam)
                        {
                            rep.Failures.Add($"{tag}: parmak uçları öğrenciye uzanmıyor (parmak ucu·kamera en az {minFingerCam:F2} < {OfferFingerCam})");
                        }
                        if (maxWristExt > OfferWristExt)
                        {
                            rep.Failures.Add($"{tag}: bilek fazla geriye bükük (ekstansiyon {maxWristExt:F0}° > {OfferWristExt}°)");
                        }
                        if (minElbow < OfferElbowLo || maxElbow > OfferElbowHi)
                        {
                            rep.Failures.Add($"{tag}: dirsek iç açısı {minElbow:F0}..{maxElbow:F0}° ({OfferElbowLo}..{OfferElbowHi} dışında)");
                        }
                    }
                    break;
                case Kind.Present:
                    rep.Summary += $", max(avuç·kamera, avuç·tahta) en az {minPresent:F2}, parmak kıvrımı en çok {maxCurl:F0}°";
                    if (minPresent <= OpenUpCam)
                    {
                        rep.Failures.Add($"{tag}: avuç tahtaya/öğrenciye açık değil ({minPresent:F2} ≤ {OpenUpCam})");
                    }
                    if (maxCurl > MaxCurl)
                    {
                        rep.Failures.Add($"{tag}: el açık değil (parmak kıvrımı {maxCurl:F0}° > {MaxCurl}°)");
                    }
                    if (maxFBody >= FingerToBody)
                    {
                        rep.Failures.Add($"{tag}: parmaklar gövdeye doğru (parmak·gövde {maxFBody:F2} ≥ {FingerToBody})");
                    }
                    break;
                case Kind.Heart:
                    if (minNBody < 0.3f)
                    {
                        rep.Failures.Add($"{tag}: avuç göğse dönük değil (avuç·gövde en az {minNBody:F2} < 0,3)");
                    }
                    break;
            }
            return rep;
        }

        /// <summary>Parmakların her eklemini avuca doğru deg derece büker ("pençe"; bozma denemesi için).</summary>
        public static void CurlFingers(Rig rig, float deg)
        {
            Vector3 f = (rig.Middle.position - rig.Hand.position).normalized;
            Vector3 a = rig.Index.position - rig.Little.position;
            a = (a - f * Vector3.Dot(a, f)).normalized;
            Vector3 n = (rig.S * Vector3.Cross(f, a)).normalized;
            for (int i = 0; i < 4; i++)
            {
                for (int j = 0; j < 3; j++)
                {
                    Transform t = rig.Fingers[i, j];
                    Vector3 dir = j < 2 ? rig.Fingers[i, j + 1].position - t.position : TipDirection(rig.Fingers[i, 1], t).dir;
                    Vector3 k = Vector3.Cross(dir, n).normalized;
                    Quaternion q = Quaternion.AngleAxis(deg, k);
                    if (Vector3.Dot(q * dir, n) < Vector3.Dot(dir, n))
                    {
                        q = Quaternion.AngleAxis(-deg, k);
                    }
                    t.rotation = q * t.rotation;
                }
            }
        }

        /// <summary>Ön kol ekseni (dirsek -> bilek) çevresinde eli döndürür (bozma denemesi için).</summary>
        public static void TwistHand(Rig rig, float degrees)
        {
            Vector3 axis = (rig.Hand.position - rig.Lower.position).normalized;
            rig.Hand.rotation = Quaternion.AngleAxis(degrees, axis) * rig.Hand.rotation;
        }
    }
}
