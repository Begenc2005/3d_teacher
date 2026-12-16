using System.Collections.Generic;
using System.IO;
using NUnit.Framework;
using UmmanMekdep.Teacher.Editor;
using UnityEngine;
using T = UmmanMekdep.Teacher.Tests.TeacherAnimationTests;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 7b önizlemeleri (docs/previews/faz7b; dosya adları faz7b_*): point_board yakın planları, iki öğretmen.
    /// İki an: gösterme duruşu (nt 0,32) ve elin tahtaya en yakın olduğu kare (30 fps tarama). İki görünüş: önden
    /// (perspektif, ~0,6 m pencere) ve yandan (tahta düzlemine paralel, tahtanın dış kenarının ötesinden ortografik bakış:
    /// yüzey bir çizgi olarak görünür, aradaki boşluk ölçeklidir). El ile tahta arasındaki en kısa mesafe kırmızı çubukla
    /// (tahta yüzeyinden en yakın el noktasına) gösterilir ve günlüğe yazılır ([Faz7b] satırları). Çıktı artifacts/faz4/stills.
    /// </summary>
    public class TeacherFaz7bPreviews
    {
        private const int W = 720, H = 720;
        private const float SampleRate = 30f, HoldNt = 0.32f;

        [OneTimeSetUp]
        public void Setup()
        {
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
        }

        [Test]
        [Timeout(1200000)]
        public void Render_PointBoardCloseups()
        {
            TeacherFaz4Previews.RunInDemoScene((cam, framing, go, who) =>
            {
                TeacherBoard board = Object.FindFirstObjectByType<TeacherBoard>();
                Assert.IsNotNull(board, "sahnede tahta yok");
                Transform root = board.TeacherRoot != null ? board.TeacherRoot : board.transform;
                var animator = go.GetComponent<Animator>();
                var gaze = go.GetComponentInParent<GazeController>();
                var face = go.GetComponentInParent<FaceMoodController>();
                AnimationClip clip = TeacherAnimationSetup.LoadClip(TeacherNames.PointBoard);
                var hand = new List<Transform>(animator.GetBoneTransform(HumanBodyBones.RightHand).GetComponentsInChildren<Transform>(true));
                hand.AddRange(animator.GetBoneTransform(HumanBodyBones.LeftHand).GetComponentsInChildren<Transform>(true));

                // tahtaya en yakın kare
                float bestT = clip.length * HoldNt, best = float.MaxValue;
                int n = Mathf.CeilToInt(clip.length * SampleRate);
                for (int f = 0; f <= n; f++)
                {
                    float t = Mathf.Min(clip.length, f / SampleRate);
                    T.SamplePose(animator, clip, t);
                    (float gap, _) = Nearest(root, hand, null);
                    if (gap < best)
                    {
                        best = gap;
                        bestT = t;
                    }
                }

                bool detail = false;
                if (face != null)
                {
                    face.ApplyNow(FaceMood.MoodForGesture(TeacherNames.PointBoard));
                }
                Vector3 p0 = cam.transform.position;
                Quaternion r0 = cam.transform.rotation;
                float f0 = cam.fieldOfView, near0 = cam.nearClipPlane, far0 = cam.farClipPlane;
                bool ortho0 = cam.orthographic;
                float size0 = cam.orthographicSize;
                var mesh = new Mesh();
                try
                {
                    foreach ((string tag, float t) in new[] { ("hold", clip.length * HoldNt), ("closest", bestT) })
                    {
                        float nt = t / clip.length;
                        T.SamplePose(animator, clip, t);
                        if (gaze != null)
                        {
                            gaze.SettleNow(TeacherNames.PointBoard, nt);
                        }
                        (float gap, Vector3 pLocal) = Nearest(root, hand, go.GetComponentsInChildren<SkinnedMeshRenderer>(), mesh);
                        Transform hr = animator.GetBoneTransform(HumanBodyBones.RightHand);
                        Vector3 c = root.InverseTransformPoint(hr.position);
                        T.Log($"[Faz7b] {who} point_board {tag} ({t:0.00} s, nt {nt:0.00}): el/parmak tahta yüzeyinin {100f * gap:0.0} cm önünde " +
                              $"(en yakın nokta x {pLocal.x:0.00}, y {pLocal.y:0.00}); sağ el bileği {100f * (c.z - TeacherBoard.SurfaceZ):0.0} cm önde");

                        GameObject bar = MeasureBar(root, pLocal);
                        var baked = T.BakeSkinning(go);
                        try
                        {
                            // önden: elin önünden, hafif yukarıdan
                            Vector3 target = root.TransformPoint(new Vector3(c.x + 0.05f, c.y + 0.02f, 0.5f * (c.z + TeacherBoard.SurfaceZ)));
                            Vector3 pos = target + root.TransformDirection(new Vector3(-0.15f, 0.12f, 1.1f));
                            cam.orthographic = false;
                            cam.nearClipPlane = 0.05f;
                            cam.farClipPlane = 20f;
                            cam.transform.SetPositionAndRotation(pos, Quaternion.LookRotation(target - pos, root.up));
                            cam.fieldOfView = 2f * Mathf.Atan(0.5f * 0.62f / Vector3.Distance(pos, target)) * Mathf.Rad2Deg;
                            detail |= Save(cam, $"faz7b_{who}_point_board_{tag}_front.jpg");

                            // yandan: tahtanın dış kenarının ötesinden, yüzeye paralel (ortografik)
                            Vector3 sTarget = root.TransformPoint(new Vector3(c.x, c.y, TeacherBoard.SurfaceZ + 0.16f));
                            Vector3 sPos = root.TransformPoint(new Vector3(TeacherBoard.SurfaceX1 + 0.8f, c.y, TeacherBoard.SurfaceZ + 0.16f));
                            cam.orthographic = true;
                            cam.orthographicSize = 0.3f;
                            cam.nearClipPlane = 0.01f;
                            cam.transform.SetPositionAndRotation(sPos, Quaternion.LookRotation(sTarget - sPos, root.up));
                            detail |= Save(cam, $"faz7b_{who}_point_board_{tag}_side.jpg");
                        }
                        finally
                        {
                            T.UnbakeSkinning(go, baked);
                            Material barMat = bar.GetComponent<MeshRenderer>().sharedMaterial;
                            Object.DestroyImmediate(bar);
                            if (barMat != null && barMat.hideFlags == HideFlags.DontSave)
                            {
                                Object.DestroyImmediate(barMat);
                            }
                        }
                    }
                }
                finally
                {
                    Object.DestroyImmediate(mesh);
                    cam.orthographic = ortho0;
                    cam.orthographicSize = size0;
                    cam.transform.SetPositionAndRotation(p0, r0);
                    cam.fieldOfView = f0;
                    cam.nearClipPlane = near0;
                    cam.farClipPlane = far0;
                    if (face != null)
                    {
                        face.ApplyNow(FaceMood.Mood.Rest);
                    }
                }
                return detail;
            }, new[] { TeacherAnimationSetup.MaleModelPath, TeacherAnimationSetup.FemaleModelPath });
        }

        private static bool OverBoard(Vector3 p) =>
            p.x > TeacherBoard.SurfaceX0 - TeacherBoard.FrameWidth && p.x < TeacherBoard.SurfaceX1 + TeacherBoard.FrameWidth &&
            p.y > TeacherBoard.SurfaceY0 - TeacherBoard.FrameWidth && p.y < TeacherBoard.SurfaceY1 + TeacherBoard.FrameWidth;

        /// <summary>
        /// Tahta kapsamındaki el/parmak kemikleri, parmak uçları (son kemiğin uzantısı) ve (verilirse) el ağı köşeleri
        /// arasında tahta düzlemine en yakın nokta (öğretmen kökünde) ve mesafesi. Kapsamda nokta yoksa +∞.
        /// </summary>
        private static (float gap, Vector3 p) Nearest(Transform root, List<Transform> hand, SkinnedMeshRenderer[] skins, Mesh mesh = null)
        {
            float best = float.MaxValue;
            Vector3 bp = Vector3.zero;
            void Try(Vector3 world)
            {
                Vector3 p = root.InverseTransformPoint(world);
                if (OverBoard(p) && p.z - TeacherBoard.SurfaceZ < best)
                {
                    best = p.z - TeacherBoard.SurfaceZ;
                    bp = p;
                }
            }
            var set = new HashSet<Transform>(hand);
            foreach (Transform b in hand)
            {
                Try(b.position);
                if (b.childCount == 0 && b.parent != null && set.Contains(b.parent))
                {
                    Try(b.position + 0.8f * (b.position - b.parent.position));
                }
            }
            if (skins != null && mesh != null)
            {
                foreach (SkinnedMeshRenderer smr in skins)
                {
                    Transform[] bones = smr.bones;
                    BoneWeight[] bw = smr.sharedMesh.boneWeights;
                    smr.BakeMesh(mesh, true);
                    Matrix4x4 m = Matrix4x4.TRS(smr.transform.position, smr.transform.rotation, Vector3.one);
                    Vector3[] v = mesh.vertices;
                    for (int i = 0; i < bw.Length && i < v.Length; i++)
                    {
                        int k = bw[i].boneIndex0;
                        if (k >= 0 && k < bones.Length && bones[k] != null && set.Contains(bones[k]))
                        {
                            Try(m.MultiplyPoint3x4(v[i]));
                        }
                    }
                }
            }
            return (best, bp);
        }

        /// <summary>Tahta yüzeyinden en yakın el noktasına ince kırmızı ölçü çubuğu (geçici, kaydedilmez).</summary>
        private static GameObject MeasureBar(Transform root, Vector3 pLocal)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = "Faz7b ölçü";
            go.hideFlags = HideFlags.DontSave;
            Object.DestroyImmediate(go.GetComponent<Collider>());
            float len = Mathf.Max(0.001f, pLocal.z - TeacherBoard.SurfaceZ);
            go.transform.SetPositionAndRotation(root.TransformPoint(new Vector3(pLocal.x, pLocal.y, TeacherBoard.SurfaceZ + 0.5f * len)), root.rotation);
            go.transform.localScale = new Vector3(0.006f, 0.006f, len);
            Shader unlit = Shader.Find("Universal Render Pipeline/Unlit");
            var r = go.GetComponent<MeshRenderer>();
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            if (unlit != null)
            {
                var mat = new Material(unlit) { hideFlags = HideFlags.DontSave };
                mat.SetColor("_BaseColor", new Color(0.95f, 0.1f, 0.1f, 1f));
                r.sharedMaterial = mat;
            }
            return go;
        }

        private static bool Save(Camera cam, string file)
        {
            Texture2D tex = T.RenderCamera(cam, W, H);
            bool detail = T.HasDetail(tex);
            File.WriteAllBytes(Path.Combine(TeacherFaz4Previews.Dir("stills"), file), tex.EncodeToJPG(90));
            Object.DestroyImmediate(tex);
            return detail;
        }
    }
}
