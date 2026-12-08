using System.Collections;
using System.Linq;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

namespace UmmanMekdep.Teacher.Tests
{
    /// <summary>
    /// Paketteki "audio" alanından ses yükleme: adres çözümü (StreamingAssets, Android jar:, URL) ve
    /// StreamingAssets/TeacherPackets'teki test paketlerinin (.ogg + JSON) gerçekten yüklenmesi.
    /// </summary>
    public class TeacherAudioLoaderTests
    {
        private const string Packets = "TeacherPackets";

        [Test]
        public void ResolveUri_StreamingAssets_Unix()
        {
            Assert.AreEqual("file:///proj/Assets/StreamingAssets/reply_0412.ogg",
                TeacherAudioLoader.ResolveUri("reply_0412.ogg", null, "/proj/Assets/StreamingAssets"));
        }

        [Test]
        public void ResolveUri_StreamingAssets_Windows()
        {
            Assert.AreEqual("file:///C:/Proj/Assets/StreamingAssets/sub/x.ogg",
                TeacherAudioLoader.ResolveUri("sub\\x.ogg", null, "C:\\Proj\\Assets\\StreamingAssets"));
        }

        [Test]
        public void ResolveUri_StreamingAssets_AndroidJar()
        {
            Assert.AreEqual("jar:file:///data/app/x/base.apk!/assets/ses%20dosyasi.ogg",
                TeacherAudioLoader.ResolveUri("ses dosyasi.ogg", null, "jar:file:///data/app/x/base.apk!/assets"));
        }

        [Test]
        public void ResolveUri_BaseUrl()
        {
            Assert.AreEqual("https://srv.example/audio/reply.ogg", TeacherAudioLoader.ResolveUri("reply.ogg", "https://srv.example/audio/"));
            Assert.AreEqual("https://srv.example/audio/reply.ogg", TeacherAudioLoader.ResolveUri("reply.ogg", "https://srv.example/audio"));
            Assert.AreEqual("https://srv.example/a/b%C3%BC.ogg", TeacherAudioLoader.ResolveUri("/b\u00fc.ogg", "https://srv.example/a"));
        }

        [Test]
        public void ResolveUri_AbsoluteIsUnchanged()
        {
            Assert.AreEqual("https://cdn.example/r/1.ogg?sig=abc", TeacherAudioLoader.ResolveUri("https://cdn.example/r/1.ogg?sig=abc", "https://other/"));
            Assert.AreEqual("file:///tmp/a.ogg", TeacherAudioLoader.ResolveUri("file:///tmp/a.ogg"));
            Assert.IsTrue(TeacherAudioLoader.HasScheme("jar:file:///x.apk!/assets"));
            Assert.IsFalse(TeacherAudioLoader.HasScheme("reply_0412.ogg"));
            Assert.IsFalse(TeacherAudioLoader.HasScheme("dir/a://b.ogg"));
        }

        [Test]
        public void ResolveUri_EmptyIsNull()
        {
            Assert.IsNull(TeacherAudioLoader.ResolveUri(null));
            Assert.IsNull(TeacherAudioLoader.ResolveUri("  "));
        }

        [Test]
        public void AudioType_FromExtension()
        {
            Assert.AreEqual(AudioType.OGGVORBIS, TeacherAudioLoader.AudioTypeFor("https://x/reply.OGG?t=1"));
            Assert.AreEqual(AudioType.WAV, TeacherAudioLoader.AudioTypeFor("file:///a/b.wav"));
            Assert.AreEqual(AudioType.MPEG, TeacherAudioLoader.AudioTypeFor("b.mp3"));
            Assert.AreEqual(AudioType.UNKNOWN, TeacherAudioLoader.AudioTypeFor("b.bin"));
            Assert.AreEqual("a b.ogg", TeacherAudioLoader.FileName("https://x/y/a%20b.ogg?q=1"));
        }

        /// <summary>Eşyordamı düzenleme modu test çalıştırıcısında adım adım ilerletir.</summary>
        private static IEnumerator Run(IEnumerator routine)
        {
            while (routine.MoveNext())
            {
                yield return routine.Current;
            }
        }

        [UnityTest]
        public IEnumerator Load_StreamingAssetsOgg()
        {
            TeacherAudioLoader.ClearCache();
            string uri = TeacherAudioLoader.ResolveUri(Packets + "/salam_tk.ogg");
            AudioClip clip = null;
            string error = null;
            yield return Run(TeacherAudioLoader.Load(uri, c => clip = c, e => error = e));
            Assert.IsNull(error, error);
            Assert.IsNotNull(clip);
            Assert.AreEqual(1, clip.channels);
            Assert.AreEqual(22050, clip.frequency);
            Assert.AreEqual(3.0f, clip.length, 0.1f, "salam_tk.ogg süresi");
            Assert.AreEqual("salam_tk.ogg", clip.name);
            Assert.AreSame(clip, TeacherAudioLoader.Cached(uri), "önbelleğe alınmadı");

            AudioClip again = null;
            yield return Run(TeacherAudioLoader.Load(uri, c => again = c));
            Assert.AreSame(clip, again, "ikinci yükleme önbellekten gelmeli");
            TeacherAudioLoader.ClearCache();
            Object.DestroyImmediate(clip);
        }

        [UnityTest]
        public IEnumerator Load_MissingFileReportsError()
        {
            string uri = TeacherAudioLoader.ResolveUri(Packets + "/yok_boyle_bir_ses.ogg");
            AudioClip clip = null;
            string error = null;
            yield return Run(TeacherAudioLoader.Load(uri, c => clip = c, e => error = e));
            Assert.IsNull(clip);
            Assert.IsNotNull(error);
        }

        [UnityTest]
        public IEnumerator TestPackets_ParseAndMatchTheirAudio([Values("salam_tk", "privet_ru")] string name)
        {
            string json = null;
            yield return Run(TeacherAudioLoader.LoadText(TeacherAudioLoader.ResolveUri(Packets + "/" + name + ".json"), t => json = t));
            Assert.IsNotNull(json, name + ".json yüklenemedi");
            PacketParseResult result = PacketParser.Parse(json);
            Assert.IsTrue(result.Success, result.Error);
            Assert.IsEmpty(result.Warnings, string.Join("; ", result.Warnings));
            TeacherPacket p = result.Packet;
            Assert.AreEqual(name + ".ogg", p.audio);
            Assert.That(p.gestures.Select(g => g.g), Is.All.Matches<string>(TeacherNames.IsCueGesture));
            Assert.That(p.gaze.Select(g => g.to), Is.All.Matches<string>(TeacherNames.IsGazeTarget));

            AudioClip clip = null;
            yield return Run(TeacherAudioLoader.Load(TeacherAudioLoader.ResolveUri(Packets + "/" + p.audio), c => clip = c));
            Assert.IsNotNull(clip);
            float last = p.visemes.Last().t;
            Assert.AreEqual("sil", p.visemes.Last().v);
            Assert.AreEqual(clip.length, last, 0.15f, "son vizem sesin sonunda olmalı");
            TeacherAudioLoader.ClearCache();
            Object.DestroyImmediate(clip);
        }
    }
}
