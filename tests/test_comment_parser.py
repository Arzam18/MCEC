import unittest

from mcec_common import parse_comment_metrics, parse_engine_comment_compat


class CommentParserTests(unittest.TestCase):
    def test_new_format(self):
        parsed = parse_comment_metrics(
            "+6.83 d13/18 n45k 115knps clk9.3 t0.40 50...Kc5 51.Kh3"
        )
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.evaluation, 6.83)
        self.assertEqual(parsed.depth, 13)
        self.assertEqual(parsed.seldepth, 18)
        self.assertEqual(parsed.nodes, 45000)
        self.assertEqual(parsed.nps, 115000)
        self.assertEqual(parsed.clock, 9.3)
        self.assertEqual(parsed.time_seconds, 0.40)
        self.assertEqual(parsed.pv, "50...Kc5 51.Kh3")

    def test_legacy_format(self):
        self.assertEqual(
            parse_engine_comment_compat("[13] +6.83 0.40s 115knps"),
            (13, 0.40, 115.0),
        )

    def test_legacy_milliseconds_and_meganps(self):
        self.assertEqual(
            parse_engine_comment_compat("[25] mate 3 120ms 1.2Mnps"),
            (25, 0.12, 1200.0),
        )


if __name__ == "__main__":
    unittest.main()
