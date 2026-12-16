using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UmmanMekdep.Teacher.Demo;
using UmmanMekdep.Teacher.Editor;
using UnityEditor;
using UnityEngine;
using T = UmmanMekdep.Teacher.Tests.TeacherAnimationTests;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 7 kadraj kapısı: telefon düzeninde (TeacherPhoneDemo.ComputeLayout) öğretmen görünümü tam genişliktir.
    /// Faz 7a: kamera kompozisyon çekimiyle (TeacherFraming.Rest / ForGesture / ShotAt) kurulur: dinlenmede yakın,
    /// sığmayan jestte (point_board) 0,4 sn'de genişler. 9:16, 9:19,5, 9:20 telefonlarda ve 3:4 tablette, iki öğretmenin
    /// 12 klibinin TÜM karelerinde eller (bilek + parmak uçları), dirsekler, omuzlar ve baş (kemik + tepe) görünümün
    /// içinde kalmalı ve FPS kutusunun / düğmelerin altına girmemeli.
    /// </summary>
    public class TeacherFramingTests
    {
        internal static readonly (string name, int w, int h)[] Screens =
        {
            ("9:16", 1080, 1920),
            ("9:19.5", 1080, 2340),
            ("9:20", 1080, 2400),
            ("3:4", 1536, 2048),
        };

        private const float SampleRate = 30f;

        [OneTimeSetUp]
        public void Setup()
        {
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
        }

        /// <summary>Durum çubuğu / çentik payı: üstte %3,5 güvenli alan dışında.</summary>
        internal static Rect SafeArea(int w, int h) => new Rect(0f, 0f, w, h - Mathf.Round(h * 0.035f));

        [Test]
        public void Layout_FullWidthView_ControlsBelow_FpsInCorner()
        {
            foreach ((string name, int w, int h) in Screens)
            {
                var screen = new Vector2Int(w, h);
                Rect safe = SafeArea(w, h);
                TeacherPhoneDemo.ComputeLayout(screen, safe, out Rect view, out Rect controls, out Rect fps);
                Assert.AreEqual(safe.width, view.width, 0.5f, name + ": görünüm tam genişlik");
                Assert.AreEqual(safe.yMax, view.yMax, 0.5f, name + ": görünüm güvenli alanın üstüne kadar");
                Assert.LessOrEqual(controls.yMax, view.yMin + 0.5f, name + ": düğmeler görünümün altında (üst üste değil)");
                Assert.AreEqual(safe.yMin, controls.yMin, 0.5f, name + ": düğmeler altta");
                Assert.Greater(view.height, safe.height * 0.5f, name + ": öğretmen görünümü ekranın yarısından büyük");
                float scale = TeacherPhoneDemo.ScaleFactor(screen, TeacherPhoneDemo.ReferenceResolution, TeacherPhoneDemo.MatchWidthOrHeight);
                Assert.GreaterOrEqual(controls.height, TeacherPhoneDemo.ControlsHeight * scale - 1f, name + ": düğmelere yer");
                Assert.IsTrue(view.Contains(fps.min) && view.Contains(fps.max - Vector2.one), name + ": FPS kutusu görünümün köşesinde");
                Assert.Less(fps.xMax, view.center.x, name + ": FPS kutusu solda");
                Assert.Greater(fps.yMin, view.center.y, name + ": FPS kutusu üstte");
                T.Log($"[Kadraj] {name} {w}x{h}: görünüm {view} (en/boy {view.width / view.height:0.000}), düğmeler {controls}, FPS {fps}");
            }
        }

        [Test]
        public void SolveBounds_ContainsBoxCorners()
        {
            var min = new Vector3(-0.3f, 0.7f, -0.1f);
            var max = new Vector3(0.8f, 1.9f, 0.6f);
            foreach (float aspect in new[] { 0.5f, 0.75f, 1.2f })
            {
                TeacherFraming.SolveBounds(min, max, aspect, 27f, 4f, out Vector3 pos, out Quaternion rot);
                float worstX = 0f, worstY = 0f;
                for (int i = 0; i < 8; i++)
                {
                    var p = new Vector3((i & 1) == 0 ? min.x : max.x, (i & 2) == 0 ? min.y : max.y, (i & 4) == 0 ? min.z : max.z);
                    Vector2 v = Project(p, pos, rot, aspect, 27f);
                    Assert.LessOrEqual(Mathf.Abs(v.x), 1.0001f, $"köşe {i} yatayda dışarıda (en/boy {aspect})");
                    Assert.LessOrEqual(Mathf.Abs(v.y), 1.0001f, $"köşe {i} dikeyde dışarıda (en/boy {aspect})");
                    worstX = Mathf.Max(worstX, Mathf.Abs(v.x));
                    worstY = Mathf.Max(worstY, v.y);
                }
                // sıkı: bağlayıcı eksende kenara değer; üst kenar her zaman dayalı
                Assert.AreEqual(1f, worstY, 1e-3f, "kutunun üstü pencerenin üstünde");
                Assert.Greater(Mathf.Max(worstX, worstY), 0.999f);
                Vector3 fwd = rot * Vector3.forward;
                Assert.Less(fwd.z, -0.9f, "kamera öğretmene (-Z) bakar");
                Assert.Less(fwd.y, 0f, "hafif aşağı bakış");
            }
        }

        /// <summary>Kamera uzayında normalleştirilmiş konum (-1..1 görüş içinde); arkadaysa büyük değer.</summary>
        private static Vector2 Project(Vector3 p, Vector3 camPos, Quaternion camRot, float aspect, float fov)
        {
            Vector3 q = Quaternion.Inverse(camRot) * (p - camPos);
            if (q.z <= 0.01f)
            {
                return new Vector2(99f, 99f);
            }
            float ty = Mathf.Tan(0.5f * fov * Mathf.Deg2Rad);
            return new Vector2(q.x / (q.z * ty * aspect), q.y / (q.z * ty));
        }

        private sealed class Tracked
        {
            public string Name;
            public System.Func<Vector3> Position;
            public bool IsHand => Name.Contains("hand") || Name.Contains("tip");
        }

        /// <summary>Kesik ancak bu yüksekliğin altında olabilir: elbise 0.83 m, ceket 0.81 m, gövde 0.69-0.75 m;
        /// dinlenmede en alçak parmak ucu 0.96 m (el ayrı ağ olsa bile kesik sayılmaz).</summary>
        private const float CutMaxHeight = 0.9f;

        /// <summary>Dinlenmede her ağın en alçak köşeleri (2 cm şerit: elbise/ceket etek kenarı, gövde kesiği), her 3'ünden biri.</summary>
        private static List<Vector3> LowestGarmentPoints(Animator animator)
        {
            T.SamplePose(animator, TeacherAnimationSetup.LoadClip(TeacherNames.IdleBreathe), 0f);
            var band = new List<Vector3>();
            foreach (SkinnedMeshRenderer smr in animator.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                var mesh = new Mesh();
                smr.BakeMesh(mesh, true);
                Matrix4x4 m = Matrix4x4.TRS(smr.transform.position, smr.transform.rotation, Vector3.one);
                List<Vector3> pts = mesh.vertices.Select(v => m.MultiplyPoint3x4(v)).ToList();
                Object.DestroyImmediate(mesh);
                if (pts.Count == 0)
                {
                    continue;
                }
                float low = pts.Min(p => p.y);
                if (low > CutMaxHeight)
                {
                    continue; // baş, saç, göz, el (ayrı ağ ise): kesik değil
                }
                band.AddRange(pts.Where(p => p.y < low + 0.02f).Where((p, i) => i % 3 == 0));
            }
            return band;
        }

        [TestCase("TeacherMale")]
        [TestCase("TeacherFemale")]
        public void AllClipFrames_LimbsAndHeadInsideView_NotUnderUi(string character)
        {
            var go = (GameObject)PrefabUtility.InstantiatePrefab(
                AssetDatabase.LoadAssetAtPath<GameObject>(TeacherPhoneDemoSetup.ModelPath(character, 0)));
            try
            {
                go.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
                var animator = go.GetComponent<Animator>();
                animator.runtimeAnimatorController = null;
                Assert.IsTrue(TeacherFraming.TryGetBounds(go.transform, out TeacherFramingBounds.Bounds3 baked),
                    character + ": TeacherFramingBounds'ta yok");

                List<Tracked> points = TrackedPoints(animator);
                List<Vector3> cut = LowestGarmentPoints(animator); // dinlenmede: üst gövde modelinin alt kesiği

                // Faz 7a: ekran başına dinlenme çekimi + klip başına jest çekimi (öğretmen kökünde; kök orijinde, dönüşsüz)
                string key = TeacherFraming.TeacherKey(go.transform);
                Assert.AreEqual(character, key);
                var cams = new List<(string name, Rect view, Rect fps, float aspect, TeacherFraming.Shot rest,
                    Dictionary<string, TeacherFraming.Shot> clip)>();
                foreach ((string name, int w, int h) in Screens)
                {
                    TeacherPhoneDemo.ComputeLayout(new Vector2Int(w, h), SafeArea(w, h), out Rect view, out _, out Rect fps);
                    float aspect = view.width / view.height;
                    TeacherFraming.Shot rest = TeacherFraming.Rest(key, aspect);
                    var shots = new Dictionary<string, TeacherFraming.Shot>();
                    var widened = new List<string>();
                    foreach (string clipName in TeacherNames.AllClips)
                    {
                        shots[clipName] = TeacherFraming.ForGesture(key, clipName, aspect);
                        if (!shots[clipName].Same(rest))
                        {
                            widened.Add($"{clipName} ({shots[clipName]})");
                        }
                    }
                    cams.Add((name, view, fps, aspect, rest, shots));
                    // Faz 7: kesik (elbise/ceket alt kenarı) öğretmen masasının arkasında kalmalı: her çekim için
                    float worstCut = float.MinValue;
                    foreach (TeacherFraming.Shot shot in shots.Values.Append(rest))
                    {
                        Vector3 pos = shot.LocalPosition;
                        foreach (Vector3 q in cut)
                        {
                            float k = (TeacherBoard.DeskZ0 - q.z) / (pos.z - q.z);
                            Vector3 at = q + k * (pos - q);
                            bool hidden = at.y < TeacherBoard.DeskTop && at.x > TeacherBoard.DeskX0 && at.x < TeacherBoard.DeskX1;
                            worstCut = Mathf.Max(worstCut, at.y - TeacherBoard.DeskTop);
                            Assert.IsTrue(hidden, $"{character} {name}: gövde kesiği masanın üstünden görünüyor ({q.ToString("F3")}, çekim {shot})");
                        }
                    }
                    T.Log($"[Kadraj] {character} {name}: kesik masanın {-100f * worstCut:0.0} cm altında kalıyor ({cut.Count} nokta)");
                    T.Log($"[Kadraj] {character} {name}: dinlenme çekimi {rest}, en/boy {aspect:0.000}; genişleyen: " +
                          (widened.Count == 0 ? "yok" : string.Join(", ", widened)));
                }

                var fails = new List<string>();
                Vector3 umin = Vector3.positiveInfinity, umax = Vector3.negativeInfinity;
                var worst = new Dictionary<string, (float margin, string where)>();
                int frames = 0;
                foreach (string clipName in TeacherNames.AllClips)
                {
                    AnimationClip clip = TeacherAnimationSetup.LoadClip(clipName);
                    int n = Mathf.CeilToInt(clip.length * SampleRate);
                    for (int f = 0; f <= n; f++)
                    {
                        float t = Mathf.Min(clip.length, f / SampleRate);
                        T.SamplePose(animator, clip, t);
                        frames++;
                        foreach (Tracked tp in points)
                        {
                            Vector3 p = tp.Position();
                            if (tp.IsHand && p.x > TeacherBoard.DeskX0 && p.x < TeacherBoard.DeskX1 &&
                                p.z > TeacherBoard.DeskZ0 && p.z < TeacherBoard.DeskZ1 && p.y < TeacherBoard.DeskTop + 0.005f && fails.Count < 30)
                            {
                                fails.Add($"{clipName}@{t:0.00}s {tp.Name}: el masanın içinde ({p.ToString("F3")})");
                            }
                            umin = Vector3.Min(umin, p);
                            umax = Vector3.Max(umax, p);
                            foreach (var c in cams)
                            {
                                // jest dinlenmeden başlar: kadraj EaseTime içinde jest çekimine geçer (çalışma anındaki Step ile aynı)
                                TeacherFraming.Shot shot = TeacherFraming.ShotAt(c.rest, c.clip[clipName], t);
                                Vector2 vp = shot.Viewport(p, c.aspect);
                                var px = new Vector2(c.view.x + vp.x * c.view.width, c.view.y + vp.y * c.view.height);
                                // görünüm kenarına en kısa uzaklık (piksel; eksi = dışarıda)
                                float m = Mathf.Min(Mathf.Min(px.x - c.view.xMin, c.view.xMax - px.x),
                                                    Mathf.Min(px.y - c.view.yMin, c.view.yMax - px.y));
                                string ck = c.name;
                                if (!worst.TryGetValue(ck, out var wv) || m < wv.margin)
                                {
                                    worst[ck] = (m, $"{clipName}@{t:0.00}s {tp.Name}");
                                }
                                if (m < 0f && fails.Count < 30)
                                {
                                    fails.Add($"{c.name} {clipName}@{t:0.00}s {tp.Name}: görünüm dışında ({m:0} px)");
                                }
                                if (c.fps.Contains(px) && fails.Count < 30)
                                {
                                    fails.Add($"{c.name} {clipName}@{t:0.00}s {tp.Name}: FPS kutusunun altında");
                                }
                            }
                        }
                    }
                }
                foreach (var kv in worst)
                {
                    T.Log($"[Kadraj] {character} {kv.Key}: kenara en yakın {kv.Value.margin:0} px ({kv.Value.where})");
                }
                T.Log($"[Kadraj] {character}: {frames} kare; Unity birleşik sınır {umin.ToString("F3")}..{umax.ToString("F3")}, " +
                      $"Blender (TeacherFramingBounds) {baked.Min.ToString("F3")}..{baked.Max.ToString("F3")}");
                Assert.IsEmpty(fails, string.Join("\n", fails));
            }
            finally
            {
                T.StopSampling();
                Object.DestroyImmediate(go);
            }
        }

        /// <summary>
        /// Faz 7a kompozisyon: dinlenmede baş tepesi üstten ~%10 aşağıda, masanın üst kenarı alttan %15–20 yukarıda,
        /// belüstü görünümün en az %65'i; telefonda tahta ekranın %33–42'si, öğretmen merkezin biraz sağında; zemin
        /// görünmez (görünümün alt kenarı masaya, masanın üstünden geçen ışınlar duvara zeminin üstünde çarpar).
        /// </summary>
        [TestCase("TeacherMale")]
        [TestCase("TeacherFemale")]
        public void RestComposition_CloseFraming_BoardLeft_NoFloor(string character)
        {
            var go = (GameObject)PrefabUtility.InstantiatePrefab(
                AssetDatabase.LoadAssetAtPath<GameObject>(TeacherPhoneDemoSetup.ModelPath(character, 0)));
            try
            {
                go.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
                var animator = go.GetComponent<Animator>();
                animator.runtimeAnimatorController = null;
                Tracked headTop = TrackedPoints(animator).First(tp => tp.Name == "head top");
                AnimationClip idle = TeacherAnimationSetup.LoadClip(TeacherNames.IdleBreathe);
                var tops = new List<Vector3>();
                for (int f = 0; f <= Mathf.CeilToInt(idle.length * SampleRate); f += 3)
                {
                    T.SamplePose(animator, idle, Mathf.Min(idle.length, f / SampleRate));
                    tops.Add(headTop.Position());
                }
                string key = TeacherFraming.TeacherKey(go.transform);
                foreach ((string name, int w, int h) in Screens)
                {
                    TeacherPhoneDemo.ComputeLayout(new Vector2Int(w, h), SafeArea(w, h), out Rect view, out _, out _);
                    float aspect = view.width / view.height;
                    TeacherFraming.Shot rest = TeacherFraming.Rest(key, aspect);
                    float head = tops.Max(p => rest.Viewport(p, aspect).y);
                    float desk = rest.Viewport(new Vector3(0f, TeacherBoard.DeskTop, TeacherBoard.DeskZ0), aspect).y;
                    float board = rest.Viewport(new Vector3(TeacherBoard.SurfaceX0 - TeacherBoard.FrameWidth, 1.4f, TeacherBoard.SurfaceZ), aspect).x;
                    float teacher = rest.Viewport(Vector3.zero, aspect).x;
                    T.Log($"[Kompozisyon] {character} {name}: baş tepesi üstten %{100f * (1f - head):0.0}, masa kenarı alttan " +
                          $"%{100f * desk:0.0}, belüstü %{100f * (head - desk):0.0}, tahta %{100f * board:0.0}, öğretmen u {teacher:0.00}; çekim {rest}");
                    Assert.That(1f - head, Is.InRange(0.07f, 0.13f), $"{character} {name}: baş tepesi üstten ~%10 aşağıda olmalı");
                    Assert.That(desk, Is.InRange(0.15f, 0.21f), $"{character} {name}: masa kenarı alttan %15–20 yukarıda olmalı");
                    Assert.GreaterOrEqual(head - desk, 0.65f, $"{character} {name}: belüstü görünümün en az %65'i");
                    Assert.That(teacher, Is.InRange(0.5f, 0.62f), $"{character} {name}: öğretmen merkezin biraz sağında");
                    if (aspect < 1f)
                    {
                        Assert.That(board, Is.InRange(0.33f, 0.42f), $"{character} {name}: telefonda tahta ekranın ~%35–40'ı");
                    }
                    // zemin: (1) görünümün alt köşeleri ön panel düzleminde masanın içinde; (2) masanın arka kenarının hemen
                    // üstünden geçen ışın duvara zeminin üstünde çarpar (her çekimde: dinlenme ve genişleyen jestler)
                    foreach (string clipName in TeacherNames.AllClips)
                    {
                        TeacherFraming.Shot shot = TeacherFraming.ForGesture(key, clipName, aspect);
                        float ty = Mathf.Tan(0.5f * shot.Fov * Mathf.Deg2Rad), tx = ty * aspect;
                        float zf = TeacherBoard.DeskZ1 - TeacherBoard.DeskPanelInset;
                        float depth = shot.Distance - zf;
                        float yBottom = shot.Height - ty * depth;
                        Assert.Greater(yBottom, 0.02f, $"{character} {name} {clipName}: görünümün altı panelin altına iniyor");
                        Assert.Less(yBottom, TeacherBoard.DeskTop, $"{character} {name} {clipName}: masa görünümün altında");
                        Assert.Greater(shot.X - tx * depth, TeacherBoard.DeskX0, $"{character} {name} {clipName}: masa sağda bitiyor");
                        Assert.Less(shot.X + tx * depth, TeacherBoard.DeskX1, $"{character} {name} {clipName}: masa solda bitiyor");
                        float slope = (shot.Height - TeacherBoard.DeskTop) / (shot.Distance - TeacherBoard.DeskZ0);
                        float yWall = TeacherBoard.DeskTop - slope * (TeacherBoard.DeskZ0 - TeacherBoard.WallZ);
                        Assert.Greater(yWall, 0.05f, $"{character} {name} {clipName}: masanın arkasında zemin görünüyor");
                    }
                }
            }
            finally
            {
                T.StopSampling();
                Object.DestroyImmediate(go);
            }
        }

        /// <summary>Çalışma anındaki geçiş: genişleme hemen, daralma 0,3 sn gecikmeli; ikisi de 0,4 sn'de biter.</summary>
        [Test]
        public void GestureFraming_EasesWideningAndNarrowing()
        {
            var camGo = new GameObject("Framing Test Camera", typeof(Camera));
            var root = new GameObject("TeacherFemale Root");
            try
            {
                var framing = camGo.AddComponent<TeacherFraming>();
                framing.Teacher = root.transform;
                const float aspect = 1080f / 1621f;
                TeacherFraming.Shot rest = TeacherFraming.Rest("TeacherFemale", aspect);
                TeacherFraming.Shot wide = TeacherFraming.ForGesture("TeacherFemale", TeacherNames.PointBoard, aspect);
                Assert.Greater(wide.Fov, rest.Fov + 0.5f, "telefonda point_board kadrajı genişler");
                Assert.Greater(wide.X, rest.X, "genişlerken tahtaya kayar");
                Assert.IsTrue(TeacherFraming.ForGesture("TeacherFemale", TeacherNames.IdleBreathe, aspect).Same(rest));
                framing.Step(aspect, null, 0.02f);
                Assert.IsTrue(framing.Current.Same(rest));
                framing.Step(aspect, TeacherNames.PointBoard, 0.02f); // hedef değişti: geçiş başlar
                float dt = 1f / 60f;
                float half = 0f;
                for (float t = 0f; t < TeacherFraming.EaseTime + 0.05f; t += dt)
                {
                    framing.Step(aspect, TeacherNames.PointBoard, dt);
                    if (Mathf.Abs(t - 0.5f * TeacherFraming.EaseTime) < 0.5f * dt)
                    {
                        half = framing.Current.Fov;
                    }
                }
                Assert.IsTrue(framing.Current.Same(wide), "0,4 sn sonra jest çekimi");
                Assert.That(half, Is.InRange(rest.Fov + 0.3f * (wide.Fov - rest.Fov), rest.Fov + 0.7f * (wide.Fov - rest.Fov)), "yumuşak geçiş");
                Assert.AreEqual(camGo.GetComponent<Camera>().fieldOfView, wide.Fov, 1e-3f);
                framing.Step(aspect, null, dt);
                for (float t = 0f; t < TeacherFraming.NarrowDelay - 2f * dt; t += dt)
                {
                    framing.Step(aspect, null, dt);
                }
                Assert.IsTrue(framing.Current.Same(wide), "daralma, önceki jest sönene kadar bekler");
                for (float t = 0f; t < TeacherFraming.EaseTime + 0.1f; t += dt)
                {
                    framing.Step(aspect, null, dt);
                }
                Assert.IsTrue(framing.Current.Same(rest), "sonra dinlenme çekimine döner");
            }
            finally
            {
                Object.DestroyImmediate(camGo);
                Object.DestroyImmediate(root);
            }
        }

        /// <summary>Denetlenen noktalar: omuz, dirsek, bilek, parmak uçları (iki el), baş kemiği ve baş tepesi.</summary>
        private static List<Tracked> TrackedPoints(Animator animator)
        {
            var list = new List<Tracked>();
            void Bone(string name, HumanBodyBones b)
            {
                Transform t = animator.GetBoneTransform(b);
                if (t != null)
                {
                    list.Add(new Tracked { Name = name, Position = () => t.position });
                }
            }
            void Tip(string name, HumanBodyBones mid, HumanBodyBones dist)
            {
                Transform a = animator.GetBoneTransform(mid), d = animator.GetBoneTransform(dist);
                if (a != null && d != null)
                {
                    list.Add(new Tracked { Name = name, Position = () => d.position + 0.8f * (d.position - a.position) });
                }
            }
            foreach (string side in new[] { "Left", "Right" })
            {
                bool l = side == "Left";
                Bone(side + " shoulder", l ? HumanBodyBones.LeftUpperArm : HumanBodyBones.RightUpperArm);
                Bone(side + " elbow", l ? HumanBodyBones.LeftLowerArm : HumanBodyBones.RightLowerArm);
                Bone(side + " hand", l ? HumanBodyBones.LeftHand : HumanBodyBones.RightHand);
                Tip(side + " index tip", l ? HumanBodyBones.LeftIndexIntermediate : HumanBodyBones.RightIndexIntermediate,
                    l ? HumanBodyBones.LeftIndexDistal : HumanBodyBones.RightIndexDistal);
                Tip(side + " middle tip", l ? HumanBodyBones.LeftMiddleIntermediate : HumanBodyBones.RightMiddleIntermediate,
                    l ? HumanBodyBones.LeftMiddleDistal : HumanBodyBones.RightMiddleDistal);
                Tip(side + " little tip", l ? HumanBodyBones.LeftLittleIntermediate : HumanBodyBones.RightLittleIntermediate,
                    l ? HumanBodyBones.LeftLittleDistal : HumanBodyBones.RightLittleDistal);
                Tip(side + " thumb tip", l ? HumanBodyBones.LeftThumbIntermediate : HumanBodyBones.RightThumbIntermediate,
                    l ? HumanBodyBones.LeftThumbDistal : HumanBodyBones.RightThumbDistal);
            }
            Bone("head", HumanBodyBones.Head);

            // Baş tepesi: dinlenmede baş kemiğinin üstündeki en yüksek köşe (başörtüsü/saç dahil), baş kemiğine bağlı
            Transform head = animator.GetBoneTransform(HumanBodyBones.Head);
            T.SamplePose(animator, TeacherAnimationSetup.LoadClip(TeacherNames.IdleBreathe), 0f);
            float topY = float.MinValue;
            Vector3 top = head.position;
            foreach (SkinnedMeshRenderer smr in animator.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                var mesh = new Mesh();
                smr.BakeMesh(mesh, true);
                Matrix4x4 m = Matrix4x4.TRS(smr.transform.position, smr.transform.rotation, Vector3.one); // BakeMesh(useScale) ölçeği içerir
                foreach (Vector3 v in mesh.vertices)
                {
                    Vector3 w = m.MultiplyPoint3x4(v);
                    if (w.y > topY && new Vector2(w.x - head.position.x, w.z - head.position.z).magnitude < 0.2f)
                    {
                        topY = w.y;
                        top = w;
                    }
                }
                Object.DestroyImmediate(mesh);
            }
            Vector3 local = Quaternion.Inverse(head.rotation) * (top - head.position);
            list.Add(new Tracked { Name = "head top", Position = () => head.position + head.rotation * local });
            return list;
        }
    }
}
