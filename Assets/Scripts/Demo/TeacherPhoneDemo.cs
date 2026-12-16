using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;

namespace UmmanMekdep.Teacher.Demo
{
    /// <summary>
    /// Telefon demosu (APK'da açılan TeacherDemo sahnesi). Faz 7: öğretmen görünümü ekranın tam genişliğini kullanır
    /// (güvenli alanın üstünden düğme panelinin üstüne kadar); tahta artık arayüz paneli değil, sahnede öğretmenin
    /// yanında duran gerçek 3D tahtadır (TeacherBoard, ekranda solda). FPS bilgisi görünümün sol üst köşesinde ayrı
    /// küçük bir tuvalde. Bütün metinler <see cref="UiStrings"/> tablosundan (varsayılan İngilizce). Altta düğmeler:
    ///  - Male / Female teacher, LOD0 / LOD1 (light) (öğretmen yeniden kurulur: TeacherRigBuilder),
    ///  - "Sample sentence (TK + RU)": StreamingAssets/TeacherPackets'teki Türkmence + Rusça test paketlerini ses + vizem + jest +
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

        [Header("Sahne")]
        [Tooltip("Öğretmen kamerası (TeacherFraming). Boşsa Camera.main.")]
        public Camera teacherCamera;

        [Tooltip("Sahnedeki başlangıç öğretmeni (erkek, LOD0). Boşsa 'Teacher' adlı kök.")]
        public GameObject initialTeacher;

        [Header("Kare hızı (Faz 7)")]
        [Tooltip("Düşük uç cihazda (az bellek/çekirdek) 30 FPS ile başla.")]
        public bool autoLowEnd = true;

        /// <summary>
        /// Faz 7b: açılışta kademeli ısıtılan varyantlar (TeacherShaderVariants: yalnız kullanılan malzemeler). Boşsa
        /// ısınma atlanır. Shader.WarmupAllShaders() KULLANILMAZ: mobilde URP'nin bütün varyantlarını ana iş
        /// parçacığında derleyip açılışı kilitliyordu.
        /// </summary>
        public ShaderVariantCollection shaderVariants;

        /// <summary>Isınmanın en uzun süresi (sn); her adımdan sonra kare verilir.</summary>
        public float warmupBudget = 1f;

        /// <summary>Kare başına ısıtılan varyant sayısı.</summary>
        public int warmupVariantsPerFrame = 2;

        [Tooltip("Hedef 60 iken ortalama bu değerin altında kalırsa (adaptiveWindow sn boyunca) 30 FPS'e geç.")]
        public float adaptiveMinFps = 50f;

        public float adaptiveWindow = 6f;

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
        private float _adaptiveElapsed;
        private int _adaptiveFrames;
        private bool _userPickedFps;
        private float _warmupUntil;
        private float _readyAt;
        private int _readyFrame;
        private bool _framesLogged;
        private Text _boardLabel;
        private GameObject _loading;

        /// <summary>Açılış ısınması bitti mi (yükleniyor ekranı kalktı).</summary>
        public bool Ready { get; private set; }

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
            if (autoLowEnd && IsLowEndDevice(SystemInfo.systemMemorySize, SystemInfo.processorCount))
            {
                TargetFrameRate = 30;
            }
            Application.targetFrameRate = TargetFrameRate;
            Screen.sleepTimeout = SleepTimeout.NeverSleep;
            Screen.orientation = ScreenOrientation.Portrait;

            CreateBackgroundCamera();
            BuildUi();
            BuildLoadingOverlay(); // Faz 7b: ilk karede "Loading…"; ısınma bitince kalkar
            EnsureBoardLabel();
            Layout(true);
            RefreshSelection();
            StartCoroutine(Prewarm());
        }

        private void Update()
        {
            Layout(false);
            MeasureFps();
            LogStartupFrames();
        }

        /// <summary>
        /// Faz 7b: açılıştan sonra kare döngüsünün sürdüğünün kanıtı (logcat; CI emülatör duman testi ve telefonda
        /// "adb logcat -s Unity" ile okunur): hazır olduktan 3 sn sonra çizilen kare sayısı, bir kez.
        /// </summary>
        private void LogStartupFrames()
        {
            if (!Ready || _framesLogged || Time.realtimeSinceStartup - _readyAt < 3f)
            {
                return;
            }
            _framesLogged = true;
            float dt = Time.realtimeSinceStartup - _readyAt;
            int n = Time.frameCount - _readyFrame;
            Debug.Log($"STARTUP_FRAMES [TeacherPhoneDemo] hazır olduktan sonra {n} kare / {dt:0.0} sn ({(n > 0 ? 1000f * dt / n : 0f):0} ms/kare), " +
                      $"grafik {SystemInfo.graphicsDeviceType}, {SystemInfo.graphicsDeviceName}");
        }

        /// <summary>Faz 7: düşük uç cihaz (≤3 GB bellek ya da ≤4 çekirdek) → 30 FPS ile başla.</summary>
        public static bool IsLowEndDevice(int memoryMb, int cores) => (memoryMb > 0 && memoryMb <= 3072) || (cores > 0 && cores <= 4);

        /// <summary>
        /// Faz 7 / 7b: ilk saniyelerdeki takılmaları azaltır. Önce iki kare "Loading…" ekranı çizilir (uygulama hemen
        /// görünür); sonra <see cref="shaderVariants"/> kare başına <see cref="warmupVariantsPerFrame"/> varyant,
        /// toplam en çok <see cref="warmupBudget"/> sn ısıtılır (her adımdan sonra kare verilir) ve ekran kalkar. Örnek
        /// cümlelerin paketi/sesi ardından arka planda (eşzamansız istekler) önbelleğe yüklenir. Bu süredeki kareler FPS
        /// ölçümüne katılmaz.
        /// </summary>
        private IEnumerator Prewarm()
        {
            _warmupUntil = float.MaxValue;
            yield return null;
            yield return null;
            float start = Time.realtimeSinceStartup;
            int steps = 0;
            if (shaderVariants != null && shaderVariants.variantCount > 0)
            {
                // bir sonraki adım (son adım kadar sürerse) bütçeyi aşacaksa dur: toplam en çok warmupBudget
                float step = 0f;
                while (Time.realtimeSinceStartup - start + step <= warmupBudget)
                {
                    float s0 = Time.realtimeSinceStartup;
                    bool done = shaderVariants.WarmUpProgressively(Mathf.Max(1, warmupVariantsPerFrame));
                    step = Time.realtimeSinceStartup - s0;
                    steps++;
                    if (done)
                    {
                        break;
                    }
                    yield return null;
                }
            }
            Debug.Log($"STARTUP_READY [TeacherPhoneDemo] ısınma {1000f * (Time.realtimeSinceStartup - start):0} ms, {steps} adım, " +
                      $"{(shaderVariants != null ? shaderVariants.warmedUpVariantCount : 0)}/{(shaderVariants != null ? shaderVariants.variantCount : 0)} varyant; " +
                      $"kare {Time.frameCount}, açılıştan {Time.realtimeSinceStartup:0.0} sn, grafik {SystemInfo.graphicsDeviceType}");
            SetLoading(false);
            Ready = true;
            _readyAt = Time.realtimeSinceStartup;
            _readyFrame = Time.frameCount;
            foreach (string packet in samplePackets)
            {
                yield return TeacherPacketPlayer.Preload(packet);
            }
            _warmupUntil = Time.unscaledTime + 0.5f;
            _worst = 0f;
            _frames = 0;
            _elapsed = 0f;
        }

        /// <summary>Tam ekran, sade açılış ekranı (arayüzün en üstünde; dokunuşları da tutar).</summary>
        private void BuildLoadingOverlay()
        {
            if (_canvas == null)
            {
                return;
            }
            RectTransform panel = Panel(_canvas.transform, "Loading", new Color(0.12f, 0.12f, 0.125f, 1f));
            Stretch(panel, 0f);
            panel.SetAsLastSibling();
            Text t = Label(panel, UiStrings.Get(UiStrings.Key.Starting), 40, new Color(0.92f, 0.92f, 0.9f), TextAnchor.MiddleCenter);
            Stretch(t.rectTransform, 0f);
            _loading = panel.gameObject;
        }

        private void SetLoading(bool on)
        {
            if (_loading != null)
            {
                _loading.SetActive(on);
            }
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
                SetStatus(UiStrings.Format(UiStrings.Key.ModelMissing, g, lod));
                return;
            }
            StopSamples();
            Vector3 pos = CurrentTeacher != null ? CurrentTeacher.transform.position : Vector3.zero;
            Quaternion rot = CurrentTeacher != null ? CurrentTeacher.transform.rotation : Quaternion.identity;
            if (CurrentTeacher != null)
            {
                Destroy(CurrentTeacher);
            }
            CurrentTeacher = TeacherRigBuilder.Build(prefab, controller, null, "Teacher");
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
            SetStatus(UiStrings.Format(ok ? UiStrings.Key.Gesture : UiStrings.Key.GestureFailed, clip));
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
                    SetStatus(UiStrings.Get(UiStrings.Key.NoTeacher));
                    yield break;
                }
                string text = i < sampleTexts.Length ? sampleTexts[i] : samplePackets[i];
                SetStatus(UiStrings.Format(UiStrings.Key.Loading, text));
                bool? started = null;
                player.LoadAndPlayFile(samplePackets[i], ok => started = ok);
                while (started == null)
                {
                    yield return null;
                }
                if (started == false)
                {
                    SetStatus(UiStrings.Format(UiStrings.Key.LoadFailed, samplePackets[i]));
                    yield break;
                }
                SetStatus(UiStrings.Format(UiStrings.Key.Playing, text));
                yield return null;
                while (player != null && player.IsPlaying)
                {
                    yield return null;
                }
                yield return new WaitForSeconds(0.6f);
            }
            SetStatus(UiStrings.Get(UiStrings.Key.SamplesDone));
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

        // Düğme paneli ölçüleri (tuval birimi; referans 1080x1920, CanvasScaler ölçeğiyle piksele çevrilir)
        public const float RowHeight = 96f;
        public const float StatusHeight = 64f;
        public const float Spacing = 10f;
        public const float Padding = 14f;
        public const int GestureColumns = 4;
        public const float FpsBoxWidth = 470f;
        public const float FpsBoxHeight = 82f;

        /// <summary>Düğme satırı sayısı: öğretmen + LOD, hedef FPS + örnek cümle, jestler (4'lü).</summary>
        public static int ButtonRows => 2 + (TeacherNames.AllClips.Length + GestureColumns - 1) / GestureColumns;

        /// <summary>Düğme panelinin yüksekliği (tuval birimi).</summary>
        public static float ControlsHeight => ButtonRows * RowHeight + StatusHeight + ButtonRows * Spacing + 2f * Padding;

        /// <summary>
        /// Faz 7 düzeni (piksel, sol alt köken): düğmeler güvenli alanın altında tam genişlik; öğretmen görünümü
        /// (kamera) düğmelerin üstünden güvenli alanın üstüne kadar tam genişlik; FPS kutusu görünümün sol üst köşesinde.
        /// <paramref name="scale"/>: tuval ölçeği (<see cref="ScaleFactor"/>).
        /// </summary>
        public static void ComputeLayout(Rect safe, float scale, out Rect view, out Rect controls, out Rect fps)
        {
            float margin = Mathf.Round(10f * scale);
            float h = Mathf.Min(Mathf.Round(ControlsHeight * scale), safe.height * 0.5f);
            controls = new Rect(safe.x, safe.y, safe.width, h);
            view = new Rect(safe.x, controls.yMax, safe.width, safe.yMax - controls.yMax);
            float fw = Mathf.Min(Mathf.Round(FpsBoxWidth * scale), view.width * 0.5f);
            float fh = Mathf.Round(FpsBoxHeight * scale);
            fps = new Rect(view.x + margin, view.yMax - margin - fh, fw, fh);
        }

        /// <summary>Verilen ekran/güvenli alan için düzen (CanvasScaler ölçeği referans 1080x1920, eşleme 0,5).</summary>
        public static void ComputeLayout(Vector2Int screen, Rect safe, out Rect view, out Rect controls, out Rect fps) =>
            ComputeLayout(safe, ScaleFactor(screen, ReferenceResolution, MatchWidthOrHeight), out view, out controls, out fps);

        public static readonly Vector2 ReferenceResolution = new Vector2(1080f, 1920f);
        public const float MatchWidthOrHeight = 0.5f;

        /// <summary>Son düzende FPS kutusu (piksel, sol alt köken).</summary>
        public Rect FpsRect { get; private set; }

        /// <summary>Son düzende düğme paneli (piksel, sol alt köken).</summary>
        public Rect ControlsRect { get; private set; }

        /// <summary>Son düzende öğretmen görünümü (kamera dikdörtgeni; piksel, sol alt köken).</summary>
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
            ComputeLayout(screen, safe, out Rect window, out Rect controls, out Rect fps);
            WindowRect = window;
            ControlsRect = controls;
            FpsRect = fps;
            if (applyCamera && teacherCamera != null)
            {
                teacherCamera.rect = new Rect(window.x / screen.x, window.y / screen.y, window.width / screen.x, window.height / screen.y);
                teacherCamera.ResetAspect();
            }
            Place(_controls, controls, screen);
            Place(_fpsBox, fps, screen);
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
            EnsureBoardLabel();
            RefreshSelection();
            if (_fps != null)
            {
                _fps.text = UiStrings.Get(UiStrings.Key.FpsInEditor) + "\n" + TargetText();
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
            scaler.referenceResolution = ReferenceResolution;
            scaler.matchWidthOrHeight = MatchWidthOrHeight;

            // Düğme paneli: arka plan kamerasının açık gri zemini üstünde, öğretmen görünümünün altında
            _controls = Panel(canvasGo.transform, "Controls", new Color(1f, 1f, 1f, 0f));
            var v = _controls.gameObject.AddComponent<VerticalLayoutGroup>();
            v.spacing = Spacing;
            v.padding = new RectOffset((int)Padding, (int)Padding, (int)Padding, (int)Padding);
            v.childControlWidth = true;
            v.childControlHeight = true;
            v.childForceExpandWidth = true;
            v.childForceExpandHeight = false; // satır yükseklikleri LayoutElement'ten (ControlsHeight ile aynı)

            Transform row = Row(_controls);
            AddButton(row, "male", UiStrings.Get(UiStrings.Key.MaleTeacher), () => Select(Gender.Male, CurrentLod), 28);
            AddButton(row, "female", UiStrings.Get(UiStrings.Key.FemaleTeacher), () => Select(Gender.Female, CurrentLod), 28);
            AddButton(row, "lod0", UiStrings.Get(UiStrings.Key.Lod0), () => Select(CurrentGender, 0), 28);
            AddButton(row, "lod1", UiStrings.Get(UiStrings.Key.Lod1), () => Select(CurrentGender, 1), 28);

            row = Row(_controls);
            AddButton(row, "fps", UiStrings.Format(UiStrings.Key.TargetFps, TargetFrameRate), ToggleTargetFps);
            Button sample = AddButton(row, "sample", UiStrings.Get(UiStrings.Key.SampleSentence), PlaySamples);
            sample.GetComponent<Image>().color = AccentColor;

            string[] clips = TeacherNames.AllClips;
            for (int i = 0; i < clips.Length; i += GestureColumns)
            {
                row = Row(_controls);
                for (int k = i; k < Mathf.Min(i + GestureColumns, clips.Length); k++)
                {
                    string clip = clips[k];
                    AddButton(row, "g:" + clip, clip, () => PlayGesture(clip), 26);
                }
            }

            RectTransform statusBox = Panel(_controls, "Status", new Color(0f, 0f, 0f, 0.06f));
            var le = statusBox.gameObject.AddComponent<LayoutElement>();
            le.flexibleHeight = 0f;
            le.preferredHeight = StatusHeight;
            _status = Label(statusBox, "", 26, new Color(0.1f, 0.1f, 0.12f), TextAnchor.MiddleCenter);
            Stretch(_status.rectTransform, 6f);
            _status.horizontalOverflow = HorizontalWrapMode.Wrap;

            // FPS kutusu: ayrı (iç içe) tuval; her 0,5 sn'lik metin değişimi düğmelerin tuvalini yeniden kurmasın
            _fpsBox = Panel(canvasGo.transform, "FPS", new Color(0f, 0f, 0f, 0.5f));
            var sub = _fpsBox.gameObject.AddComponent<Canvas>();
            sub.overrideSorting = false;
            _fps = Label(_fpsBox, "FPS", 24, Color.white, TextAnchor.MiddleLeft);
            _fps.resizeTextForBestFit = false;
            _fps.horizontalOverflow = HorizontalWrapMode.Overflow;
            _fps.verticalOverflow = VerticalWrapMode.Overflow;
            Stretch(_fps.rectTransform, 10f);
        }

        /// <summary>
        /// 3D tahtanın üstüne dünya uzayında küçük "Board" yazısı (tebeşir rengi, yarı saydam): tahtanın kamerada
        /// görünen bölümünün üst kenarında. Tahta yoksa bir şey yapmaz.
        /// </summary>
        private void EnsureBoardLabel()
        {
            TeacherBoard board = TeacherBoard.Active;
            if (board == null)
            {
                return;
            }
            if (_boardLabel == null)
            {
                Transform existing = board.transform.Find("Board Label");
                if (existing != null)
                {
                    DestroyImmediate(existing.gameObject);
                }
                var go = new GameObject("Board Label", typeof(RectTransform), typeof(Canvas));
                go.transform.SetParent(board.transform, false);
                var c = go.GetComponent<Canvas>();
                c.renderMode = RenderMode.WorldSpace;
                var rt = (RectTransform)go.transform;
                rt.sizeDelta = new Vector2(360f, 70f);
                rt.localScale = Vector3.one * 0.001f; // 1 birim = 1 mm
                // kamera öğretmene (-Z) bakar: yazının önü -Z'ye dönük olsun
                rt.localRotation = Quaternion.Euler(0f, 180f, 0f);
                // Faz 7a: yazı (sola hizalı; dönük olduğu için dünya +x'ten başlar) dinlenme kadrajında görünen tahta
                // bölümünün içinde: başlangıcı x ≈ 0,46 m (ekranın sol kenarına yakın), öğretmenin omzunun solunda biter
                rt.localPosition = new Vector3(TeacherBoard.SurfaceX0 + 0.06f, TeacherBoard.SurfaceY1 - 0.13f, TeacherBoard.SurfaceZ + 0.003f);
                if (_font == null)
                {
                    _font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
                }
                _boardLabel = Label(go.transform, "", 48, new Color(1f, 1f, 1f, 0.55f), TextAnchor.MiddleLeft);
                _boardLabel.resizeTextForBestFit = false;
                Stretch(_boardLabel.rectTransform, 0f);
            }
            _boardLabel.text = UiStrings.Get(UiStrings.Key.Board);
        }

        private void ToggleTargetFps()
        {
            _userPickedFps = true; // elle seçildi: uyarlamalı 30'a düşürme kapanır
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
                b.GetComponentInChildren<Text>().text = UiStrings.Format(UiStrings.Key.TargetFps, TargetFrameRate);
            }
            string who = UiStrings.Get(CurrentGender == Gender.Male ? UiStrings.Key.MaleTeacher : UiStrings.Key.FemaleTeacher);
            SetStatus(UiStrings.Format(UiStrings.Key.TeacherStatus, who, CurrentLod, TeacherRigBuilder.TriangleCount(CurrentTeacher)));
        }

        private void Highlight(string id, bool on)
        {
            if (_buttons.TryGetValue(id, out Button b))
            {
                b.GetComponent<Image>().color = on ? SelectedColor : ButtonColor;
            }
        }

        /// <summary>Önizleme (CI ekran görüntüsü): seçili öğretmen/LOD düğmelerini ve durum satırını ayarlar.</summary>
        public void SetPreviewSelection(Gender g, int lod)
        {
            CurrentGender = g;
            CurrentLod = lod;
            RefreshSelection();
        }

        public void SetStatus(string text)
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
            img.raycastTarget = false;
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
            var le = go.AddComponent<LayoutElement>();
            le.preferredHeight = RowHeight;
            le.flexibleHeight = 1f;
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

        private string TargetText()
        {
            VisemeDriver v = Find<VisemeDriver>();
            float latency = v != null ? v.EffectiveLatency : VisemeDriver.EstimateOutputLatency();
            return UiStrings.Format(UiStrings.Key.TargetLine, TargetFrameRate, CurrentLod, latency * 1000f);
        }

        private void MeasureFps()
        {
            float dt = Time.unscaledDeltaTime;
            if (Time.unscaledTime < _warmupUntil)
            {
                return; // ısınma (Prewarm) sırasındaki kareler sayılmaz
            }
            _frames++;
            _elapsed += dt;
            _worst = Mathf.Max(_worst, dt);
            _adaptiveFrames++;
            _adaptiveElapsed += dt;
            if (_adaptiveElapsed >= adaptiveWindow)
            {
                float avg = _adaptiveFrames / _adaptiveElapsed;
                if (ShouldDropTo30(TargetFrameRate, avg, adaptiveMinFps, _userPickedFps))
                {
                    TargetFrameRate = 30;
                    Application.targetFrameRate = 30;
                    RefreshSelection();
                    SetStatus(UiStrings.Get(UiStrings.Key.AutoThirty));
                }
                _adaptiveFrames = 0;
                _adaptiveElapsed = 0f;
            }
            if (_elapsed < 0.5f)
            {
                return;
            }
            float fps = _frames / _elapsed;
            if (_fps != null)
            {
                bool ok = fps >= Mathf.Min(29f, TargetFrameRate - 1f);
                _fps.color = ok ? new Color(0.6f, 1f, 0.6f) : new Color(1f, 0.55f, 0.5f);
                _fps.text = UiStrings.Format(UiStrings.Key.FpsLine, fps, _worst * 1000f) + "\n" + TargetText();
            }
            _frames = 0;
            _elapsed = 0f;
            _worst = 0f;
        }

        /// <summary>Uyarlamalı kare hızı: hedef 60 iken ortalama eşiğin altındaysa (ve kullanıcı elle seçmediyse) 30'a in.</summary>
        public static bool ShouldDropTo30(int target, float averageFps, float threshold, bool userPicked) =>
            !userPicked && target == 60 && averageFps < threshold;
    }
}
