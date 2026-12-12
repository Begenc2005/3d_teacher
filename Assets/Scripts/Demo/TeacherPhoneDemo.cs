using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;

namespace UmmanMekdep.Teacher.Demo
{
    /// <summary>
    /// Telefon demosu (APK'da açılan TeacherDemo sahnesi): kılavuz bölüm 7'deki dikey kadraj — öğretmen sağ üstteki
    /// ~1:1,85 pencerede, solunda boş tahta alanı — ve altta basit düğmeler:
    ///  - Erkek / Kadın öğretmen, LOD0 / LOD1 (öğretmen yeniden kurulur: TeacherRigBuilder),
    ///  - "Örnek cümle": StreamingAssets/TeacherPackets'teki Türkmence + Rusça test paketlerini ses + vizem + jest +
    ///    bakış ile art arda oynatır (TeacherPacketPlayer.LoadAndPlayFile),
    ///  - 12 jestin her biri için düğme (GestureController.Preview),
    ///  - kare hızı hedefi 30/60; köşede FPS sayacı (kılavuz bölüm 8: ucuz telefonda LOD1 + arayüz, sabit 30 FPS).
    /// Arayüz kodla kurulur (uGUI, eski Input Manager); sahnede yalnızca bu bileşen ve referanslar vardır.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class TeacherPhoneDemo : MonoBehaviour
    {
        [Header("Modeller (Umman Mekdep > Proje Kurulumu atar)")]
        public GameObject maleLod0;
        public GameObject maleLod1;
        public GameObject femaleLod0;
        public GameObject femaleLod1;
        public RuntimeAnimatorController controller;

        [Tooltip("Kadın öğretmen: aynı jestler, kadın iskeletiyle dışa aktarılmış klipler (override controller). Boşsa controller.")]
        public RuntimeAnimatorController femaleController;

        [Header("Sahne")]
        [Tooltip("Öğretmen kamerası (TeacherFraming). Boşsa Camera.main.")]
        public Camera teacherCamera;

        [Tooltip("Sahnedeki başlangıç öğretmeni (erkek, LOD0). Boşsa 'Teacher' adlı kök.")]
        public GameObject initialTeacher;

        [Header("Kadraj (kılavuz bölüm 7)")]
        [Range(0.3f, 0.8f)] public float windowWidth = 0.54f;
        public float windowAspect = 1.85f; // yükseklik / genişlik
        [Range(0.3f, 0.8f)] public float maxWindowHeight = 0.58f;

        [Header("Örnek cümleler (StreamingAssets'e göre)")]
        public string[] samplePackets = { "TeacherPackets/salam_tk.json", "TeacherPackets/privet_ru.json" };
        public string[] sampleTexts = { "Salam! Geliň, bilelikde çözeliň.", "Привет! Давай решим вместе." };

        public enum Gender
        {
            Male,
            Female,
        }

        public Gender CurrentGender { get; private set; } = Gender.Male;
        public int CurrentLod { get; private set; }
        public GameObject CurrentTeacher { get; private set; }
        public int TargetFrameRate { get; private set; } = 60;

        private Camera _background;
        private Rect _lastSafe;
        private Vector2Int _lastScreen;
        private RectTransform _board;
        private RectTransform _controls;
        private RectTransform _fpsBox;
        private Text _status;
        private Text _fps;
        private readonly Dictionary<string, Button> _buttons = new Dictionary<string, Button>();
        private Coroutine _samples;
        private Font _font;

        // FPS ölçümü
        private int _frames;
        private float _elapsed;
        private float _worst;

        private static readonly Color ButtonColor = new Color(0.22f, 0.27f, 0.36f, 0.95f);
        private static readonly Color SelectedColor = new Color(0.16f, 0.5f, 0.85f, 1f);
        private static readonly Color AccentColor = new Color(0.12f, 0.55f, 0.35f, 1f);

        private void Awake()
        {
            // Sahnedeki eski demo (6 sn'de bir uğultu paketi) telefon demosunda çalışmasın
            foreach (TeacherDemo d in FindObjectsByType<TeacherDemo>(FindObjectsSortMode.None))
            {
                d.enabled = false;
            }
            if (teacherCamera == null)
            {
                teacherCamera = Camera.main;
            }
            if (initialTeacher == null)
            {
                initialTeacher = GameObject.Find("Teacher");
            }
            CurrentTeacher = initialTeacher;
        }

        private void Start()
        {
            QualitySettings.vSyncCount = 0;
            Application.targetFrameRate = TargetFrameRate;
            Screen.sleepTimeout = SleepTimeout.NeverSleep;
            Screen.orientation = ScreenOrientation.Portrait;

            CreateBackgroundCamera();
            BuildUi();
            Layout(true);
            RefreshSelection();
        }

        private void Update()
        {
            Layout(false);
            MeasureFps();
        }

        // ------------------------------------------------------------------ öğretmen

        public GameObject ModelFor(Gender g, int lod)
        {
            if (g == Gender.Male)
            {
                return lod == 0 ? maleLod0 : maleLod1;
            }
            return lod == 0 ? femaleLod0 : femaleLod1;
        }

        /// <summary>Öğretmeni (cinsiyet, LOD) değiştirir: eski kök yok edilir, yenisi kurulur.</summary>
        public void Select(Gender g, int lod)
        {
            if (g == CurrentGender && lod == CurrentLod && CurrentTeacher != null)
            {
                return;
            }
            GameObject prefab = ModelFor(g, lod);
            if (prefab == null)
            {
                SetStatus("Model atanmamış: " + g + " LOD" + lod);
                return;
            }
            StopSamples();
            Vector3 pos = CurrentTeacher != null ? CurrentTeacher.transform.position : Vector3.zero;
            Quaternion rot = CurrentTeacher != null ? CurrentTeacher.transform.rotation : Quaternion.identity;
            if (CurrentTeacher != null)
            {
                Destroy(CurrentTeacher);
            }
            RuntimeAnimatorController rac = g == Gender.Female && femaleController != null ? femaleController : controller;
            CurrentTeacher = TeacherRigBuilder.Build(prefab, rac, null, "Teacher");
            CurrentTeacher.transform.SetPositionAndRotation(pos, rot);
            CurrentGender = g;
            CurrentLod = lod;
            var framing = teacherCamera != null ? teacherCamera.GetComponent<TeacherFraming>() : null;
            if (framing != null)
            {
                framing.Teacher = CurrentTeacher.transform;
            }
            RefreshSelection();
        }

        private T Find<T>() where T : Component =>
            CurrentTeacher != null ? CurrentTeacher.GetComponentInChildren<T>() : null;

        public void PlayGesture(string clip)
        {
            StopSamples();
            var gestures = Find<GestureController>();
            bool ok = gestures != null && gestures.Preview(clip);
            SetStatus(ok ? "Jest: " + clip : "Jest oynatılamadı: " + clip);
        }

        public void PlaySamples()
        {
            StopSamples();
            _samples = StartCoroutine(SamplesRoutine());
        }

        private void StopSamples()
        {
            if (_samples != null)
            {
                StopCoroutine(_samples);
                _samples = null;
            }
            var player = Find<TeacherPacketPlayer>();
            if (player != null)
            {
                player.Stop();
            }
        }

        private IEnumerator SamplesRoutine()
        {
            for (int i = 0; i < samplePackets.Length; i++)
            {
                var player = Find<TeacherPacketPlayer>();
                if (player == null)
                {
                    SetStatus("Öğretmen yok.");
                    yield break;
                }
                string text = i < sampleTexts.Length ? sampleTexts[i] : samplePackets[i];
                SetStatus("Yükleniyor: " + text);
                bool? started = null;
                player.LoadAndPlayFile(samplePackets[i], ok => started = ok);
                while (started == null)
                {
                    yield return null;
                }
                if (started == false)
                {
                    SetStatus("Paket/ses yüklenemedi: " + samplePackets[i]);
                    yield break;
                }
                SetStatus("Oynatılıyor: " + text);
                yield return null;
                while (player != null && player.IsPlaying)
                {
                    yield return null;
                }
                yield return new WaitForSeconds(0.6f);
            }
            SetStatus("Örnek cümleler bitti.");
            _samples = null;
        }

        // ------------------------------------------------------------------ kadraj

        private void CreateBackgroundCamera()
        {
            if (teacherCamera == null)
            {
                return;
            }
            var go = new GameObject("Background Camera");
            _background = go.AddComponent<Camera>();
            _background.clearFlags = CameraClearFlags.SolidColor;
            _background.backgroundColor = new Color(0.93f, 0.93f, 0.92f);
            _background.cullingMask = 0;
            _background.depth = teacherCamera.depth - 10f;
            _background.useOcclusionCulling = false;
            UniversalAdditionalCameraData data = _background.GetUniversalAdditionalCameraData();
            if (data != null)
            {
                data.renderPostProcessing = false;
                data.renderShadows = false;
            }
        }

        /// <summary>Güvenli alan içinde öğretmen penceresi (sağ üst), tahta (sol üst) ve düğmeler (alt).</summary>
        public static void ComputeLayout(Rect safe, float widthFraction, float aspect, float maxHeightFraction,
            out Rect window, out Rect board, out Rect controls)
        {
            float margin = Mathf.Round(safe.width * 0.02f);
            float w = safe.width * widthFraction;
            float h = w * aspect;
            if (h > safe.height * maxHeightFraction)
            {
                h = safe.height * maxHeightFraction;
                w = h / aspect;
            }
            window = new Rect(safe.xMax - w, safe.yMax - h, w, h);
            board = new Rect(safe.x + margin, window.y + margin, window.x - safe.x - 2f * margin, h - 2f * margin);
            controls = new Rect(safe.x + margin, safe.y + margin, safe.width - 2f * margin, window.y - safe.y - 2f * margin);
        }

        /// <summary>Son düzende öğretmen penceresi (piksel, sol alt köken).</summary>
        public Rect WindowRect { get; private set; }

        private void Layout(bool force)
        {
            Rect safe = Screen.safeArea;
            var screen = new Vector2Int(Screen.width, Screen.height);
            if (!force && safe == _lastSafe && screen == _lastScreen)
            {
                return;
            }
            _lastSafe = safe;
            _lastScreen = screen;
            LayoutFor(safe, screen, true);
        }

        private void LayoutFor(Rect safe, Vector2Int screen, bool applyCamera)
        {
            ComputeLayout(safe, windowWidth, windowAspect, maxWindowHeight, out Rect window, out Rect board, out Rect controls);
            WindowRect = window;
            if (applyCamera && teacherCamera != null)
            {
                teacherCamera.rect = new Rect(window.x / screen.x, window.y / screen.y, window.width / screen.x, window.height / screen.y);
                teacherCamera.ResetAspect();
            }
            Place(_board, board, screen);
            Place(_controls, controls, screen);
            if (_fpsBox != null)
            {
                float m = Mathf.Round(safe.width * 0.02f);
                Place(_fpsBox, new Rect(board.x + m, board.yMax - m - board.height * 0.16f, board.width - 2f * m, board.height * 0.16f), screen);
            }
        }

        private static void Place(RectTransform rt, Rect px, Vector2Int screen)
        {
            if (rt == null)
            {
                return;
            }
            rt.anchorMin = new Vector2(px.xMin / screen.x, px.yMin / screen.y);
            rt.anchorMax = new Vector2(px.xMax / screen.x, px.yMax / screen.y);
            rt.offsetMin = Vector2.zero;
            rt.offsetMax = Vector2.zero;
        }

        // ------------------------------------------------------------------ arayüz

        /// <summary>
        /// Düzenleme modunda (CI ekran görüntüsü) arayüzü telefondakiyle aynı kurar; yalnızca tuval verilen
        /// kameraya çizilir (Screen Space - Camera, UI katmanı) ve düzen verilen ekran/güvenli alana göre yapılır.
        /// Öğretmen kamerasına dokunulmaz; pencere yeri <see cref="WindowRect"/>. Tuvalin kökünü döndürür.
        /// </summary>
        public GameObject BuildPreview(Camera uiCamera, Vector2Int screen, Rect safe)
        {
            if (CurrentTeacher == null)
            {
                CurrentTeacher = initialTeacher != null ? initialTeacher : GameObject.Find("Teacher");
            }
            BuildUi();
            _canvas.renderMode = RenderMode.ScreenSpaceCamera;
            _canvas.worldCamera = uiCamera;
            _canvas.planeDistance = 1f;
            var scaler = _canvas.GetComponent<CanvasScaler>();
            scaler.enabled = false; // düzenleme modunda Update yok: ölçek elle
            _canvas.scaleFactor = ScaleFactor(screen, scaler.referenceResolution, scaler.matchWidthOrHeight);
            foreach (Transform t in _canvas.GetComponentsInChildren<Transform>(true))
            {
                t.gameObject.layer = 5; // UI
            }
            LayoutFor(safe, screen, false);
            RefreshSelection();
            if (_fps != null)
            {
                _fps.text = "FPS (telefonda ölçülür)";
            }
            return _canvas.gameObject;
        }

        /// <summary>Düğmelerin kimlikleri (cinsiyet, LOD, FPS hedefi, örnek cümle, "g:&lt;jest&gt;").</summary>
        public IReadOnlyCollection<string> ButtonIds => _buttons.Keys;

        /// <summary>CanvasScaler "Scale With Screen Size" ölçeği (genişlik/yükseklik eşleme).</summary>
        public static float ScaleFactor(Vector2Int screen, Vector2 reference, float match)
        {
            float logW = Mathf.Log(screen.x / reference.x, 2f);
            float logH = Mathf.Log(screen.y / reference.y, 2f);
            return Mathf.Pow(2f, Mathf.Lerp(logW, logH, match));
        }

        private Canvas _canvas;

        private void BuildUi()
        {
            _font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");

            if (FindFirstObjectByType<EventSystem>() == null)
            {
                new GameObject("EventSystem", typeof(EventSystem), typeof(StandaloneInputModule));
            }

            var canvasGo = new GameObject("Demo UI", typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            var canvas = canvasGo.GetComponent<Canvas>();
            _canvas = canvas;
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.sortingOrder = 10;
            var scaler = canvasGo.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1080f, 1920f);
            scaler.matchWidthOrHeight = 0.5f;

            // Tahta: koyu yeşil, ahşap çerçeve, boş
            _board = Panel(canvasGo.transform, "Board", new Color(0.45f, 0.32f, 0.2f, 1f));
            RectTransform inner = Panel(_board, "Surface", new Color(0.13f, 0.3f, 0.22f, 1f));
            Stretch(inner, 10f);
            Text boardLabel = Label(inner, "Tahta", 30, new Color(1f, 1f, 1f, 0.35f), TextAnchor.LowerRight);
            Stretch(boardLabel.rectTransform, 16f);

            // FPS kutusu tahtanın sol üstünde
            _fpsBox = Panel(canvasGo.transform, "FPS", new Color(0f, 0f, 0f, 0.55f));
            _fps = Label(_fpsBox, "FPS", 26, Color.white, TextAnchor.MiddleLeft);
            Stretch(_fps.rectTransform, 8f);
            _fps.horizontalOverflow = HorizontalWrapMode.Wrap;

            // Düğmeler
            _controls = Panel(canvasGo.transform, "Controls", new Color(1f, 1f, 1f, 0f));
            var v = _controls.gameObject.AddComponent<VerticalLayoutGroup>();
            v.spacing = 10f;
            v.childControlWidth = true;
            v.childControlHeight = true;
            v.childForceExpandWidth = true;
            v.childForceExpandHeight = true;

            Transform row = Row(_controls);
            AddButton(row, "male", "Erkek öğretmen", () => Select(Gender.Male, CurrentLod));
            AddButton(row, "female", "Kadın öğretmen", () => Select(Gender.Female, CurrentLod));

            row = Row(_controls);
            AddButton(row, "lod0", "LOD0", () => Select(CurrentGender, 0));
            AddButton(row, "lod1", "LOD1 (ucuz)", () => Select(CurrentGender, 1));
            AddButton(row, "fps", "Hedef 60 FPS", ToggleTargetFps);

            row = Row(_controls);
            Button sample = AddButton(row, "sample", "Örnek cümle (TK + RU)", PlaySamples);
            sample.GetComponent<Image>().color = AccentColor;

            string[] clips = TeacherNames.AllClips;
            for (int i = 0; i < clips.Length; i += 3)
            {
                row = Row(_controls);
                for (int k = i; k < Mathf.Min(i + 3, clips.Length); k++)
                {
                    string clip = clips[k];
                    AddButton(row, "g:" + clip, clip, () => PlayGesture(clip), 26);
                }
            }

            RectTransform statusBox = Panel(_controls, "Status", new Color(0f, 0f, 0f, 0.06f));
            _status = Label(statusBox, "", 26, new Color(0.1f, 0.1f, 0.12f), TextAnchor.MiddleCenter);
            Stretch(_status.rectTransform, 6f);
            _status.horizontalOverflow = HorizontalWrapMode.Wrap;
        }

        private void ToggleTargetFps()
        {
            TargetFrameRate = TargetFrameRate == 60 ? 30 : 60;
            Application.targetFrameRate = TargetFrameRate;
            RefreshSelection();
        }

        private void RefreshSelection()
        {
            Highlight("male", CurrentGender == Gender.Male);
            Highlight("female", CurrentGender == Gender.Female);
            Highlight("lod0", CurrentLod == 0);
            Highlight("lod1", CurrentLod == 1);
            if (_buttons.TryGetValue("fps", out Button b))
            {
                b.GetComponentInChildren<Text>().text = "Hedef " + TargetFrameRate + " FPS";
            }
            SetStatus((CurrentGender == Gender.Male ? "Erkek" : "Kadın") + " öğretmen · LOD" + CurrentLod + " · " +
                      TeacherRigBuilder.TriangleCount(CurrentTeacher).ToString("N0") + " üçgen");
        }

        private void Highlight(string id, bool on)
        {
            if (_buttons.TryGetValue(id, out Button b))
            {
                b.GetComponent<Image>().color = on ? SelectedColor : ButtonColor;
            }
        }

        private void SetStatus(string text)
        {
            if (_status != null)
            {
                _status.text = text;
            }
        }

        private RectTransform Panel(Transform parent, string name, Color color)
        {
            var go = new GameObject(name, typeof(RectTransform), typeof(Image));
            go.transform.SetParent(parent, false);
            var img = go.GetComponent<Image>();
            img.color = color;
            img.raycastTarget = color.a > 0f && name != "Board" && name != "Surface" && name != "FPS";
            return (RectTransform)go.transform;
        }

        private static void Stretch(RectTransform rt, float inset)
        {
            rt.anchorMin = Vector2.zero;
            rt.anchorMax = Vector2.one;
            rt.offsetMin = new Vector2(inset, inset);
            rt.offsetMax = new Vector2(-inset, -inset);
        }

        private Text Label(Transform parent, string text, int size, Color color, TextAnchor anchor)
        {
            var go = new GameObject("Text", typeof(RectTransform), typeof(Text));
            go.transform.SetParent(parent, false);
            var t = go.GetComponent<Text>();
            t.font = _font;
            t.text = text;
            t.fontSize = size;
            t.color = color;
            t.alignment = anchor;
            t.raycastTarget = false;
            t.resizeTextForBestFit = true;
            t.resizeTextMinSize = 12;
            t.resizeTextMaxSize = size;
            return t;
        }

        private Transform Row(Transform parent)
        {
            var go = new GameObject("Row", typeof(RectTransform), typeof(HorizontalLayoutGroup));
            go.transform.SetParent(parent, false);
            var h = go.GetComponent<HorizontalLayoutGroup>();
            h.spacing = 10f;
            h.childControlWidth = true;
            h.childControlHeight = true;
            h.childForceExpandWidth = true;
            h.childForceExpandHeight = true;
            return go.transform;
        }

        private Button AddButton(Transform row, string id, string text, UnityEngine.Events.UnityAction onClick, int size = 30)
        {
            RectTransform rt = Panel(row, "Button " + id, ButtonColor);
            rt.GetComponent<Image>().raycastTarget = true;
            var b = rt.gameObject.AddComponent<Button>();
            ColorBlock cb = b.colors;
            cb.highlightedColor = new Color(0.9f, 0.9f, 0.9f);
            cb.pressedColor = new Color(0.7f, 0.7f, 0.7f);
            b.colors = cb;
            b.onClick.AddListener(onClick);
            Text t = Label(rt, text, size, Color.white, TextAnchor.MiddleCenter);
            Stretch(t.rectTransform, 6f);
            _buttons[id] = b;
            return b;
        }

        // ------------------------------------------------------------------ FPS

        private void MeasureFps()
        {
            float dt = Time.unscaledDeltaTime;
            _frames++;
            _elapsed += dt;
            _worst = Mathf.Max(_worst, dt);
            if (_elapsed < 0.5f)
            {
                return;
            }
            float fps = _frames / _elapsed;
            if (_fps != null)
            {
                bool ok = fps >= Mathf.Min(29f, TargetFrameRate - 1f);
                _fps.color = ok ? new Color(0.6f, 1f, 0.6f) : new Color(1f, 0.55f, 0.5f);
                _fps.text = $"FPS {fps:0.0}  ·  en uzun kare {_worst * 1000f:0} ms\nhedef {TargetFrameRate}  ·  LOD{CurrentLod}";
            }
            _frames = 0;
            _elapsed = 0f;
            _worst = 0f;
        }
    }
}
