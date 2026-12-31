import unittest
from try_staged_pcm_wav import run
class TrialTests(unittest.TestCase):
    def test_independent_wav_receipt_for_transaction(self):
        r=run()
        self.assertTrue(r["trial_ok"]);self.assertTrue(r["input_references_unchanged"]);self.assertFalse(r["api_called"])
        self.assertEqual(r["case_count"],10)
        self.assertEqual([x["receipt_exit"] for x in r["cases"]],[1,0,0,2,0,0,0,0,0,0])
        self.assertTrue(all(x["temporary_files_removed"] for x in r["cases"]))
if __name__=="__main__":unittest.main()
