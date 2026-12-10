using System.Text;
using NUnit.Framework;
using UmmanMekdep.Teacher.Editor;
using UnityEditor;
using UnityEngine;
using T = UmmanMekdep.Teacher.Tests.TeacherAnimationTests;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 4b tanı (geçici): Humanoid klibin Unity'de oynatılan kol pozu, aynı FBX'in Generic (kemik dönüşleri
    /// birebir) oynatılmasıyla karşılaştırılır; kol kasları günlüğe yazılır. [Yeniden-hedef] satırları.
    /// </summary>
    public class TeacherRetargetDiagTests
    {
        private const string Dir = "Assets/_RetargetDiag";

        [Test]
        public void Diag_HumanoidVersusGeneric()
        {
            TeacherModelPostprocessor.VerifyAll();
            TeacherAnimationSetup.EnsureAll();
            if (!AssetDatabase.IsValidFolder(Dir))
            {
                AssetDatabase.CreateFolder("Assets", "_RetargetDiag");
            }
            try
            {
                foreach ((string clip, float[] times) in new[]
                         {
                             ("talk_1", new[] { 0.0f, 0.9f, 1.7f }), ("point_board", new[] { 0.6f, 2.5f }),
                             ("listen", new[] { 1.1f }),
                         })
                {
                    Run(clip, times);
                }
            }
            finally
            {
                AssetDatabase.DeleteAsset(Dir);
            }
        }

        private static void Run(string clipName, float[] times)
        {
            string src = "Assets/Animations/Teacher/" + clipName + ".fbx";
            string gen = Dir + "/" + clipName + "_gen.fbx";
            Assert.IsTrue(AssetDatabase.CopyAsset(src, gen), gen);
            var mi = (ModelImporter)AssetImporter.GetAtPath(gen);
            mi.animationType = ModelImporterAnimationType.Generic;
            mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            mi.SaveAndReimport();

            AnimationClip genClip = null;
            foreach (Object o in AssetDatabase.LoadAllAssetsAtPath(gen))
            {
                if (o is AnimationClip c && !c.name.StartsWith("__preview__"))
                {
                    genClip = c;
                }
            }
            Assert.IsNotNull(genClip, "generic klip");
            AnimationClip humClip = TeacherAnimationSetup.LoadClip(clipName);

            var genGo = (GameObject)Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(gen));
            var humGo = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(src));
            var chrGo = (GameObject)PrefabUtility.InstantiatePrefab(
                AssetDatabase.LoadAssetAtPath<GameObject>(TeacherAnimationSetup.MaleModelPath));
            try
            {
                foreach (float t in times)
                {
                    var sb = new StringBuilder($"[Yeniden-hedef] {clipName} t={t:0.0}\n");
                    Animator ga = genGo.GetComponent<Animator>();
                    if (ga != null)
                    {
                        ga.runtimeAnimatorController = null;
                    }
                    AnimationMode.StartAnimationMode();
                    AnimationMode.BeginSampling();
                    AnimationMode.SampleAnimationClip(genGo, genClip, t);
                    AnimationMode.EndSampling();
                    sb.Append("  generic : ").Append(Arm(genGo.transform)).Append('\n');
                    T.StopSampling();

                    Animator ha = humGo.GetComponent<Animator>();
                    ha.runtimeAnimatorController = null;
                    sb.Append($"  klip avatar human={ha.avatar != null && ha.avatar.isHuman}\n");
                    T.SamplePose(ha, humClip, t);
                    sb.Append("  humanoid(klip modeli): ").Append(Arm(humGo.transform)).Append('\n');
                    T.StopSampling();

                    Animator ca = chrGo.GetComponent<Animator>();
                    ca.runtimeAnimatorController = null;
                    T.SamplePose(ca, humClip, t);
                    sb.Append("  humanoid(erkek)      : ").Append(Arm(chrGo.transform)).Append('\n');
                    var hp = new HumanPose();
                    using (var h = new HumanPoseHandler(ca.avatar, chrGo.transform))
                    {
                        h.GetHumanPose(ref hp);
                    }
                    sb.Append("  kaslar: ");
                    for (int i = 0; i < hp.muscles.Length; i++)
                    {
                        string n = HumanTrait.MuscleName[i];
                        if (n.Contains("Arm") || n.Contains("Shoulder") || n.Contains("Hand Down") || n.Contains("Hand In"))
                        {
                            sb.Append($"{n}={hp.muscles[i]:0.00}[{HumanTrait.GetMuscleDefaultMin(i):0},{HumanTrait.GetMuscleDefaultMax(i):0}] ");
                        }
                    }
                    T.StopSampling();
                    T.Log(sb.ToString());
                }
                foreach ((float up, float low, float stretch) in new[] { (0f, 0f, 0.05f), (1f, 1f, 0.05f), (0.5f, 0.5f, 0f) })
                {
                    Variant(clipName, src, times, up, low, stretch);
                }
                var hd = ((ModelImporter)AssetImporter.GetAtPath(TeacherAnimationSetup.MaleModelPath)).humanDescription;
                foreach (HumanBone hb in hd.human)
                {
                    if (hb.humanName == "RightUpperArm")
                    {
                        T.Log($"[Yeniden-hedef] erkek RightUpperArm sınırı: varsayılan={hb.limit.useDefaultValues} " +
                              $"min={hb.limit.min} max={hb.limit.max} merkez={hb.limit.center} uzunluk={hb.limit.axisLength}");
                    }
                }
            }
            finally
            {
                T.StopSampling();
                Object.DestroyImmediate(genGo);
                Object.DestroyImmediate(humGo);
                Object.DestroyImmediate(chrGo);
            }
        }

        /// <summary>Klip ve erkek modelinin kopyaları, başka büküm dağıtımı / esneme ile: Humanoid poz.</summary>
        private static void Variant(string clipName, string src, float[] times, float up, float low, float stretch)
        {
            string tag = $"{up:0.0}_{low:0.0}_{stretch:0.00}".Replace('.', 'p');
            string clipPath = $"{Dir}/{clipName}_{tag}.fbx";
            string chrPath = $"{Dir}/male_{tag}.fbx";
            foreach ((string from, string to) in new[] { (src, clipPath), (TeacherAnimationSetup.MaleModelPath, chrPath) })
            {
                if (AssetImporter.GetAtPath(to) == null)
                {
                    Assert.IsTrue(AssetDatabase.CopyAsset(from, to), to);
                }
                var mi = (ModelImporter)AssetImporter.GetAtPath(to);
                HumanDescription hd = mi.humanDescription;
                hd.upperArmTwist = up;
                hd.lowerArmTwist = low;
                hd.armStretch = stretch;
                mi.humanDescription = hd;
                mi.animationType = ModelImporterAnimationType.Human;
                mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
                mi.SaveAndReimport();
            }
            AnimationClip clip = null;
            foreach (Object o in AssetDatabase.LoadAllAssetsAtPath(clipPath))
            {
                if (o is AnimationClip c && !c.name.StartsWith("__preview__"))
                {
                    clip = c;
                }
            }
            var go = (GameObject)Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(chrPath));
            try
            {
                Animator a = go.GetComponent<Animator>();
                a.runtimeAnimatorController = null;
                foreach (float t in times)
                {
                    T.SamplePose(a, clip, t);
                    T.Log($"[Yeniden-hedef] {clipName} t={t:0.0} büküm {up}/{low} esneme {stretch} human={a.isHuman}: {Arm(go.transform)}");
                    T.StopSampling();
                }
            }
            finally
            {
                T.StopSampling();
                Object.DestroyImmediate(go);
            }
        }

        private static string Arm(Transform root)
        {
            Transform hips = Find(root, "mixamorig:Hips");
            var sb = new StringBuilder();
            foreach (string n in new[] { "RightArm", "RightForeArm", "RightHand", "LeftForeArm", "LeftHand" })
            {
                Transform t = Find(root, "mixamorig:" + n);
                if (t != null && hips != null)
                {
                    sb.Append($"{n}={hips.InverseTransformPoint(t.position):F3} ");
                }
            }
            return sb.ToString();
        }

        private static Transform Find(Transform t, string name)
        {
            if (t.name == name)
            {
                return t;
            }
            foreach (Transform c in t)
            {
                Transform r = Find(c, name);
                if (r != null)
                {
                    return r;
                }
            }
            return null;
        }
    }
}
