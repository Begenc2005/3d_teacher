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
    /// Faz 7 kadraj kapısı: telefon düzeninde (TeacherPhoneDemo.ComputeLayout) öğretmen görünümü tam genişliktir ve
    /// kamera TeacherFraming.SolveBounds ile kurulur. 9:16, 9:19,5, 9:20 telefonlarda ve 3:4 tablette, iki öğretmenin
    /// 12 klibinin TÜM karelerinde eller (bilek + parmak uçları), dirsekler, omuzlar ve baş (kemik + tepe) görünümün
    /// içinde kalmalı ve FPS kutusunun / düğmelerin altına girmemeli.
    /// </summary>
    public class TeacherFramingTests
    {
        private static readonly (string name, int w, int h)[] Screens =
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
        private static Rect SafeArea(int w, int h) => new Rect(0f, 0f, w, h - Mathf.Round(h * 0.035f));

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

                // Ekran başına kamera (öğretmen kökünde; kök orijinde ve dönüşsüz)
                var cams = new List<(string name, Rect view, Rect fps, Vector3 pos, Quaternion rot, float aspect)>();
                foreach ((string name, int w, int h) in Screens)
                {
                    TeacherPhoneDemo.ComputeLayout(new Vector2Int(w, h), SafeArea(w, h), out Rect view, out _, out Rect fps);
                    float aspect = view.width / view.height;
                    TeacherFraming.FitBox(baked, true, TeacherFraming.DefaultMargin, out Vector3 min, out Vector3 max);
                    TeacherFraming.SolveBounds(min, max, aspect, TeacherFraming.DefaultVerticalFov, TeacherFraming.DefaultPitch,
                        out Vector3 pos, out Quaternion rot);
                    cams.Add((name, view, fps, pos, rot, aspect));
                    // Faz 7: kesik (elbise/ceket alt kenarı) öğretmen masasının arkasında kalmalı
                    float worstCut = float.MinValue;
                    foreach (Vector3 q in cut)
                    {
                        float k = (TeacherBoard.DeskZ0 - q.z) / (pos.z - q.z);
                        Vector3 at = q + k * (pos - q);
                        bool hidden = at.y < TeacherBoard.DeskTop && at.x > TeacherBoard.DeskX0 && at.x < TeacherBoard.DeskX1;
                        worstCut = Mathf.Max(worstCut, at.y - TeacherBoard.DeskTop);
                        Assert.IsTrue(hidden, $"{character} {name}: gövde kesiği masanın üstünden görünüyor ({q.ToString("F3")})");
                    }
                    T.Log($"[Kadraj] {character} {name}: kesik masanın {-100f * worstCut:0.0} cm altında kalıyor ({cut.Count} nokta)");
                    T.Log($"[Kadraj] {character} {name}: kamera {pos.ToString("F3")} uzaklık {pos.z:0.00} m, görünüm en/boy {aspect:0.000}");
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
                                Vector2 v = Project(p, c.pos, c.rot, c.aspect, TeacherFraming.DefaultVerticalFov);
                                var px = new Vector2(c.view.x + (0.5f + 0.5f * v.x) * c.view.width,
                                                     c.view.y + (0.5f + 0.5f * v.y) * c.view.height);
                                // görünüm kenarına en kısa uzaklık (piksel; eksi = dışarıda)
                                float m = Mathf.Min(Mathf.Min(px.x - c.view.xMin, c.view.xMax - px.x),
                                                    Mathf.Min(px.y - c.view.yMin, c.view.yMax - px.y));
                                string key = c.name;
                                if (!worst.TryGetValue(key, out var wv) || m < wv.margin)
                                {
                                    worst[key] = (m, $"{clipName}@{t:0.00}s {tp.Name}");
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
