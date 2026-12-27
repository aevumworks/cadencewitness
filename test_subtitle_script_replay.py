import unittest

from subtitle_script_replay import script_status


class ScriptDeclarationTests(unittest.TestCase):
    def test_explicit_script_labels_and_missing_evidence(self):
        self.assertEqual(script_status(["zh-Hans", "zh-Hant"]), "matches")
        self.assertEqual(script_status(["zh-Hant", "zh-Hans"]), "differs")
        self.assertEqual(script_status([None, "zh-Hant"]), "unverified")
        self.assertEqual(script_status([None, None]), "unverified")
        self.assertEqual(script_status(["chi", "chi"]), "differs")
        self.assertEqual(script_status(["zh-Hans"]), "unverified")
