using System.Collections;
using System.Collections.Generic;
using System.IO;
using NUnit.Framework;
using UmmanMekdep.Teacher.Demo;
using UmmanMekdep.Teacher.Editor;
using UmmanMekdep.Teacher.Tests.Probes;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.TestTools;
using T = UmmanMekdep.Teacher.Tests.TeacherAnimationTests;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 7c: kol ağzı bileğe oturur, içinden arka plan görünmez (telefonda ceket kolunun ağzından tahta görünüyordu,
    /// gömlek manşeti havada halka gibi kalıyordu). Telefondaki gibi ÇALIŞMA ANINDA: demo sahnesi oynatma kipinde
    /// (Animator, GestureController, GazeController, ArmHelperBones ...), Android kalite seviyesi, kare süresi 1/30 sn.
    /// İki öğretmen × 12 klip (LOD0) ve altı jest (LOD1), her karede (SleeveProbe):
    ///  - kol ağzı halkası, astar ve manşet köşeleri bileğe bağlı: bilek çerçevesine (ForeArmTwist) katı bağlı
    ///    olsalardı bulunacakları yerden en çok <see cref="MaxDrift"/>;
    ///  - astar/manşet ceket kolunun dışına taşmaz (halkanın izdüşümü içinde, kol ağzı düzleminin gerisinde);
    ///  - delik yok (çizim): her 4. karede iki bileğin yakın planı (telefon kamerası yönünden ve ±25° yandan) sınıf
    ///    gizli, arka plan düz renk ve uzak kesme düzlemi bileğin 10 cm gerisinde çizilir; kol ağzı halkasının ekrandaki
    ///    iç bölgesinde (kenardan 2,5 piksel içeride) arka plan rengi piksel olmamalı.
    /// </summary>
    public class TeacherWristSleeveTests
    {
        public const float MaxDrift = 0.03f;
        public const float MaxOutside = 0.003f;
        public const float MaxAhead = 0.005f;
        private const int Fps = 30, Size = 200, RenderEvery = 4;
        private const float CamDist = 0.45f, ViewSize = 0.2f, Erode = 2.5f;
        private static readonly Color Key = new Color(1f, 0f, 1f, 1f);
        private static string lastHoleMean = "";

        private static readonly string[] Lod1Clips =
        {
            TeacherNames.Explain, TeacherNames.Encourage, TeacherNames.Praise, TeacherNames.PointBoard,
            TeacherNames.Think, TeacherNames.Greet,
        };

        [OneTimeSetUp]
        public void Setup()
        {
            if (Application.isPlaying)
            {
                return;
            }
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
        }

        [UnityTest]
        [Timeout(2400000)]
        public IEnumerator AllClips_SleeveMouthClosedAndAttached_AtRuntime()
        {
            EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single);
            yield return new EnterPlayMode();
            var run = new SleeveRun();
            yield return run.Measure();
            string report = run.Failures;
            bool rendered = run.Rendered;
            yield return new ExitPlayMode();
            Assert.IsTrue(string.IsNullOrEmpty(report),
                $"Kol ağzı (bileğe bağlılık ≤{MaxDrift * 1000f} mm, taşma ≤{MaxOutside * 1000f} mm, önde ≤{MaxAhead * 1000f} mm, delik 0 piksel):\n" + report);
            Assert.IsTrue(rendered, "delik denetimi için hiç çizim yapılamadı");
        }

        private sealed class Stat
        {
            public float Drift, Outside, Ahead;
            public string DriftAt = "", OutsideAt = "";
            public int Frames, Renders, Holes, HoleFrames;
            public string HoleAt = "";
        }

        private sealed class SleeveRun
        {
            public string Failures;
            public bool Rendered;

            public IEnumerator Measure()
            {
                int quality = QualitySettings.GetQualityLevel();
                QualitySettings.SetQualityLevel(TeacherWristRuntimeTests.AndroidQualityLevel(), true);
                int skinBones = WristProbe.BonesFor(QualitySettings.skinWeights);
                Time.captureFramerate = Fps;
                var failures = new List<string>();
                GameObject classroom = null;
                var rt = new RenderTexture(Size, Size, 24, RenderTextureFormat.ARGB32) { antiAliasing = 1 };
                rt.Create();
                var tex = new Texture2D(Size, Size, TextureFormat.RGB24, false);
                string dir = TeacherFaz4Previews.Dir("stills");
                int dumped = 0;
                try
                {
                    var demo = Object.FindFirstObjectByType<TeacherPhoneDemo>();
                    Assert.IsNotNull(demo);
                    for (int i = 0; i < 600 && !demo.Ready; i++)
                    {
                        yield return null;
                    }
                    Assert.IsTrue(demo.Ready, "demo hazır olmadı");
                    Camera cam = demo.teacherCamera;
                    Assert.IsNotNull(cam);
                    classroom = GameObject.Find("Classroom"); // tahta, masa, duvar: delik arkasında arka plan görünsün
                    if (classroom != null)
                    {
                        classroom.SetActive(false);
                    }
                    foreach ((TeacherPhoneDemo.Gender g, int lod) in new[]
                             {
                                 (TeacherPhoneDemo.Gender.Male, 0), (TeacherPhoneDemo.Gender.Female, 0),
                                 (TeacherPhoneDemo.Gender.Male, 1), (TeacherPhoneDemo.Gender.Female, 1),
                             })
                    {
                        demo.Select(g, lod);
                        for (int i = 0; i < 5; i++)
                        {
                            yield return null;
                        }
                        GameObject go = demo.CurrentTeacher;
                        Assert.IsNotNull(go);
                        var gestures = go.GetComponentInChildren<GestureController>();
                        var probe = new SleeveProbe(go);
                        Assert.IsNotNull(probe.Renderer, $"{g} LOD{lod}: kıyafet ağı yok");
                        Assert.AreEqual(2, probe.Sides.Count, $"{g} LOD{lod}: kol ağzı halkaları bulunamadı");
                        foreach (SleeveProbe.Side sd in probe.Sides)
                        {
                            T.Log($"[KolAğzı] {g} LOD{lod} {sd.Name}: halka {sd.Mouth.Length} köşe (ortalama yarıçap {sd.MouthRadius * 1000f:F0} mm), " +
                                  $"astar {sd.LiningCount}, manşet {sd.ShirtCount} köşe");
                        }
                        foreach (SleeveProbe.Side sd in probe.Sides)
                        {
                            // iki öğretmende kol ağzı astarı; gömlek manşeti yalnız erkekte (elbisede gömlek yok)
                            Assert.Greater(sd.LiningCount, 0, $"{g} LOD{lod} {sd.Name}: kol ağzı astarı yok");
                            if (g == TeacherPhoneDemo.Gender.Male)
                            {
                                Assert.Greater(sd.ShirtCount, 0, $"{g} LOD{lod} {sd.Name}: gömlek manşeti yok");
                            }
                        }
                        foreach (SkinnedMeshRenderer smr in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                        {
                            smr.updateWhenOffscreen = true;
                        }
                        Color bg = Background(cam, go, rt, tex);
                        T.Log($"[KolAğzı] {g} LOD{lod}: arka plan rengi {(Color32)bg}");
                        var hook = go.AddComponent<LateFrameHook>();
                        Assert.IsNotNull(hook);
                        string[] clips = lod == 0 ? TeacherNames.AllClips : Lod1Clips;
                        foreach (string clip in clips)
                        {
                            var stats = new Dictionary<string, Stat> { ["Left"] = new Stat(), ["Right"] = new Stat() };
                            demo.PlayGesture(clip);
                            AnimationClip asset = TeacherAnimationSetup.LoadClip(clip);
                            int minFrames = Mathf.CeilToInt(asset.length * Fps) + 4;
                            int frame = 0;
                            hook.Tick = () =>
                            {
                                foreach ((SleeveProbe.Side sd, SleeveProbe.Sample s) in probe.Measure(skinBones))
                                {
                                    Stat st = stats[sd.Name];
                                    st.Frames++;
                                    if (s.Drift > st.Drift)
                                    {
                                        st.Drift = s.Drift;
                                        st.DriftAt = $"kare {frame} {s.DriftWhat}";
                                    }
                                    if (s.Outside > st.Outside)
                                    {
                                        st.Outside = s.Outside;
                                        st.OutsideAt = "kare " + frame;
                                    }
                                    st.Ahead = Mathf.Max(st.Ahead, s.Ahead);
                                }
                                frame++;
                            };
                            int tail = -1, lastRendered = -1;
                            float t0 = Time.realtimeSinceStartup;
                            while (frame < 20 * Fps && Time.realtimeSinceStartup - t0 < 300f)
                            {
                                yield return null;
                                int f = frame;
                                if (f > 0 && f != lastRendered && f % RenderEvery == 0)
                                {
                                    lastRendered = f;
                                    foreach (SleeveProbe.Side sd in probe.Sides)
                                    {
                                        int view = (f / RenderEvery) % 3;
                                        (int holes, Texture2D shot) = Holes(cam, probe, sd, skinBones, view, rt, tex, bg);
                                        Stat st = stats[sd.Name];
                                        st.Renders++;
                                        Rendered = true;
                                        if (holes > 0)
                                        {
                                            st.HoleFrames++;
                                            if (holes > st.Holes)
                                            {
                                                st.Holes = holes;
                                                st.HoleAt = $"kare {f} görünüm {view}, delik rengi ort. {lastHoleMean}";
                                            }
                                            if (dumped < 12)
                                            {
                                                // .jpg: CI günlüğüne stills/*.jpg ile birlikte yazılır (delik pikselleri yeşil)
                                                File.WriteAllBytes(Path.Combine(dir, $"kolagzi_delik_{g}_LOD{lod}_{clip}_{sd.Name}_{f}.jpg"), shot.EncodeToJPG(95));
                                                dumped++;
                                            }
                                        }
                                    }
                                }
                                bool done = clip == TeacherNames.IdleBreathe ? f >= minFrames : gestures.CurrentOneShot == null && f > 2;
                                if (done && tail < 0)
                                {
                                    tail = f + 15;
                                }
                                if (tail >= 0 && f >= tail)
                                {
                                    break;
                                }
                            }
                            hook.Tick = null;
                            Assert.Greater(frame, 2, clip + ": kare sonu kancası çalışmadı");
                            foreach (KeyValuePair<string, Stat> kv in stats)
                            {
                                Stat st = kv.Value;
                                string line = $"{g} LOD{lod} {clip} {kv.Key}: {st.Frames} kare, bileğe bağlılık {st.Drift * 1000f:F1} mm ({st.DriftAt}), " +
                                              $"kol dışına taşma {st.Outside * 1000f:F1} mm ({st.OutsideAt}), kol ağzının önüne {st.Ahead * 1000f:F1} mm, " +
                                              $"delik {st.Holes} piksel ({st.HoleFrames}/{st.Renders} çizim{(st.Holes > 0 ? ", " + st.HoleAt : "")})";
                                T.Log("[KolAğzı] " + line);
                                if (st.Drift > MaxDrift || st.Outside > MaxOutside || st.Ahead > MaxAhead || st.Holes > 0)
                                {
                                    failures.Add(line);
                                }
                            }
                        }
                        Object.Destroy(hook);
                    }
                }
                finally
                {
                    if (classroom != null)
                    {
                        classroom.SetActive(true);
                    }
                    rt.Release();
                    Object.DestroyImmediate(rt);
                    Object.DestroyImmediate(tex);
                    Time.captureFramerate = 0;
                    QualitySettings.SetQualityLevel(quality, true);
                    Failures = string.Join("\n", failures);
                }
            }
        }

        /// <summary>Kamera ayarları değiştirilmiş, çizilmiş, geri alınmış; görüntü tex'e okunur.</summary>
        private static void Shoot(Camera cam, Vector3 pos, Vector3 target, float far, RenderTexture rt, Texture2D tex)
        {
            Transform ct = cam.transform;
            Vector3 p0 = ct.position;
            Quaternion r0 = ct.rotation;
            float fov0 = cam.fieldOfView, near0 = cam.nearClipPlane, far0 = cam.farClipPlane;
            Rect rect0 = cam.rect;
            CameraClearFlags clear0 = cam.clearFlags;
            Color bg0 = cam.backgroundColor;
            RenderTexture target0 = cam.targetTexture, active0 = RenderTexture.active;
            try
            {
                ct.SetPositionAndRotation(pos, Quaternion.LookRotation(target - pos, Vector3.up));
                cam.fieldOfView = 2f * Mathf.Atan(0.5f * ViewSize / CamDist) * Mathf.Rad2Deg;
                cam.nearClipPlane = 0.05f;
                cam.farClipPlane = far;
                cam.rect = new Rect(0f, 0f, 1f, 1f);
                cam.aspect = 1f;
                cam.clearFlags = CameraClearFlags.SolidColor;
                cam.backgroundColor = Key;
                var request = new RenderPipeline.StandardRequest { destination = rt };
                if (RenderPipeline.SupportsRenderRequest(cam, request))
                {
                    RenderPipeline.SubmitRenderRequest(cam, request);
                }
                else
                {
                    cam.targetTexture = rt;
                    cam.Render();
                }
                RenderTexture.active = rt;
                tex.ReadPixels(new Rect(0, 0, Size, Size), 0, 0);
                tex.Apply();
            }
            finally
            {
                RenderTexture.active = active0;
                cam.targetTexture = target0;
                ct.SetPositionAndRotation(p0, r0);
                cam.fieldOfView = fov0;
                cam.nearClipPlane = near0;
                cam.farClipPlane = far0;
                cam.rect = rect0;
                cam.ResetAspect();
                cam.clearFlags = clear0;
                cam.backgroundColor = bg0;
            }
        }

        /// <summary>Öğretmen gizliyken çizilen arka plan rengi (son işlem rengi değiştirebilir).</summary>
        private static Color Background(Camera cam, GameObject teacher, RenderTexture rt, Texture2D tex)
        {
            var hidden = new List<Renderer>();
            foreach (Renderer r in teacher.GetComponentsInChildren<Renderer>())
            {
                if (r.enabled)
                {
                    r.enabled = false;
                    hidden.Add(r);
                }
            }
            try
            {
                Vector3 c = teacher.transform.position + Vector3.up;
                Shoot(cam, c + new Vector3(0f, 0f, 1f), c, 3f, rt, tex);
                Shoot(cam, c + new Vector3(0f, 0f, 1f), c, 3f, rt, tex); // ilk çizimde ışık önbellekleri boş olabilir
                return tex.GetPixel(Size / 2, Size / 2);
            }
            finally
            {
                foreach (Renderer r in hidden)
                {
                    r.enabled = true;
                }
            }
        }

        /// <summary>Bir bileğin yakın planında kol ağzının iç bölgesindeki arka plan pikselleri.</summary>
        private static (int, Texture2D) Holes(Camera cam, SleeveProbe probe, SleeveProbe.Side sd, int skinBones, int view,
                                              RenderTexture rt, Texture2D tex, Color bg)
        {
            Vector3[] ring = probe.Pose(sd.Mouth, skinBones);
            Vector3 target = Vector3.zero;
            foreach (Vector3 p in ring)
            {
                target += p;
            }
            target /= ring.Length;
            Vector3 toCam = (cam.transform.position - target).normalized;
            float yaw = view == 1 ? 25f : view == 2 ? -25f : 0f;
            float pitch = view == 0 ? 0f : 10f;
            toCam = Quaternion.AngleAxis(yaw, Vector3.up) * toCam;
            toCam = Quaternion.AngleAxis(pitch, Vector3.Cross(toCam, Vector3.up).normalized) * toCam;
            Vector3 pos = target + toCam * CamDist;
            Shoot(cam, pos, target, CamDist + 0.10f, rt, tex);

            // halkanın ekrandaki çokgeni (kamera geçici olarak aynı konuma alınarak izdüşüm)
            Transform ct = cam.transform;
            Vector3 p0 = ct.position;
            Quaternion r0 = ct.rotation;
            float fov0 = cam.fieldOfView;
            var poly = new Vector2[ring.Length];
            Matrix4x4 vp;
            try
            {
                ct.SetPositionAndRotation(pos, Quaternion.LookRotation(target - pos, Vector3.up));
                cam.fieldOfView = 2f * Mathf.Atan(0.5f * ViewSize / CamDist) * Mathf.Rad2Deg;
                cam.aspect = 1f;
                vp = cam.projectionMatrix * cam.worldToCameraMatrix;
            }
            finally
            {
                ct.SetPositionAndRotation(p0, r0);
                cam.fieldOfView = fov0;
                cam.ResetAspect();
            }
            for (int i = 0; i < ring.Length; i++)
            {
                Vector4 c = vp * new Vector4(ring[i].x, ring[i].y, ring[i].z, 1f);
                poly[i] = new Vector2((c.x / c.w * 0.5f + 0.5f) * Size, (c.y / c.w * 0.5f + 0.5f) * Size);
            }
            float x0 = Size, y0 = Size, x1 = 0f, y1 = 0f;
            foreach (Vector2 p in poly)
            {
                x0 = Mathf.Min(x0, p.x);
                y0 = Mathf.Min(y0, p.y);
                x1 = Mathf.Max(x1, p.x);
                y1 = Mathf.Max(y1, p.y);
            }
            int holes = 0;
            long sr = 0, sg = 0, sb = 0;
            Color32[] px = tex.GetPixels32();
            Color32 b = bg;
            for (int y = Mathf.Max(0, (int)y0); y <= Mathf.Min(Size - 1, (int)y1); y++)
            {
                for (int x = Mathf.Max(0, (int)x0); x <= Mathf.Min(Size - 1, (int)x1); x++)
                {
                    var p = new Vector2(x + 0.5f, y + 0.5f);
                    if (!SleeveProbe.Inside(poly, p) || SleeveProbe.EdgeDistance(poly, p) < Erode)
                    {
                        continue;
                    }
                    Color32 c = px[y * Size + x];
                    if (System.Math.Abs(c.r - b.r) + System.Math.Abs(c.g - b.g) + System.Math.Abs(c.b - b.b) < 30)
                    {
                        holes++;
                        sr += c.r;
                        sg += c.g;
                        sb += c.b;
                        px[y * Size + x] = new Color32(0, 255, 0, 255);
                    }
                }
            }
            if (holes > 0)
            {
                lastHoleMean = $"({sr / holes}, {sg / holes}, {sb / holes})";
                tex.SetPixels32(px);
                tex.Apply();
            }
            return (holes, tex);
        }
    }
}
