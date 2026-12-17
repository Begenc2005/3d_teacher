using System;
using System.Collections.Generic;
using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Faz 7: sınıftaki gerçek (3D) tahta. Öğretmenin sağında, arkasında (Faz 7c: 70 cm) durur; kamera önden baktığı için
    /// ekranda solda görünür. Ölçüler öğretmen kökünün yerel uzayındadır (metre; +Z öğretmenin önü, +X sağı) ve
    /// Tools/blender/anim/clips_spec.py'deki BOARD / BOARD_POINT ile aynıdır: point_board klibinin baş/gövde dönüşü ve
    /// hafif kol nişanı bu noktaya göre pişirilmiştir (Blender (x, y, z) = Unity (-x, z, -y)).
    ///
    /// GazeController point_board sırasında gözleri <see cref="PointWorld"/>'e çevirir; TeacherFraming gösterilen
    /// noktayı kadraja katar. Sahnede tek tahta beklenir (<see cref="Active"/>).
    /// </summary>
    [ExecuteAlways]
    [DisallowMultipleComponent]
    public sealed class TeacherBoard : MonoBehaviour
    {
        /// <summary>
        /// Yazı yüzeyi (yeşil) sınırları: x (sol-sağ), y (yükseklik). Faz 7a: iç kenar 0,42 → 0,22 m (öğretmenin omzunun
        /// arkasına uzanır): dinlenme kadrajında tahta ekranın ~%38'i. Gösterilen nokta (<see cref="LocalPoint"/>) aynı.
        /// </summary>
        public const float SurfaceX0 = 0.22f, SurfaceX1 = 1.75f, SurfaceY0 = 0.92f, SurfaceY1 = 1.82f;

        /// <summary>
        /// Yüzeyin düzlemi. Faz 7c: öğretmen tahtanın önünde durur, tahta öğretmen düzleminin 70 cm gerisinde:
        /// point_board doğal mocap sunma hareketidir (kol/el IK'sı yok), el hiçbir karede tahtaya yaklaşmaz.
        /// </summary>
        public const float SurfaceZ = -0.70f;

        public const float FrameWidth = 0.045f;
        public const float FrameDepth = 0.03f;

        /// <summary>point_board'da işaret edilen nokta (öğretmen kökünde).</summary>
        public static readonly Vector3 LocalPoint = new Vector3(0.95f, 1.40f, SurfaceZ);

        /// <summary>point_board klibinde bakışın tahtada olduğu bölüm (normalleştirilmiş süre; clips_spec POINT_BOARD_LOOK).</summary>
        public const float LookStart = 0.08f, LookEnd = 0.52f;

        /// <summary>
        /// Öğretmen masası (öğretmenin önünde). Modeller yalnız üst gövdedir (elbise/ceket ~0,81–0,83 m'de biter): masa
        /// kesiği her ekran oranında kameradan saklar. Arka kenar 0,5 m önde: kliplerin hiçbir karesinde el masaya
        /// girmez (Blender ölçümü: z &gt; 0,5'te en alçak el/parmak ucu noktası kadında 1,02, erkekte 0,98 m).
        /// Faz 7a: üst 0,95 m (kamera göz hizasından biraz yüksekte; kesik en az 1,3 cm altta), 0,5 m derin, tahta
        /// tarafına kadar geniş (görünümün altında zemin hiç görünmez); ince pahlı ahşap tabla + geride ön panel.
        /// </summary>
        public const float DeskX0 = -0.9f, DeskX1 = 1.25f, DeskZ0 = 0.5f, DeskZ1 = 1.0f, DeskTop = 0.95f;

        /// <summary>Masa tablası kalınlığı, kenar pahı ve ön panelin tabla kenarından geri çekilmesi (m).</summary>
        public const float DeskTopThickness = 0.035f, DeskChamfer = 0.008f, DeskPanelInset = 0.05f;

        /// <summary>Arka duvar düzlemi ve boyu (m).</summary>
        public const float WallZ = -1.25f, WallHeight = 3.4f, WallX0 = -4.4f, WallX1 = 5.6f;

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
            Material desk = null, Material deskPanel = null)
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

            // öğretmen masası: ince pahlı ahşap tabla, geride ön panel (tablanın gölgesi panelde ince bir çizgi), iki yan
            Material dm = desk != null ? desk : frame;
            Material pm = deskPanel != null ? deskPanel : dm;
            var deskGo = new GameObject("Desk");
            deskGo.transform.SetParent(root.transform, false);
            float dw = DeskX1 - DeskX0, dd = DeskZ1 - DeskZ0, dcx = 0.5f * (DeskX0 + DeskX1), dcz = 0.5f * (DeskZ0 + DeskZ1);
            Slab(deskGo.transform, "Desk Top", new Vector3(dcx, DeskTop - 0.5f * DeskTopThickness, dcz),
                new Vector3(dw, DeskTopThickness, dd), DeskChamfer, dm, 1.2f);
            const float panel = 0.02f;
            float ph = DeskTop - DeskTopThickness;
            Slab(deskGo.transform, "Desk Front", new Vector3(dcx, 0.5f * ph, DeskZ1 - DeskPanelInset - 0.5f * panel),
                new Vector3(dw - 0.06f, ph, panel), 0.004f, pm, 1.2f);
            foreach (float x in new[] { DeskX0 + 0.03f + 0.5f * panel, DeskX1 - 0.03f - 0.5f * panel })
            {
                Slab(deskGo.transform, "Desk Side", new Vector3(x, 0.5f * ph, dcz - 0.5f * DeskPanelInset),
                    new Vector3(panel, ph, dd - DeskPanelInset - 0.04f), 0.004f, pm, 1.2f);
            }

            if (floor != null)
            {
                Box(root.transform, "Floor", new Vector3(0.6f, -0.01f, 0.5f), new Vector3(10f, 0.02f, 9f), floor);
            }
            if (wall != null)
            {
                // düz dörtgen: UV duvarın tamamı (gradyan dokusu yükseklikle ve yatayda öğretmenin arkasında hafifçe değişir)
                Quad(root.transform, "Wall", WallX0, WallX1, 0f, WallHeight, WallZ, wall);
            }
            return board;
        }

        /// <summary>
        /// Üst dört kenarı pahlı kutu (düz gölgeli; her yüz ayrı köşeler). UV metre / <paramref name="tile"/>: tabla ve
        /// ön yüzde x boyunca (ahşap damarı uzun kenar boyunca akar).
        /// </summary>
        private static void Slab(Transform parent, string name, Vector3 center, Vector3 size, float chamfer, Material mat, float tile)
        {
            float hx = 0.5f * size.x, hy = 0.5f * size.y, hz = 0.5f * size.z;
            float c = Mathf.Min(chamfer, 0.45f * Mathf.Min(size.x, Mathf.Min(size.y, size.z)));
            var v = new List<Vector3>();
            var n = new List<Vector3>();
            var uv = new List<Vector2>();
            var tri = new List<int>();

            void Face(Vector3 a, Vector3 b, Vector3 cc, Vector3 d, Func<Vector3, Vector2> map)
            {
                // dış normal = Cross(b - a, d - a)
                Vector3 nn = Vector3.Cross(b - a, d - a).normalized;
                int k = v.Count;
                foreach (Vector3 p in new[] { a, b, cc, d })
                {
                    v.Add(p);
                    n.Add(nn);
                    uv.Add(map(p + center) / tile);
                }
                tri.AddRange(new[] { k, k + 1, k + 2, k, k + 2, k + 3 }); // Unity: Cross(v1-v0, v2-v0) öne bakar
            }

            Vector2 Xz(Vector3 p) => new Vector2(p.x, p.z);
            Vector2 Xy(Vector3 p) => new Vector2(p.x, p.y);
            Vector2 Zy(Vector3 p) => new Vector2(p.z, p.y);
            float yc = hy - c;
            // üst (iç), dört pah, dört yan, alt
            Face(new Vector3(-hx + c, hy, -hz + c), new Vector3(-hx + c, hy, hz - c), new Vector3(hx - c, hy, hz - c), new Vector3(hx - c, hy, -hz + c), Xz);
            Face(new Vector3(-hx + c, hy, hz - c), new Vector3(-hx, yc, hz), new Vector3(hx, yc, hz), new Vector3(hx - c, hy, hz - c), Xy);       // ön pah
            Face(new Vector3(hx - c, hy, -hz + c), new Vector3(hx, yc, -hz), new Vector3(-hx, yc, -hz), new Vector3(-hx + c, hy, -hz + c), Xy);   // arka pah
            Face(new Vector3(hx - c, hy, hz - c), new Vector3(hx, yc, hz), new Vector3(hx, yc, -hz), new Vector3(hx - c, hy, -hz + c), Zy);       // +x pah
            Face(new Vector3(-hx + c, hy, -hz + c), new Vector3(-hx, yc, -hz), new Vector3(-hx, yc, hz), new Vector3(-hx + c, hy, hz - c), Zy);   // -x pah
            Face(new Vector3(-hx, yc, hz), new Vector3(-hx, -hy, hz), new Vector3(hx, -hy, hz), new Vector3(hx, yc, hz), Xy);                     // ön
            Face(new Vector3(hx, yc, -hz), new Vector3(hx, -hy, -hz), new Vector3(-hx, -hy, -hz), new Vector3(-hx, yc, -hz), Xy);                 // arka
            Face(new Vector3(hx, yc, hz), new Vector3(hx, -hy, hz), new Vector3(hx, -hy, -hz), new Vector3(hx, yc, -hz), Zy);                     // +x
            Face(new Vector3(-hx, yc, -hz), new Vector3(-hx, -hy, -hz), new Vector3(-hx, -hy, hz), new Vector3(-hx, yc, hz), Zy);                 // -x
            Face(new Vector3(-hx, -hy, hz), new Vector3(-hx, -hy, -hz), new Vector3(hx, -hy, -hz), new Vector3(hx, -hy, hz), Xz);                 // alt

            var mesh = new Mesh { name = name };
            mesh.SetVertices(v);
            mesh.SetNormals(n);
            mesh.SetUVs(0, uv);
            mesh.SetTriangles(tri, 0);
            mesh.RecalculateBounds();
            mesh.RecalculateTangents();
            MeshObject(parent, name, center, mesh, mat, true);
        }

        /// <summary>+Z'ye (kameraya) bakan dörtgen; UV 0..1 dörtgenin tamamı.</summary>
        private static void Quad(Transform parent, string name, float x0, float x1, float y0, float y1, float z, Material mat)
        {
            var mesh = new Mesh { name = name };
            mesh.SetVertices(new List<Vector3> { new Vector3(x0, y0, 0f), new Vector3(x0, y1, 0f), new Vector3(x1, y1, 0f), new Vector3(x1, y0, 0f) });
            mesh.SetNormals(new List<Vector3> { Vector3.forward, Vector3.forward, Vector3.forward, Vector3.forward });
            // kamera -Z'ye bakar: ekranda sol = +x; doku ekranda ayna olmasın diye u, x arttıkça azalır
            mesh.SetUVs(0, new List<Vector2> { new Vector2(1f, 0f), new Vector2(1f, 1f), new Vector2(0f, 1f), new Vector2(0f, 0f) });
            mesh.SetTriangles(new[] { 0, 2, 1, 0, 3, 2 }, 0);
            mesh.RecalculateBounds();
            mesh.RecalculateTangents();
            MeshObject(parent, name, new Vector3(0f, 0f, z), mesh, mat, false);
        }

        private static void MeshObject(Transform parent, string name, Vector3 position, Mesh mesh, Material mat, bool castShadows)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.localPosition = position;
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var r = go.AddComponent<MeshRenderer>();
            if (mat != null)
            {
                r.sharedMaterial = mat;
            }
            r.shadowCastingMode = castShadows ? UnityEngine.Rendering.ShadowCastingMode.On : UnityEngine.Rendering.ShadowCastingMode.Off;
            r.receiveShadows = true;
            r.lightProbeUsage = UnityEngine.Rendering.LightProbeUsage.Off;
            r.reflectionProbeUsage = UnityEngine.Rendering.ReflectionProbeUsage.Off;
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
