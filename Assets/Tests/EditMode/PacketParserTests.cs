using System.Globalization;
using System.Linq;
using NUnit.Framework;

namespace UmmanMekdep.Teacher.Tests
{
    public class PacketParserTests
    {
        private const string ExamplePacket =
            "{\"audio\":\"reply_0412.ogg\"," +
            " \"visemes\":[{\"t\":0.00,\"v\":\"sil\"},{\"t\":0.08,\"v\":\"SS\"},{\"t\":0.15,\"v\":\"aa\"}]," +
            " \"gestures\":[{\"t\":0.0,\"g\":\"greet\"},{\"t\":2.4,\"g\":\"point_board\"}]," +
            " \"gaze\":[{\"t\":2.3,\"to\":\"board\"},{\"t\":4.0,\"to\":\"student\"}]}";

        [Test]
        public void ParsesExamplePacketFromSpec()
        {
            PacketParseResult result = PacketParser.Parse(ExamplePacket);

            Assert.IsTrue(result.Success, result.Error);
            CollectionAssert.IsEmpty(result.Warnings);

            TeacherPacket p = result.Packet;
            Assert.AreEqual("reply_0412.ogg", p.audio);

            Assert.AreEqual(3, p.visemes.Length);
            Assert.AreEqual(0.00f, p.visemes[0].t, 1e-6f);
            Assert.AreEqual("sil", p.visemes[0].v);
            Assert.AreEqual(0.08f, p.visemes[1].t, 1e-6f);
            Assert.AreEqual("SS", p.visemes[1].v);
            Assert.AreEqual(0.15f, p.visemes[2].t, 1e-6f);
            Assert.AreEqual("aa", p.visemes[2].v);

            Assert.AreEqual(2, p.gestures.Length);
            Assert.AreEqual("greet", p.gestures[0].g);
            Assert.AreEqual(2.4f, p.gestures[1].t, 1e-6f);
            Assert.AreEqual("point_board", p.gestures[1].g);

            Assert.AreEqual(2, p.gaze.Length);
            Assert.AreEqual(2.3f, p.gaze[0].t, 1e-6f);
            Assert.AreEqual("board", p.gaze[0].to);
            Assert.AreEqual("student", p.gaze[1].to);
        }

        [TestCase(null)]
        [TestCase("")]
        [TestCase("   ")]
        public void EmptyInputFails(string json)
        {
            PacketParseResult result = PacketParser.Parse(json);
            Assert.IsFalse(result.Success);
            Assert.IsNull(result.Packet);
            Assert.IsNotEmpty(result.Error);
        }

        [TestCase("{\"audio\":")]
        [TestCase("not json")]
        [TestCase("{\"visemes\":[{\"t\":0.0,\"v\":\"aa\"}")]
        public void MalformedJsonFailsWithoutThrowing(string json)
        {
            PacketParseResult result = null;
            Assert.DoesNotThrow(() => result = PacketParser.Parse(json));
            Assert.IsFalse(result.Success);
            Assert.IsNotEmpty(result.Error);
        }

        [Test]
        public void MissingListsBecomeEmptyAndMissingAudioWarns()
        {
            PacketParseResult result = PacketParser.Parse("{}");

            Assert.IsTrue(result.Success);
            Assert.IsNotNull(result.Packet.visemes);
            Assert.IsNotNull(result.Packet.gestures);
            Assert.IsNotNull(result.Packet.gaze);
            Assert.AreEqual(0, result.Packet.visemes.Length);
            Assert.AreEqual(0, result.Packet.gestures.Length);
            Assert.AreEqual(0, result.Packet.gaze.Length);
            Assert.IsTrue(result.Warnings.Any(w => w.Contains("audio")));
        }

        [Test]
        public void AllFifteenVisemeCodesAreAcceptedAsIs()
        {
            string items = string.Join(",", TeacherNames.VisemeCodes.Select((c, i) => $"{{\"t\":{(i * 0.1f).ToString("0.0", CultureInfo.InvariantCulture)},\"v\":\"{c}\"}}"));
            PacketParseResult result = PacketParser.Parse("{\"audio\":\"a.ogg\",\"visemes\":[" + items + "]}");

            Assert.IsTrue(result.Success);
            CollectionAssert.IsEmpty(result.Warnings);
            CollectionAssert.AreEqual(TeacherNames.VisemeCodes, result.Packet.visemes.Select(v => v.v).ToArray());
        }

        [Test]
        public void UnknownVisemeBecomesSilenceAndKeepsTiming()
        {
            PacketParseResult result = PacketParser.Parse(
                "{\"audio\":\"a.ogg\",\"visemes\":[{\"t\":0.0,\"v\":\"aa\"},{\"t\":0.2,\"v\":\"zz\"},{\"t\":0.3,\"v\":\"oh\"}]}");

            Assert.IsTrue(result.Success);
            Assert.AreEqual(3, result.Packet.visemes.Length);
            Assert.AreEqual("sil", result.Packet.visemes[1].v);
            Assert.AreEqual(0.2f, result.Packet.visemes[1].t, 1e-6f);
            Assert.IsTrue(result.Warnings.Any(w => w.Contains("zz")));
        }

        [Test]
        public void WrongCaseVisemeIsCorrected()
        {
            PacketParseResult result = PacketParser.Parse(
                "{\"audio\":\"a.ogg\",\"visemes\":[{\"t\":0.0,\"v\":\"AA\"},{\"t\":0.1,\"v\":\"pp\"},{\"t\":0.2,\"v\":\"KK\"}]}");

            Assert.IsTrue(result.Success);
            CollectionAssert.AreEqual(new[] { "aa", "PP", "kk" }, result.Packet.visemes.Select(v => v.v).ToArray());
            Assert.AreEqual(3, result.Warnings.Count);
        }

        [Test]
        public void UnsortedCuesAreSortedStably()
        {
            PacketParseResult result = PacketParser.Parse(
                "{\"audio\":\"a.ogg\",\"visemes\":[" +
                "{\"t\":0.30,\"v\":\"oh\"},{\"t\":0.10,\"v\":\"aa\"},{\"t\":0.10,\"v\":\"E\"},{\"t\":0.00,\"v\":\"sil\"}]," +
                "\"gaze\":[{\"t\":4.0,\"to\":\"student\"},{\"t\":2.3,\"to\":\"board\"}]}");

            Assert.IsTrue(result.Success);
            CollectionAssert.AreEqual(new[] { "sil", "aa", "E", "oh" }, result.Packet.visemes.Select(v => v.v).ToArray());
            CollectionAssert.AreEqual(new[] { "board", "student" }, result.Packet.gaze.Select(g => g.to).ToArray());
            Assert.IsTrue(result.Warnings.Any(w => w.StartsWith("visemes")));
            Assert.IsTrue(result.Warnings.Any(w => w.StartsWith("gaze")));
        }

        [Test]
        public void NegativeTimesAreDropped()
        {
            PacketParseResult result = PacketParser.Parse(
                "{\"audio\":\"a.ogg\",\"visemes\":[{\"t\":-0.5,\"v\":\"aa\"},{\"t\":0.1,\"v\":\"oh\"}]," +
                "\"gestures\":[{\"t\":-1,\"g\":\"nod\"}],\"gaze\":[{\"t\":-2,\"to\":\"board\"}]}");

            Assert.IsTrue(result.Success);
            Assert.AreEqual(1, result.Packet.visemes.Length);
            Assert.AreEqual("oh", result.Packet.visemes[0].v);
            Assert.AreEqual(0, result.Packet.gestures.Length);
            Assert.AreEqual(0, result.Packet.gaze.Length);
            Assert.AreEqual(3, result.Warnings.Count);
        }

        [Test]
        public void UnknownAndAutomaticGesturesAreDropped()
        {
            PacketParseResult result = PacketParser.Parse(
                "{\"audio\":\"a.ogg\",\"gestures\":[" +
                "{\"t\":0.0,\"g\":\"greet\"},{\"t\":0.5,\"g\":\"dance\"},{\"t\":1.0,\"g\":\"talk_1\"}," +
                "{\"t\":1.5,\"g\":\"idle_breathe\"},{\"t\":2.0,\"g\":\"praise\"}]}");

            Assert.IsTrue(result.Success);
            CollectionAssert.AreEqual(new[] { "greet", "praise" }, result.Packet.gestures.Select(g => g.g).ToArray());
            Assert.AreEqual(3, result.Warnings.Count);
        }

        [Test]
        public void AllCueGesturesAreAccepted()
        {
            string items = string.Join(",", TeacherNames.CueGestures.Select((g, i) => $"{{\"t\":{i}.0,\"g\":\"{g}\"}}"));
            PacketParseResult result = PacketParser.Parse("{\"audio\":\"a.ogg\",\"gestures\":[" + items + "]}");

            Assert.IsTrue(result.Success);
            CollectionAssert.IsEmpty(result.Warnings);
            Assert.AreEqual(TeacherNames.CueGestures.Length, result.Packet.gestures.Length);
        }

        [Test]
        public void UnknownGazeTargetIsDropped()
        {
            PacketParseResult result = PacketParser.Parse(
                "{\"audio\":\"a.ogg\",\"gaze\":[{\"t\":0.0,\"to\":\"window\"},{\"t\":1.0,\"to\":\"board\"}]}");

            Assert.IsTrue(result.Success);
            Assert.AreEqual(1, result.Packet.gaze.Length);
            Assert.AreEqual("board", result.Packet.gaze[0].to);
            Assert.AreEqual(1, result.Warnings.Count);
        }

        [Test]
        public void ExtraFieldsAreIgnored()
        {
            PacketParseResult result = PacketParser.Parse(
                "{\"audio\":\"a.ogg\",\"lang\":\"tk\",\"visemes\":[{\"t\":0.0,\"v\":\"aa\",\"w\":0.7}]}");

            Assert.IsTrue(result.Success);
            Assert.AreEqual(1, result.Packet.visemes.Length);
            CollectionAssert.IsEmpty(result.Warnings);
        }
    }
}
