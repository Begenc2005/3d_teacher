using System.IO;
using NUnit.Framework;
using UmmanMekdep.Teacher.Demo;
using UmmanMekdep.Teacher.Editor;
using UnityEngine;
using T = UmmanMekdep.Teacher.Tests.TeacherAnimationTests;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 7/7a önizlemeleri (docs/previews/faz7a; dosya adları faz7a_*): telefon ekranı simülasyonu 1080x2400 (arayüz + tam genişlik öğretmen
    /// görünümü + 3D tahta), iki öğretmen için dinlenme, point_board (tahtaya bakarken ve öğrenciye dönünce), explain,
    /// think, greet; LOD1 ile dinlenme ve point_board; kol kalkınca omuz yakın planları. Çıktı artifacts/faz4/stills
    /// (CI günlüğe döker). Bakış GazeController.SettleNow ile (point_board'da klip süresine göre tahta/öğrenci).
    /// </summary>
    public class TeacherFaz7Previews
    {
        private const int PhoneW = 1080, PhoneH = 2400;

        private static readonly (string tag, string clip, float nt)[] Poses =
        {
            ("rest", TeacherNames.IdleBreathe, 0f),
            ("point_board_board", TeacherNames.PointBoard, 0.32f),
            ("point_board_student", TeacherNames.PointBoard, 0.64f),
            ("explain", TeacherNames.Explain, 0.5f),
            ("think", TeacherNames.Think, 0.5f),
            ("greet", TeacherNames.Greet, 0.4f),
        };

        private static readonly (string tag, string clip, float nt)[] Lod1Poses =
        {
            ("rest", TeacherNames.IdleBreathe, 0f),
            ("point_board_board", TeacherNames.PointBoard, 0.32f),
        };

        /// <summary>Omuz yakın planları: kolun kalktığı kareler (Faz 7 omuz kırışı denetimi).</summary>
        private static readonly (string tag, string clip, float nt)[] ShoulderPoses =
        {
            ("point_board", TeacherNames.PointBoard, 0.45f),
            ("explain", TeacherNames.Explain, 0.4f),
            ("think", TeacherNames.Think, 0.5f),
        };

        [OneTimeSetUp]
        public void Setup()
        {
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
        }

        [Test]
        [Timeout(3000000)]
        public void Render_Faz7PhoneScreens()
        {
            string[] models =
            {
                TeacherAnimationSetup.MaleModelPath, TeacherAnimationSetup.FemaleModelPath,
                TeacherPhoneDemoSetup.ModelPath("TeacherMale", 1), TeacherPhoneDemoSetup.ModelPath("TeacherFemale", 1),
            };
            TeacherFaz4Previews.RunInDemoScene((cam, framing, go, who) =>
            {
                bool lod1 = who.EndsWith("_LOD1");
                var animator = go.GetComponent<Animator>();
                var gaze = go.GetComponentInParent<GazeController>();
                var face = go.GetComponentInParent<FaceMoodController>();
                bool detail = false;
                using (var phone = new PhoneComposer(PhoneW, PhoneH))
                {
                    phone.SetTeacher(who);
                    T.Log($"[Faz7] {who}: telefon {PhoneW}x{PhoneH}, görünüm {phone.View}, FPS kutusu {phone.Fps}");
                    foreach ((string tag, string clipName, float nt) in lod1 ? Lod1Poses : Poses)
                    {
                        AnimationClip clip = TeacherAnimationSetup.LoadClip(clipName);
                        T.SamplePose(animator, clip, clip.length * nt);
                        if (face != null)
                        {
                            face.ApplyNow(FaceMood.MoodForGesture(clipName == TeacherNames.IdleBreathe ? null : clipName));
                        }
                        if (gaze != null)
                        {
                            gaze.SettleNow(clipName == TeacherNames.IdleBreathe ? null : clipName, nt);
                        }
                        phone.SetStatus(clipName == TeacherNames.IdleBreathe
                            ? UiStrings.Format(UiStrings.Key.TeacherStatus,
                                UiStrings.Get(who.StartsWith("TeacherFemale") ? UiStrings.Key.FemaleTeacher : UiStrings.Key.MaleTeacher),
                                lod1 ? 1 : 0, TeacherRigBuilder.TriangleCount(go))
                            : UiStrings.Format(UiStrings.Key.Gesture, clipName));
                        // Faz 7a: kompozisyon kadrajı jestin çekimiyle (point_board telefonda biraz genişler)
                        Texture2D tex = phone.Compose(cam, framing, go, clipName == TeacherNames.IdleBreathe ? null : clipName);
                        if (framing != null)
                        {
                            T.Log($"[Faz7a] {who} {tag}: çekim {framing.Current}");
                        }
                        detail |= T.HasDetail(tex);
                        File.WriteAllBytes(Path.Combine(TeacherFaz4Previews.Dir("stills"), $"faz7a_{who}_{tag}.jpg"), tex.EncodeToJPG(88));
                        Object.DestroyImmediate(tex);
                    }
                }
                if (!lod1)
                {
                    detail |= ShootShoulders(cam, go, who);
                }
                if (face != null)
                {
                    face.ApplyNow(FaceMood.Mood.Rest);
                }
                return detail;
            }, models);
        }

        /// <summary>
        /// Kalkan kolun omzu: 3/4 önden (kolun tarafından 35°) ve yukarıdan hafif, 0,34 m'lik pencere. Sağ kol kalkan
        /// kliplerde sağ omuz, think'te sol (düşünen el) — her ikisi de çizilir.
        /// </summary>
        private static bool ShootShoulders(Camera cam, GameObject go, string who)
        {
            var animator = go.GetComponent<Animator>();
            var gaze = go.GetComponentInParent<GazeController>();
            Vector3 p0 = cam.transform.position;
            Quaternion r0 = cam.transform.rotation;
            float f0 = cam.fieldOfView;
            bool detail = false;
            const float dist = 0.9f;
            try
            {
                foreach ((string tag, string clipName, float nt) in ShoulderPoses)
                {
                    AnimationClip clip = TeacherAnimationSetup.LoadClip(clipName);
                    T.SamplePose(animator, clip, clip.length * nt);
                    if (gaze != null)
                    {
                        gaze.SettleNow(clipName, nt);
                    }
                    foreach ((string side, HumanBodyBones bone, float yaw) in new[]
                             {
                                 ("R", HumanBodyBones.RightUpperArm, 35f), ("L", HumanBodyBones.LeftUpperArm, -35f),
                             })
                    {
                        Transform arm = animator.GetBoneTransform(bone);
                        if (arm == null)
                        {
                            continue;
                        }
                        Vector3 target = arm.position + new Vector3(0f, 0.02f, 0f);
                        float a = yaw * Mathf.Deg2Rad;
                        // öğretmen +Z'ye bakar; sağ omuz (+X) için kamera +X tarafından
                        var pos = new Vector3(target.x + dist * Mathf.Sin(a), target.y + 0.12f, target.z + dist * Mathf.Cos(a));
                        cam.transform.SetPositionAndRotation(pos, Quaternion.LookRotation(target - pos, Vector3.up));
                        cam.fieldOfView = 2f * Mathf.Atan(0.5f * 0.34f / dist) * Mathf.Rad2Deg;
                        var baked = T.BakeSkinning(go);
                        Texture2D tex;
                        try
                        {
                            tex = T.RenderCamera(cam, 520, 520);
                        }
                        finally
                        {
                            T.UnbakeSkinning(go, baked);
                        }
                        detail |= T.HasDetail(tex);
                        File.WriteAllBytes(Path.Combine(TeacherFaz4Previews.Dir("stills"), $"faz7_{who}_shoulder_{tag}_{side}.jpg"),
                            tex.EncodeToJPG(90));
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
    }
}
