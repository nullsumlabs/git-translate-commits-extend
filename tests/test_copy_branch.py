"""Tests for the --copy-branch-suffix feature (translating a branch copy)."""

import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from git_translate_commits.git_reader import GitReader, GitReaderError
from git_translate_commits.models import Config, TranslationResult
from git_translate_commits.pipeline import PipelineError, _create_branch_copies
from git_translate_commits.rewriter import GitRewriter


def _make_config(**overrides) -> Config:
    defaults: dict = {"lang": "en"}
    defaults.update(overrides)
    return Config(**defaults)


def _make_translations() -> list[TranslationResult]:
    return [
        TranslationResult(
            original_hash="abc123",
            original_message="adicionar login",
            translated_message="add login",
            detected_language="pt",
            was_translated=True,
        ),
    ]


class TestCreateBranchCopies:
    def test_creates_a_copy_of_each_branch(self):
        reader = MagicMock()
        reader.branch_exists.return_value = False
        reader.get_current_branch.return_value = "main"

        config = _make_config(copy_branch_suffix="-english")
        copies = _create_branch_copies(reader, ["main"], config)

        assert copies == ["main-english"]
        reader.create_branch_copy.assert_called_once_with("main-english", "main")

    def test_checks_out_the_copy_of_the_current_branch(self):
        reader = MagicMock()
        reader.branch_exists.return_value = False
        reader.get_current_branch.return_value = "main"

        config = _make_config(copy_branch_suffix="-english")
        copies = _create_branch_copies(reader, ["main"], config)

        reader.checkout.assert_called_once_with("main-english")
        assert copies == ["main-english"]

    def test_does_not_checkout_when_current_branch_not_processed(self):
        reader = MagicMock()
        reader.branch_exists.return_value = False
        reader.get_current_branch.return_value = "other"

        config = _make_config(copy_branch_suffix="-english")
        _create_branch_copies(reader, ["feature"], config)

        reader.checkout.assert_not_called()

    def test_raises_when_copy_already_exists(self):
        reader = MagicMock()
        reader.branch_exists.return_value = True

        config = _make_config(copy_branch_suffix="-english")
        with pytest.raises(PipelineError, match="already exists"):
            _create_branch_copies(reader, ["main"], config)

    def test_wraps_git_errors_as_pipeline_error(self):
        reader = MagicMock()
        reader.branch_exists.return_value = False
        reader.create_branch_copy.side_effect = GitReaderError("boom")

        config = _make_config(copy_branch_suffix="-english")
        with pytest.raises(PipelineError):
            _create_branch_copies(reader, ["main"], config)


class TestRewriterWithBranchRefs:
    def _make_rewriter(self, tmp_path: Path, use_filter_repo: bool) -> GitRewriter:
        with patch.object(GitRewriter, "_check_filter_repo", return_value=use_filter_repo):
            rewriter = GitRewriter(str(tmp_path))
        (tmp_path / ".git").mkdir(exist_ok=True)
        return rewriter

    @patch("git_translate_commits.rewriter.subprocess.run")
    def test_filter_repo_restricted_to_given_branches(self, mock_run, tmp_path):
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        rewriter = self._make_rewriter(tmp_path, use_filter_repo=True)

        rewriter.rewrite(_make_translations(), branches=["main-english"])

        cmd = mock_run.call_args_list[0].args[0]
        assert "--refs" in cmd
        assert "main-english" in cmd
        assert "--all" not in cmd

    @patch("git_translate_commits.rewriter.subprocess.run")
    def test_filter_repo_without_branches_rewrites_all(self, mock_run, tmp_path):
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        rewriter = self._make_rewriter(tmp_path, use_filter_repo=True)

        rewriter.rewrite(_make_translations())

        cmd = mock_run.call_args_list[0].args[0]
        assert "--refs" not in cmd

    @patch("git_translate_commits.rewriter.subprocess.run")
    def test_filter_branch_restricted_to_given_branches(self, mock_run, tmp_path):
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        rewriter = self._make_rewriter(tmp_path, use_filter_repo=False)

        rewriter.rewrite(_make_translations(), branches=["main-english"])

        cmd = mock_run.call_args_list[0].args[0]
        assert "main-english" in cmd
        assert "--all" not in cmd

    @patch("git_translate_commits.rewriter.subprocess.run")
    def test_filter_branch_without_branches_keeps_all(self, mock_run, tmp_path):
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        rewriter = self._make_rewriter(tmp_path, use_filter_repo=False)

        rewriter.rewrite(_make_translations())

        cmd = mock_run.call_args_list[0].args[0]
        assert cmd[-1] == "--all"

    @patch("git_translate_commits.rewriter.subprocess.run")
    def test_syncs_working_tree_when_current_branch_was_rewritten(self, mock_run, tmp_path):
        # First call: `git branch --show-current`; second: `git reset --hard`.
        mock_run.side_effect = [
            MagicMock(returncode=0, stdout="main-english\n", stderr=""),
            MagicMock(returncode=0, stdout="", stderr=""),
        ]
        rewriter = self._make_rewriter(tmp_path, use_filter_repo=True)

        rewriter._sync_working_tree(["main-english"])

        assert mock_run.call_args_list[1].args[0] == ["git", "reset", "--hard"]

    @patch("git_translate_commits.rewriter.subprocess.run")
    def test_no_sync_when_current_branch_not_rewritten(self, mock_run, tmp_path):
        mock_run.side_effect = [MagicMock(returncode=0, stdout="other\n", stderr="")]
        rewriter = self._make_rewriter(tmp_path, use_filter_repo=True)

        rewriter._sync_working_tree(["main-english"])

        assert len(mock_run.call_args_list) == 1


class TestGitReaderBranchHelpers:
    def _init_repo(self, tmp_path: Path) -> Path:
        subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
        subprocess.run(
            ["git", "-C", str(tmp_path), "config", "user.email", "test@example.com"],
            check=True,
        )
        subprocess.run(
            ["git", "-C", str(tmp_path), "config", "user.name", "Test"],
            check=True,
        )
        (tmp_path / "file.txt").write_text("hello")
        subprocess.run(["git", "-C", str(tmp_path), "add", "file.txt"], check=True)
        subprocess.run(["git", "-C", str(tmp_path), "commit", "-q", "-m", "first"], check=True)
        return tmp_path

    def test_branch_copy_roundtrip(self, tmp_path):
        self._init_repo(tmp_path)
        reader = GitReader(str(tmp_path))

        current = reader.get_current_branch()
        assert not reader.branch_exists("copy-branch")
        assert reader.branch_exists(current)

        reader.create_branch_copy("copy-branch", current)
        assert reader.branch_exists("copy-branch")
        assert not reader.branch_exists("does-not-exist")

        reader.checkout("copy-branch")
        assert reader.get_current_branch() == "copy-branch"

    def test_get_commits_unknown_branch_raises_clear_error(self, tmp_path):
        self._init_repo(tmp_path)
        reader = GitReader(str(tmp_path))

        with pytest.raises(GitReaderError) as excinfo:
            reader.get_commits(branches=["obfuscate"])

        message = str(excinfo.value)
        assert "obfuscate" in message
        assert "Available local branches:" in message

    def test_get_commits_accepts_non_branch_revision(self, tmp_path):
        self._init_repo(tmp_path)
        reader = GitReader(str(tmp_path))

        commits = reader.get_commits(branches=["HEAD"])
        assert len(commits) == 1
        assert commits[0].subject == "first"
