using NUnit.Framework;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>FaceMood: sıcak dinlenme yüzü, jest ruh hâlleri, yumuşak geçiş ve vizemlerle uyum.</summary>
    public class FaceMoodTests
    {
        private const float Dt = 1f / 30f;

        private static FaceMood Settle(FaceMood m, FaceMood.Mood mood, float open = 0f, float seconds = 3f)
        {
            for (float t = 0; t < seconds; t += Dt)
            {
                m.Step(Dt, mood, open);
            }
            return m;
        }

        [Test]
        public void RestFaceIsWarmByDefault()
        {
            var m = Settle(new FaceMood(), FaceMood.Mood.Rest);
            Assert.That(m.Get(FaceMood.Channel.Smile), Is.InRange(0.15f, 0.20f), "dinlenme gülümsemesi %15–20");
            Assert.That(m.Get(FaceMood.Channel.Squint), Is.InRange(0.05f, 0.10f), "dinlenme göz kısma %5–10");
            Assert.AreEqual(0f, m.Get(FaceMood.Channel.Press), 1e-4f);
            Assert.AreEqual(0f, m.Get(FaceMood.Channel.BrowDown), 1e-4f, "öğretmen sert görünmemeli");
        }

        [Test]
        public void RestValuesComeFromSettings()
        {
            var m = Settle(new FaceMood(new FaceMood.Settings { RestSmile = 0.2f, RestSquint = 0.05f }), FaceMood.Mood.Rest);
            Assert.AreEqual(0.2f, m.Get(FaceMood.Channel.Smile), 1e-3f);
            Assert.AreEqual(0.05f, m.Get(FaceMood.Channel.Squint), 1e-3f);
        }

        [TestCase(FaceMood.Mood.Greet)]
        [TestCase(FaceMood.Mood.Praise)]
        public void GreetAndPraiseSmileClearly(FaceMood.Mood mood)
        {
            var m = Settle(new FaceMood(), mood);
            Assert.Greater(m.Get(FaceMood.Channel.Smile), 0.5f);
        }

        [Test]
        public void EncourageIsSofterThanPraise()
        {
            float enc = Settle(new FaceMood(), FaceMood.Mood.Encourage).Get(FaceMood.Channel.Smile);
            float praise = Settle(new FaceMood(), FaceMood.Mood.Praise).Get(FaceMood.Channel.Smile);
            float rest = Settle(new FaceMood(), FaceMood.Mood.Rest).Get(FaceMood.Channel.Smile);
            Assert.Greater(enc, rest);
            Assert.Less(enc, praise);
        }

        [Test]
        public void ListenRaisesInnerBrowsSlightly()
        {
            var m = Settle(new FaceMood(), FaceMood.Mood.Listen);
            Assert.That(m.Get(FaceMood.Channel.BrowInnerUp), Is.InRange(0.1f, 0.4f));
        }

        [Test]
        public void ThinkPressesLipsAndMovesBrows()
        {
            var m = Settle(new FaceMood(), FaceMood.Mood.Think);
            Assert.Greater(m.Get(FaceMood.Channel.Press), 0.15f);
            Assert.Greater(m.Get(FaceMood.Channel.BrowInnerUp) + m.Get(FaceMood.Channel.BrowDown), 0.1f);
        }

        [Test]
        public void TransitionsAreSmooth()
        {
            var m = Settle(new FaceMood(), FaceMood.Mood.Rest);
            float prev = m.Get(FaceMood.Channel.Smile);
            float maxStep = 0f;
            for (int i = 0; i < 60; i++)
            {
                m.Step(Dt, FaceMood.Mood.Praise, 0f);
                float cur = m.Get(FaceMood.Channel.Smile);
                maxStep = System.Math.Max(maxStep, System.Math.Abs(cur - prev));
                prev = cur;
            }
            Assert.Less(maxStep, 0.15f, "tek karede ani sıçrama olmamalı");
            Assert.Greater(prev, 0.7f, "2 sn içinde hedefe yaklaşmalı");
        }

        [Test]
        public void TalkingDampsSmileAndReleasesPress()
        {
            var s = new FaceMood.Settings();
            var talking = Settle(new FaceMood(s), FaceMood.Mood.Praise, open: 1f);
            Assert.LessOrEqual(talking.Get(FaceMood.Channel.Smile), s.TalkingSmileCap + 1e-3f);

            var think = Settle(new FaceMood(), FaceMood.Mood.Think, open: 1f);
            Assert.AreEqual(0f, think.Get(FaceMood.Channel.Press), 1e-3f, "bastırma vizemlerle çakışmamalı");

            var half = Settle(new FaceMood(), FaceMood.Mood.Praise, open: 0.5f);
            var silent = Settle(new FaceMood(), FaceMood.Mood.Praise, open: 0f);
            Assert.Less(half.Get(FaceMood.Channel.Smile), silent.Get(FaceMood.Channel.Smile));
            Assert.Greater(half.Get(FaceMood.Channel.Smile), talking.Get(FaceMood.Channel.Smile) - 1e-3f);
        }

        [Test]
        public void ValuesStayInRange()
        {
            var m = new FaceMood(new FaceMood.Settings { PraiseSmile = 3f, SmoothTime = 0.001f });
            m.Step(10f, FaceMood.Mood.Praise, 0f);
            for (int c = 0; c < FaceMood.ChannelCount; c++)
            {
                Assert.That(m.Get((FaceMood.Channel)c), Is.InRange(0f, 1f));
            }
            m.Step(0f, FaceMood.Mood.Rest, 0f); // dt = 0: değişmez, hata vermez
        }

        [Test]
        public void GestureNamesMapToMoods()
        {
            Assert.AreEqual(FaceMood.Mood.Greet, FaceMood.MoodForGesture("greet"));
            Assert.AreEqual(FaceMood.Mood.Praise, FaceMood.MoodForGesture("praise"));
            Assert.AreEqual(FaceMood.Mood.Listen, FaceMood.MoodForGesture("listen"));
            Assert.AreEqual(FaceMood.Mood.Think, FaceMood.MoodForGesture("think"));
            Assert.AreEqual(FaceMood.Mood.Encourage, FaceMood.MoodForGesture("encourage"));
            Assert.AreEqual(FaceMood.Mood.Rest, FaceMood.MoodForGesture("nod"));
            Assert.AreEqual(FaceMood.Mood.Rest, FaceMood.MoodForGesture("talk_1"));
            Assert.AreEqual(FaceMood.Mood.Rest, FaceMood.MoodForGesture(null));
            Assert.AreEqual(FaceMood.Mood.Rest, FaceMood.MoodForGesture("bilinmeyen"));
        }

        [Test]
        public void DrivenShapeNamesAreGuideExpressionsWithoutBlinks()
        {
            var driven = new System.Collections.Generic.List<string>();
            foreach (string[] pair in FaceMood.ShapeNames)
            {
                driven.AddRange(pair);
            }
            CollectionAssert.AllItemsAreUnique(driven);
            CollectionAssert.IsSubsetOf(driven, TeacherNames.ExpressionBlendShapes);
            CollectionAssert.DoesNotContain(driven, TeacherNames.EyeBlinkLeft);
            CollectionAssert.DoesNotContain(driven, TeacherNames.EyeBlinkRight);
            Assert.AreEqual(11, driven.Count);
        }

        /// <summary>Faz 4b: konuşurken yanak/göz ve kaş hareket eder, baş hafifçe salınır; susunca söner.</summary>
        [Test]
        public void SpeechAnimatesEyesBrowsAndHeadThenFades()
        {
            var m = Settle(new FaceMood(), FaceMood.Mood.Rest);
            float squint0 = m.Get(FaceMood.Channel.Squint);
            float brow0 = m.Get(FaceMood.Channel.BrowInnerUp);
            float maxSquint = 0f, maxBrow = 0f, maxPitch = 0f, maxYaw = 0f;
            for (int i = 0; i < 120; i++) // 4 sn hece ritmi: 0,25 sn'de bir açılıp kapanan ağız
            {
                float open = (i % 8) < 4 ? 0.7f : 0.1f;
                m.Step(Dt, FaceMood.Mood.Rest, open);
                maxSquint = System.Math.Max(maxSquint, m.Get(FaceMood.Channel.Squint));
                maxBrow = System.Math.Max(maxBrow, m.Get(FaceMood.Channel.BrowInnerUp));
                maxPitch = System.Math.Max(maxPitch, System.Math.Abs(m.HeadPitch));
                maxYaw = System.Math.Max(maxYaw, System.Math.Abs(m.HeadYaw));
            }
            Assert.Greater(maxSquint, squint0 + 0.04f, "konuşurken göz çevresi (yanak) çalışmalı");
            Assert.Greater(maxBrow, brow0 + 0.05f, "hece vurgusunda iç kaş kalkmalı");
            Assert.That(maxPitch, Is.InRange(0.5f, 4f), "vurguda küçük baş inişi");
            Assert.That(maxYaw, Is.InRange(0.2f, 3f), "küçük baş salınımı");

            Settle(m, FaceMood.Mood.Rest, 0f, 3f);
            Assert.AreEqual(squint0, m.Get(FaceMood.Channel.Squint), 0.01f);
            Assert.AreEqual(brow0, m.Get(FaceMood.Channel.BrowInnerUp), 0.01f);
            Assert.Less(System.Math.Abs(m.HeadPitch) + System.Math.Abs(m.HeadYaw) + System.Math.Abs(m.HeadRoll), 0.1f);
        }
    }
}
