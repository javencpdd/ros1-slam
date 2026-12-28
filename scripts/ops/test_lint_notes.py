#!/usr/bin/env python3
"""Regression tests for note health lint metadata parsing."""
from pathlib import Path
import unittest

from lint_notes import document_timestamp, in_current


REPO = Path(__file__).resolve().parents[2]


class DocumentTimestampTest(unittest.TestCase):
    def test_reads_leading_blockquote_metadata(self):
        text = '# Report\n\n> 最新更新时间：2026-12-25。\n\n正文。'
        self.assertEqual(document_timestamp(text), '2026-12-25')

    def test_reads_leading_metadata_using_wei_form(self):
        text = '# Report\n\n> 最新更新时间为 2026-12-25 CST。\n\n正文。'
        self.assertEqual(document_timestamp(text), '2026-12-25')

    def test_reads_document_prefixed_metadata(self):
        text = '# Report\n> 文档最新更新时间：2026-12-25 CST。\n'
        self.assertEqual(document_timestamp(text), '2026-12-25')

    def test_reads_metadata_after_archival_preamble(self):
        page = REPO / 'note/计划书v8.1/21_ros1-slam中心计划书-v8.1.md'
        self.assertEqual(document_timestamp(page.read_text(encoding='utf-8'), str(page.relative_to(REPO))),
                         '2026-11-06')

    def test_reads_index_metadata_after_ledger_preamble(self):
        page = REPO / 'note/进度/01_批次.md'
        self.assertEqual(document_timestamp(page.read_text(encoding='utf-8'),
                                            str(page.relative_to(REPO))), '2026-11-05')

    def test_only_current_plan_is_in_default_scan(self):
        self.assertTrue(in_current('note/计划书v10/24_真机运行与现场联测.md'))
        self.assertFalse(in_current('note/计划书v9.1/README.md'))
        self.assertFalse(in_current('note/计划书v100/README.md'))

    def test_reads_maintenance_entry_metadata_after_scope_preamble(self):
        page = REPO / 'note/开发维护入口.md'
        self.assertEqual(document_timestamp(page.read_text(encoding='utf-8'),
                                           str(page.relative_to(REPO))), '2026-12-28')

    def test_ignores_timestamp_quoted_in_body_table(self):
        text = (
            '# Review report\n\n'
            '## Checks\n\n'
            '| Item | Result |\n'
            '| --- | --- |\n'
            '| Source README date | `> 最新更新时间：2026-12-20 CST。` |\n'
        )
        self.assertIsNone(document_timestamp(text))

    def test_ignores_timestamp_quoted_in_leading_blockquote(self):
        text = (
            '# Review report\n\n'
            '> 引用 README 头部。\n'
            '> 最新更新时间：2026-12-20 CST。\n\n'
            '复核正文。'
        )
        self.assertIsNone(document_timestamp(text))

    def test_ignores_timestamp_in_first_body_section(self):
        text = (
            '# Review report\n\n'
            '## Source excerpt\n'
            '> 最新更新时间：2026-12-20 CST。\n'
        )
        self.assertIsNone(document_timestamp(text))

    def test_ignores_document_prefixed_timestamp_in_quoted_block(self):
        text = '# Report\n> 引用旧文档头部。\n> 文档最新更新时间：2026-12-20 CST\n'
        self.assertIsNone(document_timestamp(text))

    def test_ignores_index_prefixed_timestamp_in_quoted_block(self):
        text = '# Report\n> 引用旧索引头部。\n> 索引最新更新时间为 2026-12-20 CST\n'
        self.assertIsNone(document_timestamp(text))

    def test_ignores_document_timestamp_after_generic_source_preamble(self):
        text = '# Report\n> 出处：下方引用 README 头部。\n> 文档最新更新时间：2026-12-20 CST\n'
        self.assertIsNone(document_timestamp(text))

    def test_ignores_document_timestamp_after_extended_source_preamble(self):
        text = '# Report\n> 出处：本单合并引用 README 头部。\n> 文档最新更新时间：2026-12-20 CST\n'
        self.assertIsNone(document_timestamp(text))

    def test_ignores_index_timestamp_after_generic_usage_preamble(self):
        text = '# Report\n> 用法：引用索引头部作为示例。\n> 索引最新更新时间：2026-12-20 CST\n'
        self.assertIsNone(document_timestamp(text))

    def test_ignores_index_timestamp_after_extended_usage_preamble(self):
        text = '# Report\n> 用法：每项只需填引用索引头部。\n> 索引最新更新时间：2026-12-20 CST\n'
        self.assertIsNone(document_timestamp(text))

    def test_ignores_timestamp_after_unrecognized_ledger_registration(self):
        text = (
            '# Report\n'
            '> （另起句·R999 登记：引用另一份台账的头部。）\n'
            '> 最新更新时间：2026-12-20 CST\n'
        )
        self.assertIsNone(document_timestamp(text))

    def test_reads_timestamp_after_actual_ruling_preamble(self):
        page = REPO / 'note/进度/00_裁定请求单_2026-10-09.md'
        self.assertEqual(document_timestamp(page.read_text(encoding='utf-8'),
                                           str(page.relative_to(REPO))), '2026-11-05')

    def test_ignores_extended_preamble_for_unknown_document_path(self):
        text = (
            '# Report\n'
            '> 出处：本单合并 [旧README](README.md) 的原始顶部片段，供对照。\n'
            '> 文档最新更新时间：2026-12-20 CST\n'
        )
        self.assertIsNone(document_timestamp(text, 'note/report.md'))

    def test_ignores_maintenance_preamble_for_unknown_document_path(self):
        text = (
            '# Report\n'
            '> 本页只解决“如何阅读引用”。\n'
            '> 系统是什么见[旧 README](README.md)。\n'
            '> 最新更新时间：2026-12-20 CST\n'
        )
        self.assertIsNone(document_timestamp(text, 'note/report.md'))

    def test_ignores_archival_quote_for_unknown_document_path(self):
        text = (
            '# Report\n\n'
            '> 2026-11-30 CST 历史规划归档。以下正文保留 v8.1 时点的工作安排与判据。\n'
            '> 最新更新时间：2026-12-20 CST\n'
        )
        self.assertIsNone(document_timestamp(text, 'note/report.md'))

    def test_rejects_extended_exception_preamble_at_known_path(self):
        page = REPO / 'note/开发维护入口.md'
        text = page.read_text(encoding='utf-8').replace(
            '> 本页只解决「怎么动手」：构建、启动、调试、测试、门禁、操作规范。',
            '> 本页只解决「怎么动手」：构建、启动、调试、测试、门禁、操作规范。引用旧文档。',
        )
        self.assertIsNone(document_timestamp(text, str(page.relative_to(REPO))))

    def test_rejects_second_heading_before_generic_timestamp(self):
        text = '# Report\n# Quoted report title\n> 最新更新时间：2026-12-20 CST\n'
        self.assertIsNone(document_timestamp(text, 'note/report.md'))

    def test_ignores_archive_preamble_in_quoted_block(self):
        text = (
            '# Report\n'
            '> 引用归档文档头部。\n'
            '> 2026-11-30 CST 历史规划归档。以下正文保留旧版。\n'
            '> 最新更新时间：2026-12-20 CST\n'
        )
        self.assertIsNone(document_timestamp(text))

    def test_rejects_date_with_extra_digit(self):
        text = '# Report\n> 最新更新时间：2026-12-250 CST。\n'
        self.assertIsNone(document_timestamp(text))

    def test_rejects_date_with_trailing_word(self):
        text = '# Report\n> 最新更新时间：2026-12-25oops\n'
        self.assertIsNone(document_timestamp(text))

    def test_rejects_impossible_calendar_date(self):
        text = '# Report\n> 最新更新时间：2026-99-99\n'
        self.assertIsNone(document_timestamp(text))

    def test_docker_l1_report_has_no_own_update_stamp(self):
        report = REPO / (
            'note/进度/00_专题/00_v9.1_DOCKER_README_REFRESH_2026-12-20/'
            'L1_独立复核报告.md'
        )
        self.assertIsNone(document_timestamp(report.read_text(encoding='utf-8')))


if __name__ == '__main__':
    unittest.main()
