"""python3 -m unittest discover Tools/visemes"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phoneme_map as M  # noqa: E402
import timeline as T  # noqa: E402


class PhonemeMapTests(unittest.TestCase):
    def test_guide_table_turkmen(self):
        cases = {"p": "PP", "b": "PP", "m": "PP", "f": "FF", "t": "DD", "d": "DD", "l": "DD", "k": "kk",
                 "ɡ": "kk", "h": "kk", "ŋ": "kk", "tʃ": "CH", "dʒ": "CH", "ʃ": "CH", "ʒ": "CH",
                 "n": "nn", "r": "RR", "a": "aa", "æ": "aa", "e": "E", "i": "ih", "ɯ": "ih", "j": "ih",
                 "o": "oh", "ø": "oh", "u": "ou", "y": "ou"}
        for ph, v in cases.items():
            self.assertEqual(M.to_viseme(ph, "tk"), v, ph)

    def test_turkmen_interdental_s_z_map_to_ss(self):
        # Türkmence s/z dişler arası söylenir; kılavuz tablosu bunları SS'ye eşler (TH: "—")
        self.assertEqual(M.to_viseme("θ", "tk"), "SS")
        self.assertEqual(M.to_viseme("ð", "tk"), "SS")
        self.assertEqual(M.to_viseme("θ", "en"), "TH")
        self.assertEqual(M.to_viseme("w", "tk"), "FF")
        self.assertEqual(M.to_viseme("w", "en"), "ou")

    def test_russian_soft_consonants_and_diacritics(self):
        self.assertEqual(M.to_viseme("tʲ", "ru"), "DD")
        self.assertEqual(M.to_viseme("ˈaː", "ru"), "aa")
        self.assertEqual(M.to_viseme("ɕː", "ru"), "CH")
        self.assertEqual(M.to_viseme("ts", "ru"), "SS")
        self.assertEqual(M.to_viseme("ɨ", "ru"), "ih")
        self.assertEqual(M.to_viseme("t͡ʃ", "ru"), "CH")

    def test_unknown_and_empty_are_silence(self):
        self.assertEqual(M.to_viseme("", "tk"), "sil")
        self.assertEqual(M.to_viseme(None, "tk"), "sil")
        self.assertEqual(M.to_viseme("☃", "tk"), "sil")

    def test_all_outputs_are_guide_codes(self):
        for ph in list(M._BASE) + ["θ", "ð", "w"]:
            for lang in ("tk", "ru", "en"):
                self.assertIn(M.to_viseme(ph, lang), M.VISEMES)


class TimelineTests(unittest.TestCase):
    def test_starts_and_ends_with_silence_and_merges(self):
        cues = T.build([(0.1, "s"), (0.2, "a"), (0.25, "a"), (0.4, "m")], 0.6, "tk")
        self.assertEqual(cues[0], {"t": 0.0, "v": "sil"})
        self.assertEqual(cues[-1]["v"], "sil")
        vs = [c["v"] for c in cues]
        self.assertEqual(vs, ["sil", "SS", "aa", "PP", "sil"])

    def test_times_increase(self):
        cues = T.build([(0.0, "p"), (0.03, "a"), (0.05, "t"), (0.2, "i")], 0.5, "tk")
        ts = [c["t"] for c in cues]
        self.assertEqual(ts, sorted(ts))

    def test_short_visemes_merge_but_lip_closure_kept(self):
        cues = T.build([(0.10, "a"), (0.30, "m"), (0.32, "a"), (0.50, "k"), (0.52, "e")], 0.8, "tk")
        vs = [c["v"] for c in cues]
        self.assertIn("PP", vs, "dudak kapanması kaybolmamalı")
        pp = [i for i, c in enumerate(cues) if c["v"] == "PP"][0]
        self.assertGreaterEqual(round(cues[pp + 1]["t"] - cues[pp]["t"], 3), T.MIN_LIPS_CLOSED)

    def test_modifier_only_phoneme_is_ignored_and_blank_is_pause(self):
        cues = T.build([(0.1, "r"), (0.15, "ʲ"), (0.2, "i"), (0.4, ""), (0.9, "a")], 1.2, "ru")
        vs = [c["v"] for c in cues]
        self.assertEqual(vs, ["sil", "RR", "ih", "sil", "aa", "sil"])

    def test_packet_shape(self):
        p = T.packet("x.ogg", [{"t": 0.0, "v": "sil"}])
        self.assertEqual(set(p), {"audio", "visemes", "gestures", "gaze"})


if __name__ == "__main__":
    unittest.main()
