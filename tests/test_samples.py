# SPDX-FileCopyrightText: 2026 Fernando Paladini
# SPDX-License-Identifier: GPL-3.0-or-later

"""Tests for the --samples option and dry-run report sample display."""

import io
from unittest.mock import patch

from rich.console import Console

from git_translate_commits import reporter
from git_translate_commits.models import Config, RewriteReport, TranslationResult


def test_dry_run_samples_defaults_to_10():
    config = Config(lang="en")
    assert config.dry_run is False
    assert config.dry_run_samples == 10

    config = Config(lang="en", dry_run=True, dry_run_samples=25)
    assert config.dry_run_samples == 25


def _report_with_translations(count: int) -> RewriteReport:
    return RewriteReport(
        target_language="en",
        branches_processed=["main"],
        total_commits_scanned=count,
        already_in_target_language=0,
        translated_count=count,
        skipped_neutral=0,
        translations=[
            TranslationResult(
                original_hash=f"{i:07d}00000000000000000000000000000000000000"[:40],
                original_message=f"docs: mensaje {i}",
                translated_message=f"docs: message {i}",
                detected_language="es",
                was_translated=True,
            )
            for i in range(count)
        ],
    )


def _capture_dry_run(report: RewriteReport, max_samples: int) -> str:
    buffer = io.StringIO()
    fake_console = Console(file=buffer, width=200)
    with patch.object(reporter, "console", fake_console):
        reporter.print_dry_run_report(report, max_samples=max_samples)
    return buffer.getvalue()


def test_dry_run_report_shows_requested_number_of_samples():
    out = _capture_dry_run(_report_with_translations(12), max_samples=3)
    assert out.count("message ") == 3
    assert "(9 more)" in out


def test_dry_run_report_default_is_10_samples():
    out = _capture_dry_run(_report_with_translations(12), max_samples=10)
    assert out.count("message ") == 10
    assert "(2 more)" in out


def test_dry_run_report_with_more_samples_than_translations():
    out = _capture_dry_run(_report_with_translations(5), max_samples=99)
    assert out.count("message ") == 5
    assert "(0 more)" not in out
    assert "more)" not in out


def test_dry_run_report_zero_samples_hides_section():
    out = _capture_dry_run(_report_with_translations(12), max_samples=0)
    assert "Sample translations:" not in out
