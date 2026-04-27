from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from services.knowledge_base import KnowledgeBase
from services.runtime import ingest_preset_if_needed


class SQLiteKnowledgeBaseTests(unittest.TestCase):
    def test_sqlite_records_are_persistent(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "app.db"
            kb_first = KnowledgeBase(database_path=database_path)
            self.assertTrue(kb_first.is_empty())

            kb_first.add_records(
                ids=["preset_0"],
                documents=["赛题方向: 多模态内容理解"],
                metadatas=[{"source": "preset", "filename": "contest_info.csv", "uploaded_at": "2026-04-27T10:00:00+00:00"}],
            )
            self.assertEqual(kb_first.count(), 1)

            kb_second = KnowledgeBase(database_path=database_path)
            self.assertEqual(kb_second.count(), 1)
            self.assertEqual(kb_second.list_records(limit=10)[0].document, "赛题方向: 多模态内容理解")

    def test_preset_import_only_runs_when_database_is_empty(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "app.db"
            preset_path = Path(temp_dir) / "contest_info.csv"
            preset_path.write_text(
                "字段,值\n"
                "作品提交截止时间,2026-05-20 23:59\n"
                "赛题方向,多模态内容理解\n",
                encoding="utf-8",
            )

            knowledge_base = KnowledgeBase(database_path=database_path)

            imported_rows = ingest_preset_if_needed(
                knowledge_base=knowledge_base,
                preset_path=preset_path,
            )
            self.assertEqual(imported_rows, 2)
            self.assertEqual(knowledge_base.count(), 2)

            skipped_rows = ingest_preset_if_needed(
                knowledge_base=knowledge_base,
                preset_path=preset_path,
            )
            self.assertEqual(skipped_rows, 0)
            self.assertEqual(knowledge_base.count(), 2)

            missing_rows = ingest_preset_if_needed(
                knowledge_base=KnowledgeBase(database_path=Path(temp_dir) / "other.db"),
                preset_path=Path(temp_dir) / "missing.csv",
            )
            self.assertEqual(missing_rows, 0)


if __name__ == "__main__":
    unittest.main()
