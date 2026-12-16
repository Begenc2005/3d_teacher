using System.Collections.Generic;
using NUnit.Framework;
using UmmanMekdep.Teacher.Demo;
using UmmanMekdep.Teacher.Editor;
using UnityEditor;
using UnityEngine;
using T = UmmanMekdep.Teacher.Tests.TeacherAnimationTests;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 7b: el tahtanın içine girmez. Bütün kliplerin (point_board başta, tahtaya bakan/uzanan hepsi) bütün
    /// karelerinde iki elin ve parmakların kemikleri (parmak uçları dahil) ve el ağı (köşesi el/parmak kemiğine bağlı
    /// deri ve kol ağzı) tahtanın yanal/dikey kapsamındaysa yeşil yüzey düzleminin en az <see cref="MinClearance"/>
    /// önündedir; ön kol (kol ağzı dahil) de düzlemin önünde kalır. Tahta öğretmen kökünde sabit olduğundan geometri en/boy
    /// oranına bağlı değildir; dört ekran oranında ayrıca kameranın elin önünde (el tahtanın önünde çizilir) olduğu
    /// denetlenir (o oranın jest çekimiyle).
    /// </summary>
    public class TeacherBoardClearanceTests
    {
        public const float MinClearance = 0.05f;
        private const float ForearmClearance = 0.0f;
        private const float SampleRate = 30f;

        [OneTimeSetUp]
        public void Setup()
        {
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
        }

        /// <summary>Nokta tahtanın (çerçeve dahil) önündeki dikdörtgenin içinde mi (öğretmen kökünde).</summary>
        private static bool OverBoard(Vector3 p) =>
            p.x > TeacherBoard.SurfaceX0 - TeacherBoard.FrameWidth && p.x < TeacherBoard.SurfaceX1 + TeacherBoard.FrameWidth &&
            p.y > TeacherBoard.SurfaceY0 - TeacherBoard.FrameWidth && p.y < TeacherBoard.SurfaceY1 + TeacherBoard.FrameWidth;

        [TestCase("TeacherMale")]
        [TestCase("TeacherFemale")]
        public void AllClips_HandsStayInFrontOfBoard(string character)
        {
            var go = (GameObject)PrefabUtility.InstantiatePrefab(
                AssetDatabase.LoadAssetAtPath<GameObject>(TeacherPhoneDemoSetup.ModelPath(character, 0)));
            try
            {
                go.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
                var animator = go.GetComponent<Animator>();
                animator.runtimeAnimatorController = null;

                // el + parmak kemikleri (iki el) ve ön kollar
                var hand = new HashSet<Transform>();
                var forearm = new HashSet<Transform>();
                foreach (HumanBodyBones hb in new[] { HumanBodyBones.LeftHand, HumanBodyBones.RightHand })
                {
                    Transform h = animator.GetBoneTransform(hb);
                    Assert.IsNotNull(h, character + ": " + hb);
                    foreach (Transform t in h.GetComponentsInChildren<Transform>(true))
                    {
                        hand.Add(t);
                    }
                }
                foreach (HumanBodyBones hb in new[] { HumanBodyBones.LeftLowerArm, HumanBodyBones.RightLowerArm })
                {
                    forearm.Add(animator.GetBoneTransform(hb));
                }
                var tips = new List<(Transform a, Transform d)>();
                foreach (Transform t in hand)
                {
                    if (t.childCount == 0 && t.parent != null && hand.Contains(t.parent))
                    {
                        tips.Add((t.parent, t));
                    }
                }

                // el/ön kol köşeleri (en ağır kemiğe göre), ağ başına
                var skins = new List<(SkinnedMeshRenderer smr, int[] handIdx, int[] armIdx)>();
                foreach (SkinnedMeshRenderer smr in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                {
                    Transform[] bones = smr.bones;
                    BoneWeight[] bw = smr.sharedMesh.boneWeights;
                    var hi = new List<int>();
                    var ai = new List<int>();
                    for (int i = 0; i < bw.Length; i++)
                    {
                        int b = bw[i].boneIndex0;
                        Transform bt = b >= 0 && b < bones.Length ? bones[b] : null;
                        if (bt == null)
                        {
                            continue;
                        }
                        if (hand.Contains(bt))
                        {
                            hi.Add(i);
                        }
                        else if (forearm.Contains(bt))
                        {
                            ai.Add(i);
                        }
                    }
                    if (hi.Count + ai.Count > 0)
                    {
                        skins.Add((smr, hi.ToArray(), ai.ToArray()));
                    }
                }
                Assert.IsNotEmpty(skins, character + ": el ağı bulunamadı");

                // dört ekran oranında jest çekimleri (kamera elin önünde mi)
                string key = TeacherFraming.TeacherKey(go.transform);
                var shots = new List<(string name, float aspect)>();
                foreach ((string name, int w, int h) in TeacherFramingTests.Screens)
                {
                    TeacherPhoneDemo.ComputeLayout(new Vector2Int(w, h), TeacherFramingTests.SafeArea(w, h), out Rect view, out _, out _);
                    shots.Add((name, view.width / view.height));
                }

                var fails = new List<string>();
                var mesh = new Mesh();
                foreach (string clipName in TeacherNames.AllClips)
                {
                    AnimationClip clip = TeacherAnimationSetup.LoadClip(clipName);
                    var camZ = new List<float>();
                    foreach (var s in shots)
                    {
                        camZ.Add(TeacherFraming.ForGesture(key, clipName, s.aspect).Distance);
                    }
                    float worstBone = float.MaxValue, worstMesh = float.MaxValue, worstArm = float.MaxValue;
                    string whereBone = "-", whereMesh = "-";
                    int n = Mathf.CeilToInt(clip.length * SampleRate);
                    for (int f = 0; f <= n; f++)
                    {
                        float t = Mathf.Min(clip.length, f / SampleRate);
                        T.SamplePose(animator, clip, t);
                        bool near = false;
                        void Bone(Vector3 p, string what)
                        {
                            if (p.x > TeacherBoard.SurfaceX0 - TeacherBoard.FrameWidth - 0.25f)
                            {
                                near = true;
                            }
                            if (!OverBoard(p))
                            {
                                return;
                            }
                            float gap = p.z - TeacherBoard.SurfaceZ;
                            if (gap < worstBone)
                            {
                                worstBone = gap;
                                whereBone = $"{t:0.00}s {what}";
                            }
                            foreach (float cz in camZ)
                            {
                                if (cz <= p.z && fails.Count < 30)
                                {
                                    fails.Add($"{clipName}@{t:0.00}s {what}: kamera elin arkasında");
                                }
                            }
                        }
                        foreach (Transform b in hand)
                        {
                            Bone(b.position, b.name);
                        }
                        foreach ((Transform a, Transform d) in tips)
                        {
                            Bone(d.position + 0.8f * (d.position - a.position), d.name + " ucu");
                        }
                        if (!near)
                        {
                            continue; // eller tahtadan uzakta: ağ pişirmeye gerek yok
                        }
                        foreach ((SkinnedMeshRenderer smr, int[] hi, int[] ai) in skins)
                        {
                            smr.BakeMesh(mesh, true);
                            Matrix4x4 m = Matrix4x4.TRS(smr.transform.position, smr.transform.rotation, Vector3.one);
                            Vector3[] v = mesh.vertices;
                            foreach (int i in hi)
                            {
                                Vector3 p = m.MultiplyPoint3x4(v[i]);
                                if (OverBoard(p) && p.z - TeacherBoard.SurfaceZ < worstMesh)
                                {
                                    worstMesh = p.z - TeacherBoard.SurfaceZ;
                                    whereMesh = $"{t:0.00}s {smr.name}#{i}";
                                }
                            }
                            foreach (int i in ai)
                            {
                                Vector3 p = m.MultiplyPoint3x4(v[i]);
                                if (OverBoard(p))
                                {
                                    worstArm = Mathf.Min(worstArm, p.z - TeacherBoard.SurfaceZ);
                                }
                            }
                        }
                    }
                    if (worstBone < float.MaxValue || worstMesh < float.MaxValue)
                    {
                        T.Log($"[Tahta] {character} {clipName}: tahta düzleminin önünde en az — kemik {100f * worstBone:0.0} cm ({whereBone}), " +
                              $"el ağı {100f * worstMesh:0.0} cm ({whereMesh}), ön kol {(worstArm < float.MaxValue ? $"{100f * worstArm:0.0} cm" : "tahta önünde değil")}");
                    }
                    if (worstBone < MinClearance)
                    {
                        fails.Add($"{clipName}: el/parmak kemiği tahtaya {100f * worstBone:0.0} cm ({whereBone}), en az {100f * MinClearance:0} cm olmalı");
                    }
                    if (worstMesh < MinClearance)
                    {
                        fails.Add($"{clipName}: el ağı tahtaya {100f * worstMesh:0.0} cm ({whereMesh}), en az {100f * MinClearance:0} cm olmalı");
                    }
                    if (worstArm < ForearmClearance)
                    {
                        fails.Add($"{clipName}: ön kol tahtanın içine giriyor ({100f * worstArm:0.0} cm)");
                    }
                }
                Object.DestroyImmediate(mesh);
                Assert.IsEmpty(fails, character + ":\n" + string.Join("\n", fails));
            }
            finally
            {
                T.StopSampling();
                Object.DestroyImmediate(go);
            }
        }
    }
}
