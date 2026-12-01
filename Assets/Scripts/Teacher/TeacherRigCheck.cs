using System.Collections.Generic;
using System.Text;
using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Bir öğretmen modelinin kılavuzdaki adlara uyup uymadığını raporlar: 15 vizem, 13 mimik,
    /// göz kemikleri ve 12 Animator durumu. Ücretsiz bir model Blender'da uyarlandıktan sonra
    /// Unity'de hızlı kontrol için (Editor menüsü: Umman Mekdep > Seçili Öğretmeni Doğrula).
    /// </summary>
    public static class TeacherRigCheck
    {
        public sealed class Report
        {
            public readonly List<string> MissingVisemes = new List<string>();
            public readonly List<string> MissingExpressions = new List<string>();
            public readonly List<string> MissingBones = new List<string>();
            public readonly List<string> MissingClips = new List<string>();
            public readonly List<string> Notes = new List<string>();

            public bool IsComplete =>
                MissingVisemes.Count == 0 && MissingExpressions.Count == 0 &&
                MissingBones.Count == 0 && MissingClips.Count == 0;

            public override string ToString()
            {
                var sb = new StringBuilder();
                sb.AppendLine(IsComplete ? "Öğretmen modeli kılavuzla uyumlu." : "Öğretmen modelinde eksikler var:");
                Append(sb, "Vizemler", MissingVisemes, TeacherNames.VisemeBlendShapes.Length);
                Append(sb, "Mimikler", MissingExpressions, TeacherNames.ExpressionBlendShapes.Length);
                Append(sb, "Kemikler", MissingBones, 2);
                Append(sb, "Animator durumları", MissingClips, TeacherNames.AllClips.Length);
                foreach (string note in Notes)
                {
                    sb.AppendLine("- " + note);
                }
                return sb.ToString();
            }

            private static void Append(StringBuilder sb, string title, List<string> missing, int total)
            {
                sb.AppendLine(missing.Count == 0
                    ? $"- {title}: {total}/{total} tamam"
                    : $"- {title}: {total - missing.Count}/{total}, eksik: {string.Join(", ", missing)}");
            }
        }

        public static Report Run(GameObject root)
        {
            var report = new Report();
            if (root == null)
            {
                report.Notes.Add("Kök nesne yok.");
                report.MissingVisemes.AddRange(TeacherNames.VisemeBlendShapes);
                report.MissingExpressions.AddRange(TeacherNames.ExpressionBlendShapes);
                report.MissingBones.Add("LeftEye");
                report.MissingBones.Add("RightEye");
                report.MissingClips.AddRange(TeacherNames.AllClips);
                return report;
            }

            BlendShapeSet visemes = BlendShapeSet.Find(TeacherNames.VisemeBlendShapes, root.transform, null, root, "RigCheck", false);
            BlendShapeSet expressions = BlendShapeSet.Find(TeacherNames.ExpressionBlendShapes, root.transform, null, root, "RigCheck", false);
            report.MissingVisemes.AddRange(visemes.Missing);
            report.MissingExpressions.AddRange(expressions.Missing);

            Animator animator = root.GetComponentInChildren<Animator>();
            CheckEye(root.transform, animator, HumanBodyBones.LeftEye, TeacherNames.LeftEyeBoneNames, "LeftEye", report);
            CheckEye(root.transform, animator, HumanBodyBones.RightEye, TeacherNames.RightEyeBoneNames, "RightEye", report);

            if (animator == null)
            {
                report.Notes.Add("Animator yok.");
                report.MissingClips.AddRange(TeacherNames.AllClips);
            }
            else if (animator.runtimeAnimatorController == null)
            {
                report.Notes.Add("Animator Controller atanmamış.");
                report.MissingClips.AddRange(TeacherNames.AllClips);
            }
            else
            {
                if (!animator.isHuman)
                {
                    report.Notes.Add("Avatar Humanoid değil (kılavuz: Unity Humanoid).");
                }

                // Klip adlarını controller'daki AnimationClip'lerden kontrol et (Animator oynatılmıyorken de çalışır).
                var clipNames = new HashSet<string>();
                foreach (AnimationClip clip in animator.runtimeAnimatorController.animationClips)
                {
                    if (clip != null)
                    {
                        clipNames.Add(clip.name);
                    }
                }
                foreach (string name in TeacherNames.AllClips)
                {
                    if (!clipNames.Contains(name))
                    {
                        report.MissingClips.Add(name);
                    }
                }
            }

            return report;
        }

        private static void CheckEye(Transform root, Animator animator, HumanBodyBones bone, string[] names, string label, Report report)
        {
            if (animator != null && animator.isHuman && animator.avatar != null && animator.GetBoneTransform(bone) != null)
            {
                return;
            }
            foreach (Transform t in root.GetComponentsInChildren<Transform>(true))
            {
                if (System.Array.IndexOf(names, t.name) >= 0)
                {
                    return;
                }
            }
            report.MissingBones.Add(label);
        }
    }
}
