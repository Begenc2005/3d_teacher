using NUnit.Framework;
using UnityEngine;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Göz kırpma iki gözde aynı anda olmalı: BlinkController her karede tek bir ağırlık hesaplar ve
    /// eyeBlinkLeft ile eyeBlinkRight'a birlikte yazar (baş + LOD gibi birden fazla renderer dahil).
    /// </summary>
    public class BlinkControllerTests
    {
        private GameObject _root;

        [TearDown]
        public void TearDown()
        {
            if (_root != null)
            {
                Object.DestroyImmediate(_root);
            }
        }

        private static Mesh BlinkMesh()
        {
            var mesh = new Mesh();
            mesh.vertices = new[] { new Vector3(-1f, 0f, 0f), new Vector3(1f, 0f, 0f), new Vector3(0f, 1f, 0f) };
            mesh.triangles = new[] { 0, 2, 1 };
            Vector3[] left = { Vector3.zero, new Vector3(0f, -0.1f, 0f), Vector3.zero };
            Vector3[] right = { new Vector3(0f, -0.1f, 0f), Vector3.zero, Vector3.zero };
            mesh.AddBlendShapeFrame(TeacherNames.EyeBlinkLeft, 100f, left, null, null);
            mesh.AddBlendShapeFrame(TeacherNames.EyeBlinkRight, 100f, right, null, null);
            return mesh;
        }

        private SkinnedMeshRenderer AddRenderer(string name)
        {
            var go = new GameObject(name);
            go.transform.SetParent(_root.transform, false);
            var smr = go.AddComponent<SkinnedMeshRenderer>();
            smr.sharedMesh = BlinkMesh();
            return smr;
        }

        private static void AssertBothEyes(SkinnedMeshRenderer smr, float expected01, string when)
        {
            int l = smr.sharedMesh.GetBlendShapeIndex(TeacherNames.EyeBlinkLeft);
            int r = smr.sharedMesh.GetBlendShapeIndex(TeacherNames.EyeBlinkRight);
            float wl = smr.GetBlendShapeWeight(l);
            float wr = smr.GetBlendShapeWeight(r);
            Assert.AreEqual(wl, wr, 1e-4f, $"{smr.name}: iki göz aynı ağırlıkta olmalı ({when})");
            Assert.AreEqual(expected01 * 100f, wl, 1e-3f, $"{smr.name}: beklenen ağırlık ({when})");
        }

        [Test]
        public void ApplyBlinkWritesTheSameWeightToBothEyes()
        {
            _root = new GameObject("Teacher");
            SkinnedMeshRenderer head = AddRenderer("Head");
            BlendShapeSet shapes = BlendShapeSet.Find(
                new[] { TeacherNames.EyeBlinkLeft, TeacherNames.EyeBlinkRight },
                _root.transform, null, null, "test", logMissing: false);

            foreach (float w in new[] { 0f, 0.25f, 0.6f, 1f, 0f })
            {
                BlinkController.ApplyBlink(shapes, w);
                AssertBothEyes(head, w, "ApplyBlink " + w);
            }
        }

        [Test]
        public void EveryFrameOfABlinkClosesBothEyesTogether()
        {
            _root = new GameObject("Teacher");
            SkinnedMeshRenderer lod0 = AddRenderer("Head_LOD0");
            SkinnedMeshRenderer lod1 = AddRenderer("Head_LOD1");
            var blink = _root.AddComponent<BlinkController>();
            blink.RebindShapes();

            const float start = 10f;
            blink.BlinkNow(start);
            bool sawClosed = false;
            bool sawPartial = false;
            // 25 fps'den daha sık: kapanma, bekleme ve açılma boyunca her kare
            // toplam 0,21 sn; olası çift kırpma en erken 0,29 sn: pencere 0,25 sn
            for (float t = start; t <= start + 0.25f; t += 1f / 120f)
            {
                blink.Tick(t);
                float w = blink.CurrentWeight;
                AssertBothEyes(lod0, w, "t=" + (t - start).ToString("0.000"));
                AssertBothEyes(lod1, w, "t=" + (t - start).ToString("0.000"));
                sawClosed |= w > 0.99f;
                sawPartial |= w > 0.05f && w < 0.95f;
            }

            Assert.IsTrue(sawClosed, "kırpma sırasında iki göz de tam kapanmalı");
            Assert.IsTrue(sawPartial, "kapanma/açılma yumuşak olmalı");
            Assert.IsFalse(blink.IsBlinking, "kırpma bitmeli");
            Assert.AreEqual(0f, blink.CurrentWeight, 1e-5f, "kırpmadan sonra gözler açık");
        }
    }
}
