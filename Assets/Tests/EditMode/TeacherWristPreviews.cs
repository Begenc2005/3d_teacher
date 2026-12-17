using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using NUnit.Framework;
using UmmanMekdep.Teacher.Demo;
using UmmanMekdep.Teacher.Editor;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.TestTools;
using T = UmmanMekdep.Teacher.Tests.TeacherAnimationTests;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 7c önizlemeleri (docs/previews/faz7c): telefondaki çizimle aynı olsun diye ÇALIŞMA ANINDA üretilir: demo
    /// sahnesi oynatma kipinde (TeacherPhoneDemo, Animator + controller, GestureController geçişleri, GazeController,
    /// FaceMood, Blink, ArmHelperBones, TeacherFraming'in kendi kadrajı; deri GPU'da, Android kalite seviyesi), jest
    /// demo düğmesindeki gibi PlayGesture ile başlatılır, klibin %25/%50/%75'inde telefon ekranı 1080x2400 (arayüz
    /// telefondaki kodla) ve iki bileğin yakın planı çekilir. Karşılaştırma için aynı kareler Faz 7b klipleriyle
    /// (Assets/Tests/Faz7bReference, AnimatorOverrideController) ve Faz 7b'nin Android deri ayarıyla (2 kemik) de
    /// çekilir (yarım çözünürlük). Çıktı artifacts/faz4/stills (CI günlüğe döker).
    /// </summary>
    public class TeacherWristPreviews
    {
        private const int PhoneW = 1080, PhoneH = 2400, Fps = 30, CloseSize = 480;
        private const string ReferenceFolder = "Assets/Tests/Faz7bReference";

        private static readonly string[] Clips =
        {
            TeacherNames.Explain, TeacherNames.Encourage, TeacherNames.Praise, TeacherNames.PointBoard,
            TeacherNames.Think, TeacherNames.Greet,
        };

        private static readonly float[] Times = { 0.25f, 0.5f, 0.75f };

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
        public IEnumerator Render_Faz7cRuntimePhoneScreens()
        {
            EditorSceneManager.OpenScene(ProjectSetup.DemoScenePath, OpenSceneMode.Single);
            yield return new EnterPlayMode();

            int quality = QualitySettings.GetQualityLevel();
            QualitySettings.SetQualityLevel(TeacherWristRuntimeTests.AndroidQualityLevel(), true);
            SkinWeights android = QualitySettings.skinWeights;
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
            // öğretmen kamerası telefondaki pencere oranında çizer: TeacherFraming LateUpdate'te bu oranla kadrajlar
            Rect rect0 = cam.rect;
            cam.rect = new Rect(0f, 0f, 1f, 1f);
            cam.targetTexture = rt;
            bool detail = false;
            var log = new List<string>();
            try
            {
                foreach (TeacherPhoneDemo.Gender g in new[] { TeacherPhoneDemo.Gender.Male, TeacherPhoneDemo.Gender.Female })
                {
                    string who = g == TeacherPhoneDemo.Gender.Male ? "TeacherMale" : "TeacherFemale";
                    foreach (bool reference in new[] { false, true })
                    {
                        demo.Select(g, 0);
                        if (demo.CurrentTeacher != null && reference)
                        {
                            // önce 7c geçişinde kurulan öğretmen: temiz başlasın
                            demo.Select(g == TeacherPhoneDemo.Gender.Male ? TeacherPhoneDemo.Gender.Female : TeacherPhoneDemo.Gender.Male, 0);
                            yield return null;
                            demo.Select(g, 0);
                        }
                        for (int i = 0; i < 5; i++)
                        {
                            yield return null;
                        }
                        GameObject go = demo.CurrentTeacher;
                        var animator = go.GetComponentInChildren<Animator>();
                        var gestures = go.GetComponentInChildren<GestureController>();
                        if (reference)
                        {
                            animator.runtimeAnimatorController = ReferenceController(animator.runtimeAnimatorController);
                        }
                        QualitySettings.skinWeights = reference ? SkinWeights.TwoBones : android;
                        foreach (SkinnedMeshRenderer smr in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                        {
                            smr.updateWhenOffscreen = true; // toplu kipte oyun görünümü yok: deri her karede kurulsun
                        }
                        var probe = new WristProbe(go);
                        phone.SetTeacher(who);
                        string phase = reference ? "faz7b" : "faz7c";
                        foreach (string clip in Clips)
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
                                if (reference)
                                {
                                    TextureScale(ref tex, PhoneW / 2, PhoneH / 2);
                                }
                                File.WriteAllBytes(Path.Combine(dir, $"{phase}_{who}_{clip}_{pct}.jpg"), tex.EncodeToJPG(reference ? 80 : 84));
                                Object.DestroyImmediate(tex);
                                Texture2D close = ShootWrists(cam, animator);
                                File.WriteAllBytes(Path.Combine(dir, $"{phase}_{who}_{clip}_{pct}_bilek.jpg"), close.EncodeToJPG(86));
                                Object.DestroyImmediate(close);
                                string m = string.Join(", ", probe.Measure(reference ? 2 : WristProbe.BonesFor(android)).Select(x =>
                                    $"{x.side} fleks {x.s.Flex:F0}° sapma {x.s.Dev:F0}° el burulması {x.s.Twist:F0}° kol ağzı {1000f * x.s.CuffGap:F0} mm"));
                                string line = $"[Faz7c] {phase} {who} {clip} %{pct} (nt {gestures.CurrentNormalizedTime:F2}): {m}";
                                log.Add(line);
                                T.Log(line);
                            }
                            for (int i = 0; i < 10 * Fps && gestures.CurrentOneShot != null; i++)
                            {
                                yield return null;
                            }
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
                QualitySettings.skinWeights = android; // 7b karşılaştırması 2 kemiğe indirmişti: Android seviyesini geri koy
                QualitySettings.SetQualityLevel(quality, true);
            }
            yield return new ExitPlayMode();
            if (!detail)
            {
                Assert.Ignore("Görüntüler tek renk: bu makinede GPU çizimi yok olabilir.");
            }
        }

        /// <summary>Aynı controller, Faz 7b klipleriyle (durumlar ve geçişler aynı).</summary>
        private static RuntimeAnimatorController ReferenceController(RuntimeAnimatorController current)
        {
            var aoc = new AnimatorOverrideController(current);
            var pairs = new List<KeyValuePair<AnimationClip, AnimationClip>>();
            aoc.GetOverrides(pairs);
            for (int i = 0; i < pairs.Count; i++)
            {
                string path = $"{ReferenceFolder}/{pairs[i].Key.name}.fbx";
                AnimationClip old = AssetDatabase.LoadAllAssetsAtPath(path).OfType<AnimationClip>()
                    .FirstOrDefault(c => !c.name.StartsWith("__preview__"));
                if (old != null)
                {
                    pairs[i] = new KeyValuePair<AnimationClip, AnimationClip>(pairs[i].Key, old);
                }
            }
            aoc.ApplyOverrides(pairs);
            return aoc;
        }

        /// <summary>
        /// İki bileğin yakın planı yan yana (izleyicinin solunda öğretmenin sağ eli), telefon kamerası yönünden. Masa
        /// (kameraya bilekten yakın) yakın planda gizlenir: eli kapatmasın.
        /// </summary>
        private static Texture2D ShootWrists(Camera cam, Animator animator)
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
                foreach (HumanBodyBones hb in new[] { HumanBodyBones.RightHand, HumanBodyBones.LeftHand })
                {
                    Transform hand = animator.GetBoneTransform(hb);
                    Transform fore = animator.GetBoneTransform(hb == HumanBodyBones.RightHand ? HumanBodyBones.RightLowerArm : HumanBodyBones.LeftLowerArm);
                    // bilek ekleminin biraz ötesi (el ve kol ağzı birlikte)
                    Vector3 target = hand.position + 0.25f * (hand.position - fore.position).normalized * 0.3f;
                    Vector3 dirToCam = (p0 - target).normalized;
                    const float dist = 0.7f;
                    Vector3 pos = target + dirToCam * dist;
                    cam.transform.SetPositionAndRotation(pos, Quaternion.LookRotation(target - pos, Vector3.up));
                    cam.fieldOfView = 2f * Mathf.Atan(0.5f * 0.30f / dist) * Mathf.Rad2Deg;
                    Texture2D t = T.RenderCamera(cam, CloseSize, CloseSize);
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

        private static void TextureScale(ref Texture2D tex, int w, int h)
        {
            var rt = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32);
            Graphics.Blit(tex, rt);
            RenderTexture prev = RenderTexture.active;
            RenderTexture.active = rt;
            var small = new Texture2D(w, h, TextureFormat.RGB24, false);
            small.ReadPixels(new Rect(0, 0, w, h), 0, 0);
            small.Apply();
            RenderTexture.active = prev;
            RenderTexture.ReleaseTemporary(rt);
            Object.DestroyImmediate(tex);
            tex = small;
        }
    }
}
