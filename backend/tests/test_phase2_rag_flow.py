from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from services.embedding import EmbeddingService, HashEmbeddingProvider
from services.knowledge_base import KnowledgeBase
from services.pipeline import GroupMessagePipeline
from services.rag_engine import RagEngine

try:
    from services.runtime import ingest_preset_if_needed
except ModuleNotFoundError:
    ingest_preset_if_needed = None


def _has_chromadb() -> bool:
    try:
        import chromadb  # noqa: F401
    except ModuleNotFoundError:
        return False
    return True


CHROMADB_AVAILABLE = _has_chromadb()
RUNTIME_AVAILABLE = ingest_preset_if_needed is not None


class StaticEmbeddingProvider:
    def __init__(self, vectors: dict[str, list[float]]) -> None:
        self._vectors = vectors

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vectors[text] for text in texts]


class FakeIntentService:
    def classify_group_message(self, *, message: str) -> str:
        return "A"


class FakeAnswerService:
    def generate(self, *, question: str, retrieval_items: list) -> object:
        class _Result:
            answer = "根据大赛规则，示例答案"
            confidence = 0.8

        return _Result()


@unittest.skipUnless(CHROMADB_AVAILABLE and RUNTIME_AVAILABLE, "phase2 integration dependencies are required")
class RagFlowTests(unittest.TestCase):
    def test_chromadb_collection_is_created_and_reused(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            persist_path = Path(temp_dir) / "chroma"
            kb_first = KnowledgeBase(persist_directory=persist_path, collection_name="knowledge_base")
            self.assertTrue(kb_first.is_empty())

            kb_first.upsert(
                ids=["preset_0"],
                documents=["赛题方向: 多模态内容理解"],
                embeddings=[[1.0, 0.0, 0.0]],
                metadatas=[{"source": "preset"}],
            )
            self.assertEqual(kb_first.count(), 1)

            kb_second = KnowledgeBase(persist_directory=persist_path, collection_name="knowledge_base")
            self.assertEqual(kb_second.count(), 1)

    def test_preset_import_only_runs_when_collection_is_empty(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            persist_path = Path(temp_dir) / "chroma"
            preset_path = Path(temp_dir) / "contest_info.csv"
            preset_path.write_text(
                "字段,值\n"
                "作品提交截止时间,2026-05-20 23:59\n"
                "赛题方向,多模态内容理解\n",
                encoding="utf-8",
            )

            knowledge_base = KnowledgeBase(persist_directory=persist_path, collection_name="knowledge_base")
            embedding_service = EmbeddingService(provider=HashEmbeddingProvider(), model_name="hash-dev")

            imported_rows = ingest_preset_if_needed(
                knowledge_base=knowledge_base,
                embedding_service=embedding_service,
                preset_path=preset_path,
            )
            self.assertEqual(imported_rows, 2)
            self.assertEqual(knowledge_base.count(), 2)

            skipped_rows = ingest_preset_if_needed(
                knowledge_base=knowledge_base,
                embedding_service=embedding_service,
                preset_path=preset_path,
            )
            self.assertEqual(skipped_rows, 0)
            self.assertEqual(knowledge_base.count(), 2)

            missing_rows = ingest_preset_if_needed(
                knowledge_base=KnowledgeBase(
                    persist_directory=Path(temp_dir) / "other_chroma",
                    collection_name="knowledge_base",
                ),
                embedding_service=embedding_service,
                preset_path=Path(temp_dir) / "missing.csv",
            )
            self.assertEqual(missing_rows, 0)

    def test_retrieval_order_and_prefilter_threshold_behavior(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            persist_path = Path(temp_dir) / "chroma"
            knowledge_base = KnowledgeBase(persist_directory=persist_path, collection_name="knowledge_base")
            knowledge_base.upsert(
                ids=["doc_1", "doc_2", "doc_3"],
                documents=[
                    "作品提交截止时间: 2026-05-20 23:59",
                    "报名截止时间: 2026-05-01 23:59",
                    "天气讨论: 今天下雨",
                ],
                embeddings=[
                    [1.0, 0.0, 0.0],
                    [0.8, 0.2, 0.0],
                    [0.0, 1.0, 0.0],
                ],
                metadatas=[
                    {"source": "preset"},
                    {"source": "preset"},
                    {"source": "preset"},
                ],
            )

            embedding_service = EmbeddingService(
                provider=StaticEmbeddingProvider(
                    {
                        "相关问题": [1.0, 0.0, 0.0],
                        "无关问题": [0.0, 0.0, 1.0],
                    }
                ),
                model_name="static-test",
            )
            rag_engine = RagEngine(knowledge_base=knowledge_base, embedding_service=embedding_service)

            retrieval = rag_engine.retrieve(query="相关问题", top_k=3)
            self.assertEqual(len(retrieval), 3)
            self.assertGreaterEqual(retrieval[0].score, retrieval[1].score)
            self.assertGreaterEqual(retrieval[1].score, retrieval[2].score)

            pipeline = GroupMessagePipeline(
                rag_engine=rag_engine,
                intent_service=FakeIntentService(),
                answer_service=FakeAnswerService(),
                prefilter_top_k=1,
                prefilter_threshold=0.4,
                retrieval_top_k=3,
            )
            related_result = pipeline.process(message="相关问题")
            unrelated_result = pipeline.process(message="无关问题")

            self.assertTrue(related_result.prefilter_passed)
            self.assertTrue(related_result.next_stage_entered)
            self.assertFalse(unrelated_result.prefilter_passed)
            self.assertFalse(unrelated_result.next_stage_entered)


if __name__ == "__main__":
    unittest.main()
