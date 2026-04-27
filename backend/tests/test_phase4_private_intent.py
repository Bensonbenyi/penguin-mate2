from __future__ import annotations

import unittest

from services.intent import PrivateIntentService, RuleBasedPrivateIntentProvider


class PrivateIntentPhase4Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.service = PrivateIntentService(provider=RuleBasedPrivateIntentProvider())

    def test_supplement_text_is_classified_as_supplement(self) -> None:
        intent = self.service.classify_admin_private_message(
            message="在大赛群补充：一等奖奖金10000元。",
            has_file=False,
        )
        self.assertEqual(intent, "SUPPLEMENT")

    def test_answer_text_is_classified_as_answer(self) -> None:
        intent = self.service.classify_admin_private_message(
            message="一等奖10000元，二等奖5000元，三等奖2000元。",
            has_file=False,
        )
        self.assertEqual(intent, "ANSWER")

    def test_small_talk_is_classified_as_other(self) -> None:
        intent = self.service.classify_admin_private_message(
            message="辛苦啦，先这样吧",
            has_file=False,
        )
        self.assertEqual(intent, "OTHER")

    def test_file_upload_is_forced_to_supplement(self) -> None:
        intent = self.service.classify_admin_private_message(
            message="",
            has_file=True,
        )
        self.assertEqual(intent, "SUPPLEMENT")


if __name__ == "__main__":
    unittest.main()

