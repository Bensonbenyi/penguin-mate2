from __future__ import annotations

import unittest

from services.embedding import EmbeddingError, EmbeddingService, HashEmbeddingProvider


class EmbeddingServiceTests(unittest.TestCase):
    def test_same_text_returns_consistent_dimensions(self) -> None:
        service = EmbeddingService(provider=HashEmbeddingProvider(dimension=64), model_name="hash-dev")
        first = service.embed_text("作品提交截止时间")
        second = service.embed_text("作品提交截止时间")

        self.assertEqual(len(first), len(second))
        self.assertEqual(first, second)

    def test_invalid_input_raises_traceable_error(self) -> None:
        service = EmbeddingService(provider=HashEmbeddingProvider(), model_name="hash-dev")
        with self.assertRaises(EmbeddingError):
            service.embed_text("  ")


if __name__ == "__main__":
    unittest.main()
