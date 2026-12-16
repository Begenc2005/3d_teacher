using System;
using System.Collections.Generic;
using NUnit.Framework;
using UmmanMekdep.Teacher.Demo;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;
using T = UmmanMekdep.Teacher.Tests.TeacherAnimationTests;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Faz 7: telefon ekranı simülasyonu. Arayüz telefondaki kodla kurulur (TeacherPhoneDemo.BuildPreview); öğretmen
    /// görünümü öğretmen kamerasıyla ayrıca çizilir ve arayüzün ALTINA yerleştirilir (FPS kutusu görünümün üstünde,
    /// yarı saydam). Arayüz siyah ve beyaz zeminle iki kez çizilip saydamlığı çıkarılır:
    /// sonuç = B + (W - B) · alt (B/W: siyah/beyaz zeminli arayüz). Alt katman: arka plan grisi + öğretmen görünümü.
    /// </summary>
    internal sealed class PhoneComposer : IDisposable
    {
        public const float StatusBarFraction = 0.035f;
        private static readonly Color32 Background = new Color(0.93f, 0.93f, 0.92f); // TeacherPhoneDemo arka plan kamerası

        private readonly TeacherPhoneDemo _demo;
        private readonly int _w, _h;
        private readonly GameObject _uiGo;
        private readonly Camera _uiCam;
        private readonly RenderTexture _rt;
        private readonly GameObject _canvas;
        private Color32[] _black, _white;

        public Rect View { get; }
        public Rect Fps { get; }

        public PhoneComposer(int w, int h)
        {
            _w = w;
            _h = h;
            _demo = Object.FindFirstObjectByType<TeacherPhoneDemo>();
            Assert.IsNotNull(_demo, "demo sahnesinde TeacherPhoneDemo yok");
            var screen = new Vector2Int(w, h);
            var safe = new Rect(0f, 0f, w, h - Mathf.Round(h * StatusBarFraction));
            _uiGo = new GameObject("Preview UI Camera");
            _uiGo.transform.position = new Vector3(0f, 500f, 0f); // sahneden uzak
            _uiCam = _uiGo.AddComponent<Camera>();
            _uiCam.clearFlags = CameraClearFlags.SolidColor;
            _uiCam.cullingMask = 1 << 5;
            _uiCam.nearClipPlane = 0.1f;
            _uiCam.farClipPlane = 10f;
            _uiCam.allowHDR = false;
            _rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32) { antiAliasing = 1 };
            _rt.Create();
            _uiCam.targetTexture = _rt;
            _canvas = _demo.BuildPreview(_uiCam, screen, safe);
            View = _demo.WindowRect;
            Fps = _demo.FpsRect;
            RenderUi();
        }

        /// <summary>Düğmelerde seçili öğretmeni gösterir ("TeacherFemale", "TeacherMale_LOD1" ...).</summary>
        public void SetTeacher(string who)
        {
            _demo.SetPreviewSelection(who.StartsWith("TeacherFemale") ? TeacherPhoneDemo.Gender.Female : TeacherPhoneDemo.Gender.Male,
                who.EndsWith("_LOD1") ? 1 : 0);
            RenderUi();
        }

        public void SetStatus(string text)
        {
            _demo.SetStatus(text);
            RenderUi();
        }

        private void RenderUi()
        {
            _black = RenderUiOn(Color.black);
            _white = RenderUiOn(Color.white);
        }

        private Color32[] RenderUiOn(Color bg)
        {
            _uiCam.backgroundColor = bg;
            Canvas.ForceUpdateCanvases();
            UnityEngine.UI.LayoutRebuilder.ForceRebuildLayoutImmediate((RectTransform)_canvas.transform);
            Canvas.ForceUpdateCanvases();
            var request = new RenderPipeline.StandardRequest { destination = _rt };
            if (RenderPipeline.SupportsRenderRequest(_uiCam, request))
            {
                RenderPipeline.SubmitRenderRequest(_uiCam, request);
            }
            else
            {
                _uiCam.Render();
            }
            RenderTexture prev = RenderTexture.active;
            RenderTexture.active = _rt;
            var tex = new Texture2D(_w, _h, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, _w, _h), 0, 0);
            RenderTexture.active = prev;
            Color32[] px = tex.GetPixels32();
            Object.DestroyImmediate(tex);
            return px;
        }

        /// <summary>
        /// Telefon ekranı: öğretmen görünümü şu anki pozla çizilir, arayüz üstüne bindirilir. Faz 7a: kadraj jestin
        /// çekimine göre kurulur; <paramref name="dt"/> verilirse (video) çalışma anındaki gibi yumuşak geçişle ilerler.
        /// </summary>
        public Texture2D Compose(Camera cam, TeacherFraming framing, GameObject go, string gesture = null, float dt = -1f)
        {
            int vx = Mathf.RoundToInt(View.x), vy = Mathf.RoundToInt(View.y);
            int vw = Mathf.RoundToInt(View.width), vh = Mathf.RoundToInt(View.height);
            if (framing != null)
            {
                if (dt >= 0f && framing.Composition)
                {
                    framing.Step((float)vw / vh, gesture, dt);
                }
                else
                {
                    framing.ApplyForAspect((float)vw / vh, gesture);
                }
            }
            List<GameObject> baked = T.BakeSkinning(go);
            Texture2D teacher;
            try
            {
                teacher = T.RenderCamera(cam, vw, vh);
            }
            finally
            {
                T.UnbakeSkinning(go, baked);
            }
            return Overlay(teacher);
        }

        /// <summary>
        /// Faz 7c: oynatma kipinde (çalışma anı): kamera ve deri olduğu gibi çizilir (kadrajı TeacherFraming'in kendi
        /// LateUpdate'i, deriyi GPU kurar; pişirme yok), arayüz üstüne bindirilir.
        /// </summary>
        public Texture2D ComposeLive(Camera cam)
        {
            return Overlay(T.RenderCamera(cam, Mathf.RoundToInt(View.width), Mathf.RoundToInt(View.height)));
        }

        private Texture2D Overlay(Texture2D teacher)
        {
            int vx = Mathf.RoundToInt(View.x), vy = Mathf.RoundToInt(View.y);
            int vw = Mathf.RoundToInt(View.width), vh = Mathf.RoundToInt(View.height);
            Color32[] tp = teacher.GetPixels32();
            Object.DestroyImmediate(teacher);

            var outPx = new Color32[_w * _h];
            for (int y = 0; y < _h; y++)
            {
                for (int x = 0; x < _w; x++)
                {
                    int i = y * _w + x;
                    Color32 under = Background;
                    int tx = x - vx, ty = y - vy;
                    if (tx >= 0 && ty >= 0 && tx < vw && ty < vh)
                    {
                        under = tp[ty * vw + tx];
                    }
                    Color32 b = _black[i], w = _white[i];
                    outPx[i] = new Color32(Mix(b.r, w.r, under.r), Mix(b.g, w.g, under.g), Mix(b.b, w.b, under.b), 255);
                }
            }
            var tex = new Texture2D(_w, _h, TextureFormat.RGB24, false);
            tex.SetPixels32(outPx);
            tex.Apply();
            return tex;
        }

        private static byte Mix(byte b, byte w, byte under)
        {
            int t = Mathf.Clamp(w - b, 0, 255); // arayüzün geçirgenliği (255 = tamamen saydam)
            return (byte)Mathf.Clamp(b + t * under / 255, 0, 255);
        }

        public void Dispose()
        {
            _uiCam.targetTexture = null;
            if (_canvas != null)
            {
                Object.DestroyImmediate(_canvas);
            }
            Object.DestroyImmediate(_uiGo);
            _rt.Release();
            Object.DestroyImmediate(_rt);
        }
    }
}
