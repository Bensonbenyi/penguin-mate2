from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

try:
    import pandas as pd
except ModuleNotFoundError:  # pragma: no cover - optional dependency in lightweight env
    pd = None

try:
    from services.document_parser import DocumentParseError, parse_tabular_file
except ModuleNotFoundError:  # pragma: no cover - optional dependency in lightweight env
    DocumentParseError = None
    parse_tabular_file = None


@unittest.skipIf(
    pd is None or DocumentParseError is None or parse_tabular_file is None,
    "pandas/openpyxl stack is required for document parser tests",
)
class DocumentParserTests(unittest.TestCase):
    def test_csv_rows_are_converted_to_chunks(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            csv_path = Path(temp_dir) / "contest.csv"
            csv_path.write_text(
                "赛题,截止时间\n"
                "多模态内容理解,2026-05-20 23:59\n"
                "视觉创意生成,2026-05-21 23:59\n",
                encoding="utf-8",
            )

            chunks = parse_tabular_file(csv_path)
            self.assertEqual(len(chunks), 2)
            self.assertEqual(chunks[0].text, "赛题: 多模态内容理解 | 截止时间: 2026-05-20 23:59")
            self.assertEqual(chunks[1].text, "赛题: 视觉创意生成 | 截止时间: 2026-05-21 23:59")

    def test_xlsx_rows_are_converted_to_chunks(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            xlsx_path = Path(temp_dir) / "contest.xlsx"
            dataframe = pd.DataFrame(
                [
                    {"奖项": "一等奖", "奖金": "10000"},
                    {"奖项": "二等奖", "奖金": "5000"},
                ]
            )
            dataframe.to_excel(xlsx_path, index=False)

            chunks = parse_tabular_file(xlsx_path)
            self.assertEqual(len(chunks), 2)
            self.assertEqual(chunks[0].text, "奖项: 一等奖 | 奖金: 10000")
            self.assertEqual(chunks[1].text, "奖项: 二等奖 | 奖金: 5000")

    def test_missing_column_name_raises_error(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            csv_path = Path(temp_dir) / "invalid.csv"
            dataframe = pd.DataFrame([["值1", "值2"]], columns=["", "字段2"])
            dataframe.to_csv(csv_path, index=False, encoding="utf-8")

            with self.assertRaises(DocumentParseError):
                parse_tabular_file(csv_path)


if __name__ == "__main__":
    unittest.main()
