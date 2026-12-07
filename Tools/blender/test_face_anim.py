"""python3 -m unittest discover -s Tools/blender -p 'test_*.py'

Konuşma videosunda göz kırpma iki gözde aynı anda olmalı (Unity'deki BlinkControllerTests'in eşi).
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_anim as FA  # noqa: E402


class BlinkTests(unittest.TestCase):
    def test_apply_blink_writes_both_eyes(self):
        for w in (0.0, 0.3, 1.0):
            d = FA.apply_blink({}, w)
            self.assertEqual(d["eyeBlinkLeft"], w)
            self.assertEqual(d["eyeBlinkRight"], w)

    def test_every_video_frame_has_equal_eyes(self):
        times = FA.blink_times(20.0)
        self.assertGreater(len(times), 3)
        closed = 0
        for f in range(20 * 100):     # 100 fps örnekleme, 25 fps videodan daha sık
            t = f / 100.0
            d = FA.apply_blink({"viseme_aa": 0.5}, FA.blink_weight(t, times))
            self.assertEqual(d["eyeBlinkLeft"], d["eyeBlinkRight"], "t=%.2f" % t)
            closed += d["eyeBlinkLeft"] > 0.99
        self.assertGreater(closed, 0, "kırpmada iki göz de tam kapanmalı")

    def test_curve_matches_unity(self):
        # BlinkController.BlinkCurve: hızlanarak kapanır, bekler, yumuşak açılır
        self.assertEqual(FA.blink_curve(0.0), 0.0)
        self.assertAlmostEqual(FA.blink_curve(0.03), 0.25)
        self.assertEqual(FA.blink_curve(0.075), 1.0)
        self.assertAlmostEqual(FA.blink_curve(0.09 + 0.06), 0.5)
        self.assertEqual(FA.blink_curve(0.25), 0.0)

    def test_video_script_sets_blink_only_through_apply_blink(self):
        src = open(os.path.join(HERE, "speech_video.py"), encoding="utf-8").read()
        self.assertIn("FA.apply_blink(", src)
        self.assertIsNone(re.search(r'\[\s*"eyeBlink(Left|Right)"\s*\]\s*=', src),
                          "speech_video.py göz kırpmayı tek göze ayrı ayrı yazmamalı")


if __name__ == "__main__":
    unittest.main()
