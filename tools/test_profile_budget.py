import unittest

from profile_budget import RenderSamples


class RenderSamplesTest(unittest.TestCase):
    def test_no_gap_until_two_active_samples(self):
        for delta in (0, 1, 3):
            with self.subTest(delta=delta):
                samples = RenderSamples(7)
                samples.observe(7 + delta, 60000)
                samples.observe(7 + delta, 120000)
                report = samples.report()
                self.assertEqual(report['completed_renders'], delta)
                self.assertEqual(report['sampled_gap_count'], 0)
                for stat in ('min', 'max', 'mean'):
                    self.assertIsNone(report['sampled_gap_ms_' + stat])

    def test_rollover_counts_all_passes_but_only_one_observation(self):
        samples = RenderSamples(65534)
        for index, value in enumerate((65535, 65535, 2, 3), 1):
            samples.observe(value, index * 60000)
        report = samples.report()
        self.assertEqual(report['completed_renders'], 5)
        self.assertEqual(report['samples_with_multiple_renders'], 1)
        self.assertEqual(report['sampled_gap_count'], 2)
        self.assertEqual(report['sampled_gap_ms_min'], 20)
        self.assertEqual(report['sampled_gap_ms_max'], 40)
        self.assertEqual(report['sampled_gap_ms_mean'], 30)
