using System.Collections.Generic;
using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Kol yardımcı (twist) kemikleri (Tools/blender/arm_helpers.py). Humanoid Animator bu kemiklere dokunmaz;
    /// Animator'dan sonra (LateUpdate) burada sürülürler:
    ///   &lt;Side&gt;ArmTwist     = üst kolun (Shoulder'a göre) yerel dönüşünün upperArmShare'i: omuz başı köşeleri
    ///                         iki kemik arasında kiriş yerine yarım açılı yayla döner, ceket omzu kabarmaz/çökmez.
    ///   &lt;Side&gt;ForeArmTwist = elin kendi ekseni etrafındaki bükümünün foreArmShare'i: bilek bükümü ön kola yayılır.
    ///                         Faz 7c: 0,7 (önce 0,5): pronasyon/supinasyon gerçekte ön kolun alt ucunda (radius) olur;
    ///                         avuç yukarı jestlerde elin ön kol ucuna göre kendi burulması ±30° içinde kalır.
    /// Dinlenme dönüşleri SkinnedMeshRenderer bağlama pozlarından (bindpose) alınır: bileşen herhangi bir pozda
    /// eklenebilir, düzenleme modu önizlemeleri de <see cref="ApplyTo"/> ile aynı kuralı uygular.
    /// </summary>
    [DefaultExecutionOrder(100)]
    public sealed class ArmHelperBones : MonoBehaviour
    {
        public const string Prefix = "mixamorig:";

        [Range(0f, 1f)] public float upperArmShare = 0.5f;
        [Range(0f, 1f)] public float foreArmShare = 0.7f;

        private sealed class Side
        {
            public Transform Arm, ArmTwist, Hand, ForeArmTwist;
            public Quaternion ArmTwistRest, HandRest, ForeArmTwistRest;
            public Vector3 HandAxis; // elin dinlenme Y ekseni, ön kol uzayında
        }

        private readonly List<Side> _sides = new List<Side>();
        private bool _bound;

        /// <summary>Bulunan yardımcı kemik çifti sayısı (0: model yardımcı kemiksiz, bileşen bir şey yapmaz).</summary>
        public int Count
        {
            get
            {
                Bind();
                return _sides.Count;
            }
        }

        private void Awake() => Bind();

        private void LateUpdate() => Apply();

        public void Apply()
        {
            Bind();
            foreach (Side s in _sides)
            {
                if (s.ArmTwist != null)
                {
                    // aynı ebeveyn (Shoulder) ve aynı dinlenme ekseni: yerel dönüşte yarım yol
                    s.ArmTwist.localRotation = Quaternion.Slerp(s.ArmTwistRest, s.Arm.localRotation, upperArmShare);
                }
                if (s.ForeArmTwist != null)
                {
                    Quaternion d = s.Hand.localRotation * Quaternion.Inverse(s.HandRest); // ön kol uzayında
                    float angle = TwistAngle(d, s.HandAxis);
                    s.ForeArmTwist.localRotation = Quaternion.AngleAxis(angle * foreArmShare, s.HandAxis) * s.ForeArmTwistRest;
                }
            }
        }

        /// <summary>d dönüşünün axis (birim) etrafındaki büküm açısı (derece, -180..180).</summary>
        public static float TwistAngle(Quaternion d, Vector3 axis)
        {
            Vector3 p = Vector3.Project(new Vector3(d.x, d.y, d.z), axis);
            var tw = new Quaternion(p.x, p.y, p.z, d.w);
            float m = Mathf.Sqrt(tw.x * tw.x + tw.y * tw.y + tw.z * tw.z + tw.w * tw.w);
            if (m < 1e-6f)
            {
                return 0f;
            }
            float a = 2f * Mathf.Atan2(Vector3.Dot(new Vector3(tw.x, tw.y, tw.z), axis) / m, tw.w / m) * Mathf.Rad2Deg;
            return Mathf.Repeat(a + 180f, 360f) - 180f;
        }

        /// <summary>Düzenleme modu (önizleme/test): kökün altındaki yardımcı kemikleri o anki poza göre ayarlar.</summary>
        public static int ApplyTo(GameObject root)
        {
            if (root == null)
            {
                return 0;
            }
            ArmHelperBones c = root.GetComponentInChildren<ArmHelperBones>(true);
            if (c != null)
            {
                c.Apply();
                return c._sides.Count;
            }
            var tmp = new GameObject("ArmHelperBones_tmp") { hideFlags = HideFlags.HideAndDontSave };
            try
            {
                tmp.SetActive(false);
                ArmHelperBones h = tmp.AddComponent<ArmHelperBones>();
                h.BindUnder(root.transform);
                h.Apply();
                return h._sides.Count;
            }
            finally
            {
                Object.DestroyImmediate(tmp);
            }
        }

        private void Bind()
        {
            if (!_bound)
            {
                BindUnder(transform);
            }
        }

        private void BindUnder(Transform root)
        {
            _bound = true;
            _sides.Clear();
            Dictionary<Transform, Matrix4x4> bindWorld = BindWorld(root);
            foreach (string side in new[] { "Left", "Right" })
            {
                Transform arm = Find(root, side + "Arm");
                Transform armTwist = Find(root, side + "ArmTwist");
                Transform hand = Find(root, side + "Hand");
                Transform faTwist = Find(root, side + "ForeArmTwist");
                if (arm == null || hand == null || (armTwist == null && faTwist == null))
                {
                    continue;
                }
                var s = new Side { Arm = arm, ArmTwist = armTwist, Hand = hand, ForeArmTwist = faTwist };
                s.ArmTwistRest = armTwist != null ? RestLocal(armTwist, bindWorld) : Quaternion.identity;
                s.HandRest = RestLocal(hand, bindWorld);
                s.ForeArmTwistRest = faTwist != null ? RestLocal(faTwist, bindWorld) : Quaternion.identity;
                s.HandAxis = (s.HandRest * Vector3.up).normalized;
                _sides.Add(s);
            }
        }

        private static Transform Find(Transform root, string name)
        {
            string full = Prefix + name;
            foreach (Transform t in root.GetComponentsInChildren<Transform>(true))
            {
                if (t.name == full)
                {
                    return t;
                }
            }
            return null;
        }

        /// <summary>Kemik -> bağlama anındaki dünya matrisi (ortak SMR çerçevesinde; tüm SMR'ler aynı kökte).</summary>
        private static Dictionary<Transform, Matrix4x4> BindWorld(Transform root)
        {
            var map = new Dictionary<Transform, Matrix4x4>();
            foreach (SkinnedMeshRenderer smr in root.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                Mesh mesh = smr.sharedMesh;
                Transform[] bones = smr.bones;
                if (mesh == null || bones == null)
                {
                    continue;
                }
                Matrix4x4[] bp = mesh.bindposes;
                for (int i = 0; i < bones.Length && i < bp.Length; i++)
                {
                    if (bones[i] != null && !map.ContainsKey(bones[i]))
                    {
                        // bindpose = kemik^-1 · renderer; renderer'ı kök çerçevesine taşı (aynı çerçeve olsun)
                        map[bones[i]] = (smr.transform.localToWorldMatrix * bp[i].inverse);
                    }
                }
            }
            return map;
        }

        /// <summary>Kemiğin ebeveynine göre dinlenme dönüşü; bağlama pozu yoksa o anki yerel dönüş.</summary>
        private static Quaternion RestLocal(Transform t, Dictionary<Transform, Matrix4x4> bindWorld)
        {
            if (t.parent != null && bindWorld.TryGetValue(t, out Matrix4x4 w) && bindWorld.TryGetValue(t.parent, out Matrix4x4 pw))
            {
                Matrix4x4 m = pw.inverse * w; // ölçek (FBX birimleri) dönüşü bozmasın: eksenlerden
                return Quaternion.LookRotation(m.GetColumn(2), m.GetColumn(1));
            }
            return t.localRotation;
        }
    }
}
