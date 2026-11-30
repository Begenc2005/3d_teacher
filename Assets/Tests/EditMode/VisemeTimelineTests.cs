using System;
using NUnit.Framework;

namespace UmmanMekdep.Teacher.Tests
{
    public class VisemeTimelineTests
    {
        private const float Eps = 1e-4f;

        // Süreler: sil 0.08, SS 0.07, aa 0.09, nn 0.06, oh 0.30, sil (son) -> uzun sayılır.
        private static readonly VisemeCue[] Cues =
        {
            new VisemeCue(0.00f, "sil"),
            new VisemeCue(0.08f, "SS"),
            new VisemeCue(0.15f, "aa"),
            new VisemeCue(0.24f, "nn"),
            new VisemeCue(0.30f, "oh"),
            new VisemeCue(0.60f, "sil"),
        };

        private static int Idx(string code) => TeacherNames.VisemeIndexOf(code);

        private static float[] SampleAt(VisemeTimeline timeline, float t)
        {
            var w = new float[TeacherNames.VisemeCount];
            timeline.Sample(t, w);
            return w;
        }

        [Test]
        public void EmptyTimelineProducesNoWeights()
        {
            var timeline = new VisemeTimeline(Array.Empty<VisemeCue>());
            float[] w = SampleAt(timeline, 0.5f);
            Assert.That(w, Has.All.EqualTo(0f));
            Assert.AreEqual(-1, timeline.DominantVisemeAt(0.5f));
        }

        [Test]
        public void NullCuesAreTreatedAsEmpty()
        {
            var timeline = new VisemeTimeline(null);
            Assert.AreEqual(0, timeline.Count);
            Assert.That(SampleAt(timeline, 1f), Has.All.EqualTo(0f));
        }

        [Test]
        public void NothingBeforeFirstCue()
        {
            var timeline = new VisemeTimeline(Cues);
            Assert.That(SampleAt(timeline, -0.1f), Has.All.EqualTo(0f));
        }

        [TestCase(0.115f, "SS")]
        [TestCase(0.195f, "aa")]
        [TestCase(0.270f, "nn")]
        [TestCase(0.450f, "oh")]
        [TestCase(0.800f, "sil")]
        public void SegmentMiddleShowsOnlyThatViseme(float time, string code)
        {
            var timeline = new VisemeTimeline(Cues);
            float[] w = SampleAt(timeline, time);

            Assert.AreEqual(Idx(code), timeline.DominantVisemeAt(time));
            for (int i = 0; i < w.Length; i++)
            {
                if (i != Idx(code))
                {
                    Assert.AreEqual(0f, w[i], Eps, $"{TeacherNames.VisemeCodes[i]} @ {time}");
                }
            }
            Assert.That(w[Idx(code)], Is.InRange(0.6f - Eps, 0.9f + Eps));
        }

        [Test]
        public void BoundaryIsHalfwayCrossfade()
        {
            var timeline = new VisemeTimeline(Cues);
            float[] w = SampleAt(timeline, 0.15f); // SS -> aa sınırı

            Assert.AreEqual(0.5f * timeline.CuePeakWeight(1), w[Idx("SS")], Eps);
            Assert.AreEqual(0.5f * timeline.CuePeakWeight(2), w[Idx("aa")], Eps);
        }

        [Test]
        public void CrossfadeIsMonotonicAcrossBoundary()
        {
            var timeline = new VisemeTimeline(Cues);
            float prevAa = -1f;
            float prevSs = 2f;
            for (float t = 0.115f; t <= 0.185f; t += 0.002f)
            {
                float[] w = SampleAt(timeline, t);
                Assert.GreaterOrEqual(w[Idx("aa")] + Eps, prevAa, $"aa düşmemeli @ {t}");
                Assert.LessOrEqual(w[Idx("SS")] - Eps, prevSs, $"SS artmamalı @ {t}");
                prevAa = w[Idx("aa")];
                prevSs = w[Idx("SS")];
            }
        }

        [Test]
        public void WeightsChangeSmoothlyWithoutJumps()
        {
            var timeline = new VisemeTimeline(Cues);
            float[] prev = SampleAt(timeline, -0.1f);
            const float step = 0.0005f; // 0.5 ms
            for (float t = -0.1f; t < 1.0f; t += step)
            {
                float[] w = SampleAt(timeline, t);
                for (int i = 0; i < w.Length; i++)
                {
                    Assert.LessOrEqual(Math.Abs(w[i] - prev[i]), 0.03f, $"{TeacherNames.VisemeCodes[i]} sıçradı @ {t:0.0000}");
                }
                prev = w;
            }
        }

        [Test]
        public void TotalMouthWeightStaysInDefaultRangeDuringSpeech()
        {
            var timeline = new VisemeTimeline(Cues);
            for (float t = 0.05f; t < 1.0f; t += 0.001f)
            {
                float[] w = SampleAt(timeline, t);
                float sum = 0f;
                int active = 0;
                foreach (float x in w)
                {
                    sum += x;
                    if (x > Eps)
                    {
                        active++;
                    }
                }
                Assert.That(sum, Is.InRange(0.6f - Eps, 0.9f + Eps), $"t={t:0.000}");
                Assert.LessOrEqual(active, 2, $"Aynı anda en fazla iki vizem @ {t:0.000}");
            }
        }

        [Test]
        public void PeakWeightDependsOnDuration()
        {
            var timeline = new VisemeTimeline(Cues);
            Assert.AreEqual(0.6f, timeline.CuePeakWeight(3), Eps, "nn (0.06 sn) kısa -> min");
            Assert.AreEqual(0.9f, timeline.CuePeakWeight(4), Eps, "oh (0.30 sn) uzun -> max");
            Assert.AreEqual(0.9f, timeline.CuePeakWeight(5), Eps, "son vizem uzun sayılır");
            for (int i = 0; i < timeline.Count; i++)
            {
                Assert.That(timeline.CuePeakWeight(i), Is.InRange(0.6f, 0.9f));
            }
        }

        [Test]
        public void CustomWeightRangeIsRespected()
        {
            var timeline = new VisemeTimeline(Cues, 0.5f, 0.7f);
            for (float t = 0f; t < 1f; t += 0.01f)
            {
                foreach (float x in SampleAt(timeline, t))
                {
                    Assert.LessOrEqual(x, 0.7f + Eps);
                }
            }
            Assert.AreEqual(0.7f, timeline.CuePeakWeight(4), Eps);
            Assert.AreEqual(0.5f, timeline.CuePeakWeight(3), Eps);
        }

        [Test]
        public void SwappedMinMaxAreNormalized()
        {
            var timeline = new VisemeTimeline(Cues, 0.9f, 0.6f);
            Assert.AreEqual(0.6f, timeline.MinWeight, Eps);
            Assert.AreEqual(0.9f, timeline.MaxWeight, Eps);
        }

        [Test]
        public void LastVisemeHoldsAfterLastCue()
        {
            var timeline = new VisemeTimeline(Cues);
            float[] w = SampleAt(timeline, 10f);
            Assert.AreEqual(0.9f, w[Idx("sil")], Eps);
        }

        [Test]
        public void UnsortedInputIsSorted()
        {
            var reversed = (VisemeCue[])Cues.Clone();
            Array.Reverse(reversed);
            var a = new VisemeTimeline(Cues);
            var b = new VisemeTimeline(reversed);

            for (float t = 0f; t < 1f; t += 0.01f)
            {
                CollectionAssert.AreEqual(SampleAt(a, t), SampleAt(b, t), $"t={t}");
            }
        }

        [Test]
        public void SameTimeCuesSwitchInstantlyToTheLastOne()
        {
            var cues = new[]
            {
                new VisemeCue(0.0f, "aa"),
                new VisemeCue(0.1f, "oh"),
                new VisemeCue(0.1f, "E"),
                new VisemeCue(0.3f, "sil"),
            };
            var timeline = new VisemeTimeline(cues);

            Assert.AreEqual(Idx("E"), timeline.DominantVisemeAt(0.2f));
            for (float t = 0f; t < 0.5f; t += 0.001f)
            {
                Assert.AreEqual(0f, SampleAt(timeline, t)[Idx("oh")], Eps, $"Süresi 0 olan oh görünmemeli @ {t}");
            }
        }

        [Test]
        public void UnknownCodeInTimelineFallsBackToSilence()
        {
            var timeline = new VisemeTimeline(new[] { new VisemeCue(0f, "xx") });
            Assert.AreEqual(Idx("sil"), timeline.CueViseme(0));
        }

        [Test]
        public void IndexAtFindsLastStartedCue()
        {
            var timeline = new VisemeTimeline(Cues);
            Assert.AreEqual(-1, timeline.IndexAt(-0.01f));
            Assert.AreEqual(0, timeline.IndexAt(0f));
            Assert.AreEqual(0, timeline.IndexAt(0.079f));
            Assert.AreEqual(1, timeline.IndexAt(0.08f));
            Assert.AreEqual(4, timeline.IndexAt(0.59f));
            Assert.AreEqual(5, timeline.IndexAt(99f));
        }

        [Test]
        public void SimulatedPlaybackFollowsAudioTime()
        {
            // Telefonda olduğu gibi: AudioSource.time ~30 fps adımlarla ilerler, sürücü o zamanı örnekler.
            var timeline = new VisemeTimeline(Cues);
            float audioTime = 0f;
            const float frame = 1f / 30f;
            int lastDominant = -1;
            int changes = 0;
            while (audioTime < 0.75f)
            {
                int dominant = timeline.DominantVisemeAt(audioTime);
                if (dominant != lastDominant)
                {
                    changes++;
                    lastDominant = dominant;
                }
                audioTime += frame;
            }
            Assert.AreEqual(Idx("oh"), timeline.DominantVisemeAt(0.45f));
            Assert.GreaterOrEqual(changes, 4, "Hızlı vizemler de karelere yansımalı");
        }

        [Test]
        public void SampleRejectsTooSmallBuffer()
        {
            var timeline = new VisemeTimeline(Cues);
            Assert.Throws<ArgumentException>(() => timeline.Sample(0f, new float[3]));
            Assert.Throws<ArgumentNullException>(() => timeline.Sample(0f, null));
        }
    }
}
