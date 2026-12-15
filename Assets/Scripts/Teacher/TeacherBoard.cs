using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Faz 7: sınıftaki gerçek (3D) tahta. Öğretmenin sağında, hafif arkasında durur; kamera önden baktığı için
    /// ekranda solda görünür. Ölçüler öğretmen kökünün yerel uzayındadır (metre; +Z öğretmenin önü, +X sağı) ve
    /// Tools/blender/anim/clips_spec.py'deki BOARD / BOARD_POINT ile aynıdır: point_board klibinin sağ el IK hedefi
    /// bu noktaya göre pişirilmiştir (Blender (x, y, z) = Unity (-x, z, -y)).
    ///
    /// GazeController point_board sırasında gözleri <see cref="PointWorld"/>'e çevirir; TeacherFraming gösterilen
    /// noktayı kadraja katar. Sahnede tek tahta beklenir (<see cref="Active"/>).
    /// </summary>
    [ExecuteAlways]
    [DisallowMultipleComponent]
    public sealed class TeacherBoard : MonoBehaviour
    {
        /// <summary>Yazı yüzeyi (yeşil) sınırları: x (sol-sağ), y (yükseklik).</summary>
        public const float SurfaceX0 = 0.42f, SurfaceX1 = 1.75f, SurfaceY0 = 0.92f, SurfaceY1 = 1.82f;

        /// <summary>Yüzeyin düzlemi (öğretmenin biraz arkası).</summary>
        public const float SurfaceZ = -0.06f;

        public const float FrameWidth = 0.045f;
        public const float FrameDepth = 0.03f;

        /// <summary>point_board'da işaret edilen nokta (öğretmen kökünde).</summary>
        public static readonly Vector3 LocalPoint = new Vector3(0.74f, 1.46f, SurfaceZ);

        /// <summary>point_board klibinde bakışın tahtada olduğu bölüm (normalleştirilmiş süre; clips_spec POINT_BOARD_LOOK).</summary>
        public const float LookStart = 0.08f, LookEnd = 0.52f;

        /// <summary>
        /// Öğretmen masası (öğretmenin önünde). Modeller yalnız üst gövdedir (elbise/ceket ~0,81–0,83 m'de biter): masa
        /// kesiği her ekran oranında kameradan saklar. Arka kenar 0,5 m önde: kliplerin hiçbir karesinde el masaya
        /// girmez (Blender ölçümü: z &gt; 0,5'te en alçak el noktası 0,96 m).
        /// </summary>
        public const float DeskX0 = -0.72f, DeskX1 = 0.36f, DeskZ0 = 0.5f, DeskZ1 = 1.1f, DeskTop = 0.93f;

        public static readonly Color SurfaceColor = new Color(0.13f, 0.3f, 0.22f, 1f);
        public static readonly Color FrameColor = new Color(0.45f, 0.32f, 0.2f, 1f);

        private static TeacherBoard _active;
        private static float _lastSearch = -10f;

        [Tooltip("Ölçülerin göreli olduğu öğretmen kökü. Boşsa bu nesnenin kendisi (öğretmen kökü ile aynı yerde durur).")]
        [SerializeField] private Transform teacherRoot;

        /// <summary>Sahnedeki tahta (yoksa null). Düzenleme modunda da çalışır.</summary>
        public static TeacherBoard Active
        {
            get
            {
                // tahta yoksa her karede sahne taranmasın: en çok saniyede bir
                if (_active == null && (!Application.isPlaying || Time.unscaledTime - _lastSearch > 1f))
                {
                    _lastSearch = Time.unscaledTime;
                    _active = FindFirstObjectByType<TeacherBoard>();
                }
                return _active;
            }
        }

        public Transform TeacherRoot
        {
            get => teacherRoot;
            set => teacherRoot = value;
        }

        private Transform Frame => teacherRoot != null ? teacherRoot : transform;

        /// <summary>İşaret edilen noktanın dünya konumu.</summary>
        public Vector3 PointWorld => Frame.TransformPoint(LocalPoint);

        /// <summary>Yüzey ortasının dünya konumu.</summary>
        public Vector3 CenterWorld =>
            Frame.TransformPoint(new Vector3(0.5f * (SurfaceX0 + SurfaceX1), 0.5f * (SurfaceY0 + SurfaceY1), SurfaceZ));

        private void OnEnable()
        {
            _active = this;
        }

        private void OnDisable()
        {
            if (_active == this)
            {
                _active = null;
            }
        }

        /// <summary>
        /// Sınıfı kurar: tahta (yeşil yüzey, kahverengi çerçeve, tebeşirlik, iki ayak), zemin ve arka duvar.
        /// Çarpıştırıcı eklenmez. Malzemeler dışarıdan verilir (düzenleyici URP Lit varlıklarını kullanır).
        /// Döndürülen kök <paramref name="parent"/> altında, öğretmen kökü ile aynı yerdedir.
        /// </summary>
        public static TeacherBoard Build(Transform parent, Material surface, Material frame, Material floor, Material wall,
            Material desk = null)
        {
            var root = new GameObject("Classroom");
            if (parent != null)
            {
                root.transform.SetParent(parent, false);
            }

            var boardGo = new GameObject("Board");
            boardGo.transform.SetParent(root.transform, false);
            TeacherBoard board = boardGo.AddComponent<TeacherBoard>();
            board.teacherRoot = root.transform;

            float w = SurfaceX1 - SurfaceX0;
            float h = SurfaceY1 - SurfaceY0;
            float cx = 0.5f * (SurfaceX0 + SurfaceX1);
            float cy = 0.5f * (SurfaceY0 + SurfaceY1);
            const float thick = 0.02f;
            // yüzey: ön yüzü SurfaceZ'de
            Box(boardGo.transform, "Surface", new Vector3(cx, cy, SurfaceZ - 0.5f * thick), new Vector3(w, h, thick), surface);
            // çerçeve: yüzeyin önüne FrameDepth kadar taşar
            float fz = SurfaceZ - thick + 0.5f * (FrameDepth + thick);
            float fd = FrameDepth + thick;
            float fw = FrameWidth;
            Box(boardGo.transform, "Frame Top", new Vector3(cx, SurfaceY1 + 0.5f * fw, fz), new Vector3(w + 2f * fw, fw, fd), frame);
            Box(boardGo.transform, "Frame Bottom", new Vector3(cx, SurfaceY0 - 0.5f * fw, fz), new Vector3(w + 2f * fw, fw, fd), frame);
            Box(boardGo.transform, "Frame Left", new Vector3(SurfaceX0 - 0.5f * fw, cy, fz), new Vector3(fw, h, fd), frame);
            Box(boardGo.transform, "Frame Right", new Vector3(SurfaceX1 + 0.5f * fw, cy, fz), new Vector3(fw, h, fd), frame);
            // tebeşirlik
            Box(boardGo.transform, "Chalk Tray", new Vector3(cx, SurfaceY0 - fw - 0.012f, SurfaceZ + 0.03f),
                new Vector3(w * 0.9f, 0.024f, 0.07f), frame);
            // ayaklar (tahta zemine oturur)
            float legH = SurfaceY0 - fw;
            foreach (float x in new[] { SurfaceX0 + 0.13f, SurfaceX1 - 0.13f })
            {
                Box(boardGo.transform, "Leg", new Vector3(x, 0.5f * legH, SurfaceZ - thick - 0.02f), new Vector3(0.045f, legH, 0.04f), frame);
                Box(boardGo.transform, "Foot", new Vector3(x, 0.015f, SurfaceZ - thick - 0.02f), new Vector3(0.06f, 0.03f, 0.45f), frame);
            }

            // öğretmen masası: üst tabla, ön (etek) panosu, iki yan
            Material dm = desk != null ? desk : frame;
            var deskGo = new GameObject("Desk");
            deskGo.transform.SetParent(root.transform, false);
            float dw = DeskX1 - DeskX0, dd = DeskZ1 - DeskZ0, dcx = 0.5f * (DeskX0 + DeskX1), dcz = 0.5f * (DeskZ0 + DeskZ1);
            const float top = 0.035f, panel = 0.025f;
            Box(deskGo.transform, "Desk Top", new Vector3(dcx, DeskTop - 0.5f * top, dcz), new Vector3(dw, top, dd), dm);
            float ph = DeskTop - top - 0.06f;
            Box(deskGo.transform, "Desk Front", new Vector3(dcx, 0.06f + 0.5f * ph, DeskZ1 - 0.06f), new Vector3(dw - 0.04f, ph, panel), dm);
            foreach (float x in new[] { DeskX0 + 0.5f * panel + 0.01f, DeskX1 - 0.5f * panel - 0.01f })
            {
                Box(deskGo.transform, "Desk Side", new Vector3(x, 0.5f * (DeskTop - top), dcz), new Vector3(panel, DeskTop - top, dd - 0.04f), dm);
            }

            if (floor != null)
            {
                Box(root.transform, "Floor", new Vector3(0.6f, -0.01f, 0.5f), new Vector3(10f, 0.02f, 9f), floor);
            }
            if (wall != null)
            {
                Box(root.transform, "Wall", new Vector3(0.6f, 2.5f, -1.25f), new Vector3(10f, 5f, 0.05f), wall);
            }
            return board;
        }

        private static void Box(Transform parent, string name, Vector3 center, Vector3 size, Material mat)
        {
            GameObject go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = name;
            Collider c = go.GetComponent<Collider>();
            if (c != null)
            {
                DestroyImmediate(c);
            }
            go.transform.SetParent(parent, false);
            go.transform.localPosition = center;
            go.transform.localScale = size;
            var r = go.GetComponent<MeshRenderer>();
            if (mat != null)
            {
                r.sharedMaterial = mat;
            }
            r.shadowCastingMode = name == "Wall" || name == "Floor"
                ? UnityEngine.Rendering.ShadowCastingMode.Off
                : UnityEngine.Rendering.ShadowCastingMode.On;
            r.receiveShadows = true;
            r.lightProbeUsage = UnityEngine.Rendering.LightProbeUsage.Off;
            r.reflectionProbeUsage = UnityEngine.Rendering.ReflectionProbeUsage.Off;
        }
    }
}
