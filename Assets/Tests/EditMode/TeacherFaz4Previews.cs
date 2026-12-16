using System.Collections.Generic;
using System.IO;
using System.Linq;
using NUnit.Framework;
using UmmanMekdep.Teacher.Demo;
using UmmanMekdep.Teacher.Editor;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using T = UmmanMekdep.Teacher.Tests.TeacherAnimationTests;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 4 kalite kapısı: telefon penceresi kadrajında (en/boy 1/1,85) URP çizimleri.
    ///  - artifacts/faz4/stills: her öğretmen için dinlenme pozu önden ve yarım profilden, her jest için üç kare
    ///    (klibin %25, %50, %75'i).
    ///  - artifacts/faz4/video/&lt;öğretmen&gt;/f0000.jpg...: 30 sn, 20 kare/sn. Senaryo oyundaki zincirle aynı:
    ///    örnek cümle (TeacherDemo.SamplePacketJson vizemleri) dört kez söylenir, araya bütün jestler girer.
    ///    Katman ve geçişler GestureController'ın kurallarıyla hesaplanır (geçiş 0,3 sn, katman ağırlığı smoothstep
    ///    0,35 sn, talk_1/2/3 döngüsü, tek seferlik jest bitmeden crossFade kala geçiş); yüz FaceMoodController.StepNow,
    ///    göz kırpma BlinkController.Tick, ağız VisemeTimeline. CI adımı kareleri ffmpeg ile MP4 yapar.
    /// Düzenleme modunda Animator pozu yazmadığı için (TeacherAnimationTests.SamplePose) katmanlar kemik
    /// dönüşleri üzerinde karıştırılır: Override katmanı ve doğrusal crossfade ile aynı sonuç.
    /// </summary>
    public class TeacherFaz4Previews
    {
        private const float PhoneAspect = 1f / 1.85f;
        private const int StillW = 540, StillH = 999;
        private const int VideoW = 540, VideoH = 1200; // Faz 7: telefon ekranı (1080x2400) yarı çözünürlük
        private const int GestureW = 432, GestureH = 800;
        private const float Fps = 20f;
        private const float VideoLength = 30f;
        private const float CrossFade = 0.3f;
        private const float LayerFade = 0.35f;

        [OneTimeSetUp]
        public void Setup()
        {
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
        }

        internal static string Dir(string sub)
        {
            string dir = Path.Combine(Directory.GetCurrentDirectory(), "artifacts", "faz4", sub);
            Directory.CreateDirectory(dir);
            return dir;
        }

        [Test]
        [Timeout(3000000)]
        public void Render_Faz4Stills()
        {
            RunInDemoScene((cam, framing, go, who) =>
            {
                var animator = go.GetComponent<Animator>();
                AnimationClip idle = TeacherAnimationSetup.LoadClip(TeacherNames.IdleBreathe);
                bool detail = false;
                var gaze = go.GetComponentInParent<GazeController>();
                // Faz 5a: kadında 3/4 (45°) ve yan (90°) dinlenme görünümleri de
                var views = who == "TeacherFemale"
                    ? new[] { ("front", 0f), ("halfprofile", 30f), ("threequarter", 45f), ("side", 90f) }
                    : new[] { ("front", 0f), ("halfprofile", 30f) };
                foreach ((string view, float yaw) in views)
                {
                    T.SamplePose(animator, idle, 0f);
                    Quaternion r0 = go.transform.rotation;
                    go.transform.rotation = Quaternion.Euler(0f, yaw, 0f) * r0;
                    if (gaze != null)
                    {
                        gaze.SettleNow(null); // Faz 4c: baş ve gözler öğrenciye (kameraya)
                    }
                    try
                    {
                        detail |= Shoot(cam, framing, go, StillW, StillH, Dir("stills"), $"{who}_rest_{view}");
                    }
                    finally
                    {
                        go.transform.rotation = r0;
                    }
                }
                if (who == "TeacherFemale")
                {
                    T.SamplePose(animator, idle, 0f);
                    if (gaze != null)
                    {
                        gaze.SettleNow(null);
                    }
                    detail |= ShootCloseups(cam, go, who);
                }
                var face = go.GetComponentInParent<FaceMoodController>();
                foreach (string clipName in TeacherNames.AllClips.Where(c => c != TeacherNames.IdleBreathe))
                {
                    AnimationClip clip = TeacherAnimationSetup.LoadClip(clipName);
                    if (face != null)
                    {
                        face.ApplyNow(FaceMood.MoodForGesture(clipName));
                    }
                    for (int k = 1; k <= 3; k++)
                    {
                        T.SamplePose(animator, clip, clip.length * k / 4f);
                        if (gaze != null)
                        {
                            gaze.SettleNow(TeacherNames.IsLoopingClip(clipName) ? null : clipName, k / 4f);
                        }
                        detail |= Shoot(cam, framing, go, GestureW, GestureH, Dir("stills"), $"{who}_{clipName}_{k}");
                    }
                }
                if (face != null)
                {
                    face.ApplyNow(FaceMood.Mood.Rest);
                }
                return detail;
            });
        }

        /// <summary>Faz 7: video telefon ekranı düzeninde (1080x2400'ün yarısı): arayüz + tam genişlik öğretmen görünümü.</summary>
        [Test]
        [Timeout(3000000)]
        public void Render_Faz4Video()
        {
            RunInDemoScene((cam, framing, go, who) =>
            {
                var sim = new Simulation(go);
                bool detail = false;
                int frames = Mathf.RoundToInt(VideoLength * Fps);
                string dir = Dir(Path.Combine("video", who));
                using (var phone = new PhoneComposer(VideoW, VideoH))
                {
                    phone.SetTeacher(who);
                    int shown = 0;
                    string gesture = null;
                    for (int f = 0; f < frames; f++)
                    {
                        sim.Step(f / Fps, 1f / Fps);
                        if (sim.Events.Count != shown)
                        {
                            shown = sim.Events.Count;
                            string e = sim.Events[shown - 1];
                            string state = e.Substring(e.IndexOf(':') + 1);
                            gesture = state == "idle" ? null : state;
                            phone.SetStatus(UmmanMekdep.Teacher.Demo.UiStrings.Format(UmmanMekdep.Teacher.Demo.UiStrings.Key.Gesture,
                                state == "idle" ? TeacherNames.IdleBreathe : state));
                        }
                        // Faz 7a: kadraj jestle (point_board'da genişleyip tahtaya kayar) çalışma anındaki gibi yumuşak geçer
                        Texture2D tex = phone.Compose(cam, framing, go, gesture, f == 0 ? 0f : 1f / Fps);
                        if (f % 40 == 0)
                        {
                            detail |= T.HasDetail(tex);
                        }
                        File.WriteAllBytes(Path.Combine(dir, $"f{f:0000}.jpg"), tex.EncodeToJPG(90));
                        Object.DestroyImmediate(tex);
                    }
                }
                T.Log($"[Faz4] {who} video: {frames} kare, durumlar: {string.Join(" | ", sim.Events)}");
                T.Log($"[Denetim] {who} video: en büyük el ivmesi {1000f * sim.MaxHandJerk:0.0} mm/kare² ({sim.MaxHandJerkAt}), " +
                      $"sol ayak yatay kayması en çok {1000f * sim.MaxFootDrift:0.0} mm");
                T.Log($"[Gülümseme] {who} video: en büyük L/R asimetrisi {100f * sim.MaxSmileAsymmetry:F1}% " +
                      $"(kare {sim.MaxSmileAsymmetryFrame}), çene sapması en çok {sim.MaxJawDeviation:F2}°");
                Assert.LessOrEqual(sim.MaxSmileAsymmetry, 0.1f, who + ": konuşmada gülümseme asimetrisi %10'u aşıyor");
                return detail;
            });
        }

        // ------------------------------------------------------------------ yardımcılar

        internal delegate bool PerModel(Camera cam, TeacherFraming framing, GameObject go, string who);

        internal static void RunInDemoScene(PerModel body, string[] models = null)
        {
            ProjectSetup.EnsureUrp();
            bool async = ShaderUtil.allowAsyncCompilation;
            ShaderUtil.allowAsyncCompilation = false;
            TeacherStudioLook look = null;
            try
            {
                Scene scene = EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single);
                Camera cam = Object.FindFirstObjectByType<Camera>();
                Assert.IsNotNull(cam);
                var framing = cam.GetComponent<TeacherFraming>();
                bool anyDetail = false;
                foreach (string model in models ?? new[] { TeacherAnimationSetup.MaleModelPath, TeacherAnimationSetup.FemaleModelPath })
                {
                    T.StopSampling();
                    GameObject go = TeacherAnimationSetup.SwapDemoModel(scene, model);
                    look = cam.GetComponent<TeacherStudioLook>();
                    if (look != null && !look.Applied)
                    {
                        look.Apply();
                    }
                    go.GetComponent<Animator>().runtimeAnimatorController = null;
                    foreach (SkinnedMeshRenderer smr in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                    {
                        smr.updateWhenOffscreen = true;
                    }
                    var face = go.GetComponentInParent<FaceMoodController>();
                    if (face != null)
                    {
                        face.ApplyNow(FaceMood.Mood.Rest);
                    }
                    string who = Path.GetFileNameWithoutExtension(model).Replace("_LOD0", "");
                    anyDetail |= body(cam, framing, go, who);
                }
                if (!anyDetail)
                {
                    Assert.Ignore("Görüntüler tek renk: bu makinede GPU çizimi yok olabilir.");
                }
            }
            finally
            {
                T.StopSampling();
                if (look != null && look.Applied)
                {
                    look.Revert();
                }
                ShaderUtil.allowAsyncCompilation = async;
                EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single);
            }
        }

        /// <summary>
        /// Faz 5a: dinlenme pozunda üst gövde (göğüs hattı, omuz ve kollar) ve bel (eski üst/etek birleşimi)
        /// yakın planları; Faz 5b: omuz hattı yakın planı; önden ve 35° yandan. Kamera karakterin önünde (+Z), dikey görüş penceresi metre cinsinden.
        /// </summary>
        private static bool ShootCloseups(Camera cam, GameObject go, string who)
        {
            var animator = go.GetComponent<Animator>();
            Transform neck = animator.GetBoneTransform(HumanBodyBones.Neck);
            Transform hips = animator.GetBoneTransform(HumanBodyBones.Hips);
            if (neck == null || hips == null)
            {
                return false;
            }
            Vector3 p0 = cam.transform.position;
            Quaternion r0 = cam.transform.rotation;
            float f0 = cam.fieldOfView;
            bool detail = false;
            const float dist = 0.9f;
            var shots = new[]
            {
                ("chest", new Vector3(neck.position.x, neck.position.y - 0.19f, hips.position.z), 0.44f, 560, 560),
                ("waist", new Vector3(hips.position.x, hips.position.y + 0.02f, hips.position.z), 0.32f, 560, 420),
                // Faz 5b: omuz hattı (boyundan omuz ucuna eğim, akromiyon köşesi, kol dikişi)
                ("shoulder", new Vector3(neck.position.x, neck.position.y - 0.07f, hips.position.z), 0.30f, 640, 400),
            };
            // Faz 6: yüz ve göz yakın planı (kapaklar, kirpikler; referans docs/previews/final ile kıyas)
            Transform le = animator.GetBoneTransform(HumanBodyBones.LeftEye);
            Transform re = animator.GetBoneTransform(HumanBodyBones.RightEye);
            if (le != null && re != null)
            {
                Vector3 eyes = (le.position + re.position) * 0.5f;
                shots = shots.Concat(new[]
                {
                    ("face", eyes + new Vector3(0f, -0.035f, 0f), 0.27f, 480, 540),
                    ("eyes", eyes, 0.075f, 640, 300),
                }).ToArray();
            }
            try
            {
                foreach ((string part, Vector3 target, float height, int w, int h) in shots)
                {
                    foreach ((string view, float yaw) in new[] { ("front", 0f), ("threequarter", 35f) })
                    {
                        float a = yaw * Mathf.Deg2Rad;
                        var pos = new Vector3(target.x - dist * Mathf.Sin(a), target.y, target.z + dist * Mathf.Cos(a));
                        cam.transform.SetPositionAndRotation(pos, Quaternion.LookRotation(target - pos, Vector3.up));
                        cam.fieldOfView = 2f * Mathf.Atan(0.5f * height / dist) * Mathf.Rad2Deg;
                        List<GameObject> baked = T.BakeSkinning(go);
                        Texture2D tex;
                        try
                        {
                            tex = T.RenderCamera(cam, w, h);
                        }
                        finally
                        {
                            T.UnbakeSkinning(go, baked);
                        }
                        detail |= T.HasDetail(tex);
                        File.WriteAllBytes(Path.Combine(Dir("stills"), $"{who}_closeup_{part}_{view}.jpg"),
                                           tex.EncodeToJPG(92));
                        Object.DestroyImmediate(tex);
                    }
                }
            }
            finally
            {
                cam.transform.SetPositionAndRotation(p0, r0);
                cam.fieldOfView = f0;
            }
            return detail;
        }

        internal static bool Shoot(Camera cam, TeacherFraming framing, GameObject go, int w, int h, string dir,
                                  string name, bool checkDetail = true)
        {
            if (framing != null)
            {
                framing.ApplyForAspect((float)w / h);
            }
            List<GameObject> baked = T.BakeSkinning(go);
            Texture2D tex;
            try
            {
                tex = T.RenderCamera(cam, w, h);
            }
            finally
            {
                T.UnbakeSkinning(go, baked);
            }
            bool detail = !checkDetail || T.HasDetail(tex);
            File.WriteAllBytes(Path.Combine(dir, name + ".jpg"), tex.EncodeToJPG(92));
            Object.DestroyImmediate(tex);
            return checkDetail && detail;
        }

        /// <summary>
        /// GestureController + TeacherPacketPlayer + FaceMoodController + BlinkController zincirinin düzenleme
        /// modunda kare kare taklidi (senaryo sınıfın açıklamasında).
        /// </summary>
        private sealed class Simulation
        {
            private static readonly (float t, string g)[] OneShots =
            {
                (2.0f, TeacherNames.Greet), (4.4f, TeacherNames.PointBoard), (11.0f, TeacherNames.Nod),
                (12.2f, TeacherNames.Think), (14.5f, TeacherNames.Explain), (17.7f, TeacherNames.Praise),
                (20.0f, TeacherNames.Encourage),
            };
            private static readonly float[] Speech = { 2.0f, 14.5f, 20.0f, 24.0f }; // örnek cümlenin başlangıçları
            private static readonly (float a, float b) Listening = (8.0f, 11.0f);
            private static readonly string[] Talks = { TeacherNames.Talk1, TeacherNames.Talk2, TeacherNames.Talk3 };

            private readonly Animator _animator;
            private readonly Transform[] _bones;
            private readonly bool[] _masked;
            private readonly Transform _hips;
            private readonly Dictionary<string, AnimationClip> _clips = new Dictionary<string, AnimationClip>();
            private readonly FaceMoodController _face;
            private readonly GazeController _gaze;
            private readonly BlinkController _blink;
            private readonly BlendShapeSet _visemeShapes;
            private readonly VisemeTimeline _timeline;
            private readonly float _speechLength;
            private readonly float[] _visemes = new float[TeacherNames.VisemeCount];

            private string _current, _previous, _oneShot;
            private float _currentStart, _previousStart, _fadeStart = -10f;
            private float _layerT;
            private int _talkIndex = -1;
            private int _nextOneShot;

            public readonly List<string> Events = new List<string>();
            public float MaxSmileAsymmetry;
            public int MaxSmileAsymmetryFrame;
            public float MaxJawDeviation;

            // Faz 7 denetimi: geçişlerde sıçrama (el ivmesi) ve ayak kayması
            public float MaxHandJerk;      // m/kare² (ikinci fark), en büyüğü
            public string MaxHandJerkAt = "";
            public float MaxFootDrift;     // m, ilk kareye göre
            private readonly List<Vector3>[] _handTrail = { new List<Vector3>(), new List<Vector3>() };
            private Vector3? _foot0;
            private readonly GameObject _go;

            public Simulation(GameObject go)
            {
                _go = go;
                _animator = go.GetComponent<Animator>();
                var bones = new List<Transform>();
                var masked = new List<bool>();
                for (var b = HumanBodyBones.Hips; b < HumanBodyBones.LastBone; b++)
                {
                    Transform t = _animator.GetBoneTransform(b);
                    if (t == null)
                    {
                        continue;
                    }
                    bones.Add(t);
                    // Üst gövde maskesi (TeacherAnimationSetup.EnsureMask): bacaklar taban katmandan
                    masked.Add(!(b == HumanBodyBones.LeftUpperLeg || b == HumanBodyBones.RightUpperLeg ||
                                 b == HumanBodyBones.LeftLowerLeg || b == HumanBodyBones.RightLowerLeg ||
                                 b == HumanBodyBones.LeftFoot || b == HumanBodyBones.RightFoot ||
                                 b == HumanBodyBones.LeftToes || b == HumanBodyBones.RightToes));
                }
                _bones = bones.ToArray();
                _masked = masked.ToArray();
                _hips = _animator.GetBoneTransform(HumanBodyBones.Hips);
                foreach (string c in TeacherNames.AllClips)
                {
                    _clips[c] = TeacherAnimationSetup.LoadClip(c);
                }
                _face = go.GetComponentInParent<FaceMoodController>();
                _gaze = go.GetComponentInParent<GazeController>();
                _blink = go.GetComponentInParent<BlinkController>();
                if (_blink != null)
                {
                    _blink.RebindShapes();
                }
                Random.InitState(7);
                Transform root = _face != null ? _face.transform : go.transform;
                _visemeShapes = BlendShapeSet.Find(TeacherNames.VisemeBlendShapes, root, null, null, "Faz4Video");
                TeacherPacket packet = PacketParser.Parse(TeacherDemo.SamplePacketJson).Packet;
                _timeline = new VisemeTimeline(packet.visemes);
                _speechLength = _timeline.LastCueTime;
            }

            private bool Talking(float t) => Speech.Any(s => t >= s && t < s + _speechLength);

            private static bool Loops(string s) => TeacherNames.IsLoopingClip(s);

            private float ClipTime(string state, float start, float t)
            {
                float len = _clips[state].length;
                float e = t - start;
                return Loops(state) ? Mathf.Repeat(e, len) : Mathf.Min(e, len);
            }

            private bool Finished(string state, float t)
            {
                if (_current != state)
                {
                    return true;
                }
                float len = _clips[state].length;
                return t - _currentStart >= len - Mathf.Min(0.5f * len, CrossFade);
            }

            private string NextTalk()
            {
                _talkIndex = (_talkIndex + 1) % Talks.Length;
                return Talks[_talkIndex];
            }

            public void Step(float t, float dt)
            {
                // --- GestureController.Update ile aynı karar
                while (_nextOneShot < OneShots.Length && t >= OneShots[_nextOneShot].t)
                {
                    _oneShot = OneShots[_nextOneShot++].g;
                    if (_current == _oneShot)
                    {
                        _current = null; // aynı jest yeniden tetiklendi: baştan başlasın
                    }
                }
                if (_oneShot != null && _current == _oneShot && Finished(_oneShot, t))
                {
                    _oneShot = null;
                }
                bool talking = Talking(t);
                bool listening = t >= Listening.a && t < Listening.b;
                string desired = _oneShot;
                if (desired == null && talking)
                {
                    bool inTalk = _current != null && Talks.Contains(_current);
                    desired = inTalk && !Finished(_current, t) ? _current : NextTalk();
                }
                if (desired == null && listening)
                {
                    desired = TeacherNames.Listen;
                }
                if (desired != null && desired != _current)
                {
                    bool fade = _current != null;
                    _previous = fade ? _current : null;
                    _previousStart = _currentStart;
                    _fadeStart = fade ? t : -10f;
                    _current = desired;
                    _currentStart = t;
                    Events.Add($"{t:0.00}:{desired}");
                }
                _layerT = Mathf.MoveTowards(_layerT, desired != null ? 1f : 0f, dt / LayerFade);
                float layerW = _layerT * _layerT * (3f - 2f * _layerT);
                if (layerW <= 0f && desired == null && _current != null)
                {
                    _current = null;
                    Events.Add($"{t:0.00}:idle");
                }

                // --- Poz: taban (idle) + Override katmanı
                Sample(TeacherNames.IdleBreathe, ClipTime(TeacherNames.IdleBreathe, 0f, t));
                Quaternion[] pose = Capture(out Vector3 hipsPos);
                if (layerW > 0f && _current != null)
                {
                    Sample(_current, ClipTime(_current, _currentStart, t));
                    Quaternion[] gesture = Capture(out _);
                    float cf = (t - _fadeStart) / CrossFade;
                    if (_previous != null && cf < 1f)
                    {
                        Sample(_previous, ClipTime(_previous, _previousStart, t));
                        Quaternion[] prev = Capture(out _);
                        for (int i = 0; i < gesture.Length; i++)
                        {
                            gesture[i] = Quaternion.Slerp(prev[i], gesture[i], Mathf.Clamp01(cf));
                        }
                    }
                    for (int i = 0; i < pose.Length; i++)
                    {
                        if (_masked[i])
                        {
                            pose[i] = Quaternion.Slerp(pose[i], gesture[i], layerW);
                        }
                    }
                }
                for (int i = 0; i < _bones.Length; i++)
                {
                    _bones[i].localRotation = pose[i];
                }
                _hips.localPosition = hipsPos;

                // --- Bakış (Faz 4c): baş ve gözler öğrenciye, point_board'da tahtaya (GazeController.LateUpdate gibi)
                if (_gaze != null)
                {
                    float nt = _oneShot != null && _current == _oneShot ? (t - _currentStart) / _clips[_current].length : -1f;
                    _gaze.StepNow(dt, _oneShot, nt);
                }

                // --- Yüz: vizemler, ruh hâli, göz kırpma
                float speechT = -1f;
                foreach (float s in Speech)
                {
                    if (t >= s && t < s + _speechLength + 0.3f)
                    {
                        speechT = t - s;
                    }
                }
                if (speechT >= 0f)
                {
                    _timeline.Sample(speechT, _visemes);
                }
                else
                {
                    System.Array.Clear(_visemes, 0, _visemes.Length);
                }
                float open = 0f;
                for (int i = 0; i < _visemes.Length; i++)
                {
                    if (_visemeShapes != null && _visemeShapes.Has(i))
                    {
                        _visemeShapes.SetWeight01(i, _visemes[i]);
                    }
                    if (i > 0)
                    {
                        open = Mathf.Max(open, _visemes[i]);
                    }
                }
                if (_face != null)
                {
                    FaceMood.Mood mood = FaceMood.MoodForGesture(_oneShot);
                    if (mood == FaceMood.Mood.Rest && listening && !talking)
                    {
                        mood = FaceMood.Mood.Listen;
                    }
                    _face.StepNow(dt, mood, open);
                    MaxJawDeviation = Mathf.Max(MaxJawDeviation, _face.JawDeviationDegrees);
                }
                (float sl, float sr) = T.SmileWeights(_go);
                float asym = T.SmileAsymmetry(sl, sr);
                if (asym > MaxSmileAsymmetry)
                {
                    MaxSmileAsymmetry = asym;
                    MaxSmileAsymmetryFrame = Mathf.RoundToInt(t * Fps);
                }
                if (_blink != null)
                {
                    _blink.Tick(t);
                }

                // --- Denetim ölçüleri
                Transform[] hands = { _animator.GetBoneTransform(HumanBodyBones.LeftHand), _animator.GetBoneTransform(HumanBodyBones.RightHand) };
                for (int h = 0; h < 2; h++)
                {
                    if (hands[h] == null)
                    {
                        continue;
                    }
                    List<Vector3> trail = _handTrail[h];
                    trail.Add(hands[h].position);
                    int c = trail.Count;
                    if (c >= 3)
                    {
                        float jerk = (trail[c - 1] - 2f * trail[c - 2] + trail[c - 3]).magnitude;
                        if (jerk > MaxHandJerk)
                        {
                            MaxHandJerk = jerk;
                            MaxHandJerkAt = $"{t:0.00}s {(h == 0 ? "sol" : "sağ")} el, durum {_current ?? "idle"}" +
                                            (_previous != null && t - _fadeStart < CrossFade ? $" (geçiş {_previous}→{_current})" : "");
                        }
                    }
                }
                Transform foot = _animator.GetBoneTransform(HumanBodyBones.LeftFoot);
                if (foot != null)
                {
                    if (_foot0 == null)
                    {
                        _foot0 = foot.position;
                    }
                    MaxFootDrift = Mathf.Max(MaxFootDrift, Vector3.ProjectOnPlane(foot.position - _foot0.Value, Vector3.up).magnitude);
                }
            }

            private void Sample(string state, float time)
            {
                T.SamplePose(_animator, _clips[state], time);
            }

            private Quaternion[] Capture(out Vector3 hipsPos)
            {
                hipsPos = _hips.localPosition;
                var q = new Quaternion[_bones.Length];
                for (int i = 0; i < q.Length; i++)
                {
                    q[i] = _bones[i].localRotation;
                }
                return q;
            }
        }
    }
}
