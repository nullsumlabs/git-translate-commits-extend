# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.2.0] - 2026-12-17

### Added

- New `--source-lang` option: pin the source language (e.g. `--source-lang es`) instead of per-message detection. Detection on short, code-heavy commit messages can pick the wrong language and route messages through worse translation models (and slow the run down by loading many language packs)
- Progress bar during translation (hidden when `--verbose` is used; verbose mode now also prints per-batch progress)

## [1.1.2] - 2026-12-17

### Added

- New `--samples N` option: controls how many sample translations `--dry-run` shows (previously a hardcoded 10). Defaults to 10; `--samples 0` hides the sample section

### Fixed

- Local translation engine now pins CTranslate2 to the CPU device by default, fixing truncated/garbled translations when an experimental GPU backend (Apple Metal/MPS) was selected. Opt out with the new `GIT_TRANSLATE_DEVICE` environment variable (e.g. `cuda` on Linux)
- Degenerate local translations (model output much shorter than the source, e.g. `social.chat: ...` collapsing to `Social`) are now detected and retried: first with greedy decoding (beam size 1), then by keeping a dotted scope prefix like `social.chat:` verbatim and translating only the body

## [1.1.1] - 2026-12-17

### Fixed

- Clear error message (and exit code 1) when a branch passed to `--branch` (or the current branch via `--copy-branch-suffix`) does not exist in the repository, instead of a raw `GitCommandError` traceback. The message now lists the available local branches, which makes typos or running in the wrong repository obvious
- Valid non-branch revisions (e.g. `HEAD`, tags) are still accepted

## [1.1.0] - 2026-12-17

### Added

- New `--copy-branch-suffix` option: creates a copy of each processed branch with the given suffix (e.g. `-english` turns `main` into `main-english`) and translates the copy, leaving the original branch untouched
- The copy of the current branch is checked out automatically, so you end up on the translated branch
- Translation is skipped with a clear error if a branch copy already exists
- History rewriting is now restricted to the specified branches when provided (new optional `branches` argument for `GitRewriter.rewrite`); previously all branches were always rewritten

### Changed

- Credits section added to the README and site footer acknowledging [Fernando Paladini](https://github.com/paladini) as the original author (this repository is a fork of his work)
- License declared as an SPDX expression (`GPL-3.0-or-later`) with `license-files` per PEP 639, and the deprecated license classifier removed — silences setuptools build warnings

## [1.0.1] - 2026-03-17

### Fixed

- Fix `AttributeError: 'GitRewriter' object has no attribute '_generate_filter_repo_callback'` when rewriting commits with `git-filter-repo` installed
- Replace broken `--message-callback` approach (which lacks access to commit hashes) with `--commit-callback` for correct hash-based message lookup
- Remove unused `_inline_callback` method and `tempfile` import

### Changed

- Contact email updated to use Gmail alias (`fnpaladini+git-translate-commits@gmail.com`)

## [1.0.0] - 2026-03-16

### Added

- Offline translation via [Argos Translate](https://github.com/argosopentech/argos-translate) (`--engine local`, default)
- LLM-based translation via [litellm](https://github.com/BerriAI/litellm) (`--engine llm`) supporting OpenAI, Anthropic, and OpenAI-compatible providers
- Automatic language detection using `langdetect`
- Conventional Commit prefix preservation (`feat:`, `fix:`, `chore:`, etc.)
- Git trailer preservation (`Co-authored-by`, `Signed-off-by`, etc.)
- Issue/PR reference preservation (`#123`, `JIRA-456`)
- Dry-run mode (`--dry-run`) with sample translations and cost estimates
- Automatic backup branch creation before rewriting
- Interactive confirmation prompt before destructive operations
- Filtering by branch, author, date range
- Batch processing for LLM translation to minimize API costs
- JSON operation log (`.git-translate-log.json`)
- Support for `git filter-branch` with `git-filter-repo` fallback detection
- CLI with comprehensive flags and environment variable support

[1.2.0]: https://github.com/nullsumlabs/git-translate-commits-extend/releases/tag/v1.2.0
[1.1.2]: https://github.com/nullsumlabs/git-translate-commits-extend/releases/tag/v1.1.2
[1.1.1]: https://github.com/nullsumlabs/git-translate-commits-extend/releases/tag/v1.1.1
[1.1.0]: https://github.com/nullsumlabs/git-translate-commits-extend/releases/tag/v1.1.0
[1.0.1]: https://github.com/nullsumlabs/git-translate-commits-extend/releases/tag/v1.0.1
[1.0.0]: https://github.com/nullsumlabs/git-translate-commits-extend/releases/tag/v1.0.0
