import unittest
from try_wav_delivery import trial
class WavDeliveryTrialTests(unittest.TestCase):
    def test_portable_trial(self):
        report=trial()
        self.assertTrue(report["trial_ok"])
        self.assertEqual(report["case_count"],8)
        self.assertEqual([r["exit"] for r in report["cases"]],[0,1,1,1,1,2,2,2])
        self.assertEqual(sum(r["exact_mono_sample_repeat"] is True for r in report["cases"]),1)
if __name__=="__main__":unittest.main()
