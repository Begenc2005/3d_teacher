using UnityEditor;
using UnityEngine;

namespace UmmanMekdep.Teacher.Editor
{
    /// <summary>Seçili öğretmen modelini kılavuz adlarına göre kontrol eder ve sonucu konsola yazar.</summary>
    public static class TeacherRigCheckMenu
    {
        private const string MenuPath = "Umman Mekdep/Seçili Öğretmeni Doğrula";

        [MenuItem(MenuPath)]
        public static void ValidateSelected()
        {
            GameObject go = Selection.activeGameObject;
            TeacherRigCheck.Report report = TeacherRigCheck.Run(go);
            if (report.IsComplete)
            {
                Debug.Log("[RigCheck] " + report, go);
            }
            else
            {
                Debug.LogWarning("[RigCheck] " + report, go);
            }
        }

        [MenuItem(MenuPath, true)]
        public static bool ValidateSelectedEnabled() => Selection.activeGameObject != null;
    }
}
