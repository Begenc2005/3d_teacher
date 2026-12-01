using System.Collections.Generic;
using NUnit.Framework;
using UnityEngine;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>Adlar sabitleri, işaret imleci, bakış matematiği ve göz kırpma eğrisi.</summary>
    public class TeacherLogicTests
    {
        // ---- Adlar (docs/kilavuz.md ile harfi harfine) ----

        [Test]
        public void VisemeBlendShapeNamesMatchGuide()
        {
            CollectionAssert.AreEqual(
                new[]
                {
                    "viseme_sil", "viseme_PP", "viseme_FF", "viseme_TH", "viseme_DD", "viseme_kk", "viseme_CH",
                    "viseme_SS", "viseme_nn", "viseme_RR", "viseme_aa", "viseme_E", "viseme_ih", "viseme_oh", "viseme_ou",
                },
                TeacherNames.VisemeBlendShapes);

            for (int i = 0; i < TeacherNames.VisemeCount; i++)
            {
                Assert.AreEqual(TeacherNames.VisemeBlendShapes[i], TeacherNames.VisemeCodeToBlendShape(TeacherNames.VisemeCodes[i]));
                Assert.AreEqual(i, TeacherNames.VisemeIndexOf(TeacherNames.VisemeCodes[i]));
            }
            Assert.AreEqual("viseme_aa", TeacherNames.VisemeCodeToBlendShape("aa"));
        }

        [Test]
        public void VisemeLookupIsCaseSensitiveButHasLooseFallback()
        {
            Assert.AreEqual(-1, TeacherNames.VisemeIndexOf("AA"));
            Assert.AreEqual(TeacherNames.VisemeIndexOf("aa"), TeacherNames.VisemeIndexOfIgnoreCase("AA"));
            Assert.AreEqual(-1, TeacherNames.VisemeIndexOf(null));
        }

        [Test]
        public void ExpressionNamesAreArKit()
        {
            CollectionAssert.AreEqual(
                new[]
                {
                    "eyeBlinkLeft", "eyeBlinkRight", "eyeSquintLeft", "eyeSquintRight", "browInnerUp",
                    "browOuterUpLeft", "browOuterUpRight", "browDownLeft", "browDownRight",
                    "mouthSmileLeft", "mouthSmileRight", "mouthPressLeft", "mouthPressRight",
                },
                TeacherNames.ExpressionBlendShapes);
        }

        [Test]
        public void ClipNamesMatchGuide()
        {
            CollectionAssert.AreEqual(
                new[]
                {
                    "idle_breathe", "talk_1", "talk_2", "talk_3", "listen", "greet",
                    "point_board", "explain", "think", "nod", "praise", "encourage",
                },
                TeacherNames.AllClips);
            CollectionAssert.IsSubsetOf(TeacherNames.CueGestures, TeacherNames.AllClips);
            CollectionAssert.IsSubsetOf(TeacherNames.TalkClips, TeacherNames.AllClips);
            CollectionAssert.DoesNotContain(TeacherNames.CueGestures, "idle_breathe");
        }

        // ---- CueCursor ----

        [Test]
        public void CueCursorFiresEachCueOnceInOrder()
        {
            var cursor = new CueCursor(new[] { 0.0f, 2.3f, 2.4f, 4.0f });
            var fired = new List<int>();

            cursor.Advance(0f, fired);
            CollectionAssert.AreEqual(new[] { 0 }, fired);

            fired.Clear();
            cursor.Advance(2.0f, fired);
            CollectionAssert.IsEmpty(fired);

            fired.Clear();
            cursor.Advance(2.5f, fired); // bir karede iki işaret
            CollectionAssert.AreEqual(new[] { 1, 2 }, fired);

            fired.Clear();
            cursor.Advance(2.5f, fired);
            CollectionAssert.IsEmpty(fired);

            fired.Clear();
            cursor.Advance(10f, fired);
            CollectionAssert.AreEqual(new[] { 3 }, fired);
        }

        [Test]
        public void CueCursorRewindDoesNotRefirePastCues()
        {
            var cursor = new CueCursor(new[] { 1f, 2f, 3f });
            var fired = new List<int>();
            cursor.Advance(2.5f, fired);
            CollectionAssert.AreEqual(new[] { 0, 1 }, fired);

            fired.Clear();
            cursor.Advance(1.5f, fired); // geri sarma
            CollectionAssert.IsEmpty(fired);

            cursor.Advance(2.2f, fired);
            CollectionAssert.AreEqual(new[] { 1 }, fired);

            cursor.Reset();
            fired.Clear();
            cursor.Advance(5f, fired);
            CollectionAssert.AreEqual(new[] { 0, 1, 2 }, fired);
        }

        // ---- Bakış ----

        [Test]
        public void BoardDirectionIsViewerLeftAndSlightlyDown()
        {
            // Öğretmen +Z'ye bakar; kamera önünde, +Z tarafında, -Z'ye bakar.
            // İzleyicinin solu = kameranın -right'ı = dünya +X = öğretmenin sağı.
            Vector3 studentDir = Vector3.forward;
            Vector3 board = GazeController.ComputeBoardDirection(studentDir, Vector3.up, 20f, 8f);

            var cameraRotation = Quaternion.LookRotation(Vector3.back);
            Vector3 viewerLeft = -(cameraRotation * Vector3.right);

            Assert.Greater(Vector3.Dot(board, viewerLeft), 0.2f, "tahta izleyiciye göre solda olmalı");
            Assert.Less(board.y, -0.05f, "tahta biraz aşağıda olmalı");
            Assert.That(Vector3.Angle(studentDir, board), Is.InRange(20f, 25f));
        }

        [Test]
        public void GazeIsClampedToMaxAngle()
        {
            Vector3 forward = Vector3.forward;
            Vector3 far = Quaternion.Euler(0f, 60f, 0f) * forward;

            Vector3 clamped = GazeController.ClampDirection(forward, far, 25f);
            Assert.AreEqual(25f, Vector3.Angle(forward, clamped), 0.01f);

            Vector3 near = Quaternion.Euler(0f, 10f, 0f) * forward;
            Assert.AreEqual(10f, Vector3.Angle(forward, GazeController.ClampDirection(forward, near, 25f)), 0.01f);
        }

        // ---- Göz kırpma ----

        [Test]
        public void BlinkCurveClosesHoldsAndOpens()
        {
            const float close = 0.06f, hold = 0.03f, open = 0.12f;
            Assert.AreEqual(0f, BlinkController.BlinkCurve(0f, close, hold, open), 1e-5f);
            Assert.AreEqual(1f, BlinkController.BlinkCurve(close + hold * 0.5f, close, hold, open), 1e-5f);
            Assert.AreEqual(0f, BlinkController.BlinkCurve(close + hold + open + 0.01f, close, hold, open), 1e-5f);

            float prev = 0f;
            for (float t = 0f; t < close; t += 0.005f)
            {
                float w = BlinkController.BlinkCurve(t, close, hold, open);
                Assert.GreaterOrEqual(w, prev);
                Assert.That(w, Is.InRange(0f, 1f));
                prev = w;
            }
        }
    }
}
