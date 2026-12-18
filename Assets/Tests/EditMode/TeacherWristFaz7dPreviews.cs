using System.Collections;
using System.Collections.Generic;
using System.IO;
using NUnit.Framework;
using UmmanMekdep.Teacher.Demo;
using UmmanMekdep.Teacher.Editor;
using UmmanMekdep.Teacher.Tests.Probes;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.TestTools;
using T = UmmanMekdep.Teacher.Tests.TeacherAnimationTests;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 7d önizlemeleri (docs/previews/faz7d), telefondaki gibi ÇALIŞMA ANINDA: demo sahnesi oynatma kipinde
    /// (bütün çalışma anı bileşenleri, Android kalite seviyesi), her klip PlayGesture ile başlar; klibin
    /// %10/%30/%50/%70/%90'ında telefon ekranı 1080x2400 çizilir (ızgara için 1/3 ölçekte kaydedilir). El jestlerinde
    /// %50'de iki elin yakın planı: avuç normali (sarı ok) ve parmak yönü (camgöbeği ok) çizili, ölçüler günlükte.
    /// Faz 7d incelemesi: encourage'ın %30/%50/%70 kareleri ayrıca tam çözünürlükte (1080x2400) kaydedilir.
    /// Çıktı artifacts/faz4/stills (CI günlüğe döker; ızgara Tools/ci ile değil yerelde birleştirilir).
    /// </summary>
    public class TeacherWristFaz7dPreviews
    {
        private const int PhoneW = 1080, PhoneH = 2400, Fps = 30, CloseSize = 480, Scale = 3;
        private static readonly float[] Times = { 0.1f, 0.3f, 0.5f, 0.7f, 0.9f };

        private static readonly HashSet<string> HandGestures = new HashSet<string>
        {
            TeacherNames.Explain, TeacherNames.Encourage, TeacherNames.Praise, TeacherNames.PointBoard, TeacherNames.Think,
            TeacherNames.Greet, TeacherNames.Talk1, TeacherNames.Talk3,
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
        public IEnumerator Render_Faz7dPhoneGridAndHandCloseUps()
        {
            EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single);
            yield return new EnterPlayMode();

            int quality = QualitySettings.GetQualityLevel();
            QualitySettings.SetQualityLevel(TeacherWristRuntimeTests.AndroidQualityLevel(), true);
            Time.captureFramerate = Fps;
            var demo = Object.FindFirstObjectByType<TeacherPhoneDemo>();
            Assert.IsNotNull(demo);
            for (int i = 0; i < 600 && !demo.Ready; i++)
            {
                yield return null;
            }
            Assert.IsTrue(demo.Ready, "demo hazır olmadı");
            Camera cam = demo.teacherCamera;
            Assert.IsNotNull(cam);
            string dir = TeacherFaz4Previews.Dir("stills");
            var phone = new PhoneComposer(PhoneW, PhoneH);
            int vw = Mathf.RoundToInt(phone.View.width), vh = Mathf.RoundToInt(phone.View.height);
            var rt = new RenderTexture(vw, vh, 24, RenderTextureFormat.ARGB32) { antiAliasing = 1 };
            rt.Create();
            Rect rect0 = cam.rect;
            cam.rect = new Rect(0f, 0f, 1f, 1f);
            cam.targetTexture = rt;
            bool detail = false;
            try
            {
                foreach (TeacherPhoneDemo.Gender g in new[] { TeacherPhoneDemo.Gender.Male, TeacherPhoneDemo.Gender.Female })
                {
                    string who = g == TeacherPhoneDemo.Gender.Male ? "TeacherMale" : "TeacherFemale";
                    demo.Select(g, 0);
                    demo.PlayGesture(TeacherNames.IdleBreathe);
                    for (int i = 0; i < 20; i++)
                    {
                        yield return null;
                    }
                    GameObject go = demo.CurrentTeacher;
                    var animator = go.GetComponentInChildren<Animator>();
                    var gestures = go.GetComponentInChildren<GestureController>();
                    foreach (SkinnedMeshRenderer smr in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                    {
                        smr.updateWhenOffscreen = true;
                    }
                    HandSemantics.Rig[] rigs = { HandSemantics.Rig.Bind(animator, false), HandSemantics.Rig.Bind(animator, true) };
                    var settle = go.AddComponent<LateFrameHook>();
                    yield return TeacherWristHandSemanticsTests.SettleRest(settle, rigs, demo.teacherCamera,
                        new Dictionary<string, HandSemantics.Sample>());
                    Object.Destroy(settle);
                    TeacherBoard board = Object.FindFirstObjectByType<TeacherBoard>();
                    phone.SetTeacher(who);
                    foreach (string clip in TeacherNames.AllClips)
                    {
                        demo.PlayGesture(TeacherNames.IdleBreathe);
                        for (int i = 0; i < 20; i++)
                        {
                            yield return null;
                        }
                        demo.PlayGesture(clip);
                        phone.SetStatus(UiStrings.Format(UiStrings.Key.Gesture, clip));
                        foreach (float nt in Times)
                        {
                            for (int i = 0; i < 10 * Fps && gestures.CurrentNormalizedTime < nt; i++)
                            {
                                yield return null;
                            }
                            string pct = Mathf.RoundToInt(nt * 100f).ToString("00");
                            Texture2D tex = phone.ComposeLive(cam);
                            detail |= T.HasDetail(tex);
                            Texture2D small = Downscale(tex, PhoneW / Scale, PhoneH / Scale);
                            Object.DestroyImmediate(tex);
                            File.WriteAllBytes(Path.Combine(dir, $"faz7d_{who}_{clip}_{pct}.jpg"), small.EncodeToJPG(82));
                            Object.DestroyImmediate(small);
                            if (clip == TeacherNames.Encourage && nt >= 0.3f && nt <= 0.7f)
                            {
                                Texture2D full = phone.ComposeLive(cam);
                                File.WriteAllBytes(Path.Combine(dir, $"faz7d_{who}_{clip}_{pct}_tam.jpg"), full.EncodeToJPG(85));
                                Object.DestroyImmediate(full);
                            }
                            if (nt == 0.5f && HandGestures.Contains(clip))
                            {
                                var lines = new List<string>();
                                Texture2D close = ShootHands(cam, rigs, board, lines);
                                File.WriteAllBytes(Path.Combine(dir, $"faz7d_{who}_{clip}_el.jpg"), close.EncodeToJPG(88));
                                Object.DestroyImmediate(close);
                                T.Log($"[Faz7d] {who} {clip} %50 (nt {gestures.CurrentNormalizedTime:F2}): " + string.Join(" | ", lines));
                            }
                        }
                        for (int i = 0; i < 10 * Fps && gestures.CurrentOneShot != null; i++)
                        {
                            yield return null;
                        }
                    }
                }
            }
            finally
            {
                cam.targetTexture = null;
                cam.rect = rect0;
                rt.Release();
                Object.DestroyImmediate(rt);
                phone.Dispose();
                Time.captureFramerate = 0;
                QualitySettings.SetQualityLevel(quality, true);
            }
            yield return new ExitPlayMode();
            if (!detail)
            {
                Assert.Ignore("Görüntüler tek renk: bu makinede GPU çizimi yok olabilir.");
            }
        }

        /// <summary>
        /// İki elin yakın planı yan yana (solda öğretmenin sağ eli), telefon kamerası yönünden; avuç normali sarı,
        /// parmak yönü camgöbeği ok. Masa yakın planda gizlenir.
        /// </summary>
        private static Texture2D ShootHands(Camera cam, HandSemantics.Rig[] rigs, TeacherBoard board, List<string> lines)
        {
            Vector3 p0 = cam.transform.position;
            Quaternion r0 = cam.transform.rotation;
            float f0 = cam.fieldOfView;
            var output = new Texture2D(2 * CloseSize, CloseSize, TextureFormat.RGB24, false);
            GameObject desk = GameObject.Find("Desk");
            bool deskOn = desk != null && desk.activeSelf;
            if (deskOn)
            {
                desk.SetActive(false);
            }
            try
            {
                int x = 0;
                foreach (HandSemantics.Rig rig in rigs)
                {
                    HandSemantics.Sample s = rig.Measure(p0, board != null ? board.PointWorld : (Vector3?)null);
                    lines.Add($"{rig.Side} avuç ({s.N.x:F2} {s.N.y:F2} {s.N.z:F2}) ·yukarı {s.NUp:F2} ·kamera {s.NCam:F2} ·gövde {s.NBody:F2}, " +
                              $"parmak·gövde {s.FBody:F2}, burulma {s.Twist:F0}°, el tipi {s.Handed:F2}, parmak bükümü {s.FlexText()} " +
                              $"(toplam en çok {s.CurlSum:F0}°), parmak ucu·kamera {s.FingerCam:F2}, bilek ekstansiyonu {s.WristExt:F0}°, " +
                              $"dirsek {s.Elbow:F0}°");
                    Vector3 target = s.C;
                    Vector3 dirToCam = (p0 - target).normalized;
                    const float dist = 0.7f;
                    Vector3 pos = target + dirToCam * dist;
                    cam.transform.SetPositionAndRotation(pos, Quaternion.LookRotation(target - pos, Vector3.up));
                    cam.fieldOfView = 2f * Mathf.Atan(0.5f * 0.32f / dist) * Mathf.Rad2Deg;
                    Texture2D t = T.RenderCamera(cam, CloseSize, CloseSize);
                    cam.aspect = 1f;
                    Arrow(t, cam, s.C, s.C + 0.10f * s.N, new Color(1f, 0.85f, 0.1f), 4);
                    Arrow(t, cam, s.C, s.C + 0.07f * s.F, new Color(0.1f, 0.9f, 0.95f), 2);
                    cam.ResetAspect();
                    output.SetPixels(x, 0, CloseSize, CloseSize, t.GetPixels());
                    Object.DestroyImmediate(t);
                    x += CloseSize;
                }
                output.Apply();
                return output;
            }
            finally
            {
                cam.transform.SetPositionAndRotation(p0, r0);
                cam.fieldOfView = f0;
                if (deskOn)
                {
                    desk.SetActive(true);
                }
            }
        }

        private static void Arrow(Texture2D tex, Camera cam, Vector3 a, Vector3 b, Color col, int r)
        {
            Vector2 P(Vector3 w)
            {
                Vector3 v = cam.WorldToViewportPoint(w);
                return new Vector2(v.x * tex.width, v.y * tex.height);
            }

            Vector2 pa = P(a), pb = P(b);
            Line(tex, pa, pb, col, r);
            Vector2 d = pb - pa;
            if (d.magnitude < 1f)
            {
                Disc(tex, pb, r + 3, col);
                return;
            }
            d.Normalize();
            Vector2 side = new Vector2(-d.y, d.x);
            float head = 6f * r + 6f;
            Line(tex, pb, pb - head * d + 0.6f * head * side, col, r);
            Line(tex, pb, pb - head * d - 0.6f * head * side, col, r);
            Disc(tex, pa, r + 2, col);
            tex.Apply();
        }

        private static void Line(Texture2D tex, Vector2 a, Vector2 b, Color col, int r)
        {
            int steps = Mathf.CeilToInt((b - a).magnitude) + 1;
            for (int i = 0; i <= steps; i++)
            {
                Disc(tex, Vector2.Lerp(a, b, i / (float)steps), r, col);
            }
        }

        private static void Disc(Texture2D tex, Vector2 c, int r, Color col)
        {
            for (int dy = -r; dy <= r; dy++)
            {
                for (int dx = -r; dx <= r; dx++)
                {
                    if (dx * dx + dy * dy > r * r)
                    {
                        continue;
                    }
                    int px = Mathf.RoundToInt(c.x) + dx, py = Mathf.RoundToInt(c.y) + dy;
                    if (px >= 0 && py >= 0 && px < tex.width && py < tex.height)
                    {
                        tex.SetPixel(px, py, col);
                    }
                }
            }
        }

        private static Texture2D Downscale(Texture2D tex, int w, int h)
        {
            var tmp = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32);
            Graphics.Blit(tex, tmp);
            RenderTexture prev = RenderTexture.active;
            RenderTexture.active = tmp;
            var small = new Texture2D(w, h, TextureFormat.RGB24, false);
            small.ReadPixels(new Rect(0, 0, w, h), 0, 0);
            small.Apply();
            RenderTexture.active = prev;
            RenderTexture.ReleaseTemporary(tmp);
            return small;
        }
    }
}
