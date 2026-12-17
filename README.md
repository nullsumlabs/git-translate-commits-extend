# git-translate-commits

[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)

Translate git commit messages to a target language. Runs **100% offline** by default using [Argos Translate](https://github.com/argosopentech/argos-translate) -- no API key, no cost. Optionally use LLM APIs for higher-quality contextual translation.

## Why?

With LLM-powered coding assistants generating commits in mixed languages, repositories end up with inconsistent commit histories. This tool normalizes all commit messages to your preferred language in a single command.

## Installation

This fork is not published to PyPI — install it from the repository:

```bash
git clone https://github.com/nullsumlabs/git-translate-commits-extend.git
cd git-translate-commits-extend

# Editable install (recommended): changes pulled with git pull take effect immediately
pip install -e .

# Or: snapshot install; re-run after every pull
pip install .
```

For LLM-based translation (optional):

```bash
pip install -e ".[llm]"
```

For best rewrite performance, also install [git-filter-repo](https://github.com/newren/git-filter-repo):

```bash
pip install git-filter-repo
```

To update later, pull and reinstall if you used a snapshot install:

```bash
git pull
pip install .   # not needed with an editable (-e) install
```

## Quick Start

```bash
# Preview changes (offline, no API key needed)
git-translate-commits --lang en --dry-run

# Translate all commits on current branch to English (offline)
git-translate-commits --lang en

# Translate a copy of the branch instead of the original (main → main-english)
git-translate-commits --lang en --copy-branch-suffix "-english"

# Translate all branches to Brazilian Portuguese
git-translate-commits --lang pt-BR --all-branches

# Use LLM for higher quality (requires API key)
export OPENAI_API_KEY="sk-..."
git-translate-commits --lang en --engine llm
```

## Translation Engines

### Local (default) -- `--engine local`

Uses [Argos Translate](https://github.com/argosopentech/argos-translate), an offline neural machine translation engine based on OpenNMT. Language packs (~50MB each) are downloaded automatically on first use.

- **No API key required**
- **No cost**
- **Fully offline** after first download
- Good quality for common language pairs

### LLM -- `--engine llm`

Uses LLM APIs (OpenAI, Anthropic, or any OpenAI-compatible provider) for contextual translation via [litellm](https://github.com/BerriAI/litellm). Install with `pip install -e ".[llm]"` from this repository.

- **Higher quality** contextual translations
- **Batch processing** to minimize API calls and cost
- A 1,000-commit repo costs ~$0.05 with `gpt-4o-mini`

## Usage

```
git-translate-commits [OPTIONS]
```

### Required

| Option | Description |
|--------|-------------|
| `--lang`, `-l` | Target language code (`en`, `pt-BR`, `es`, `fr`, `de`, `ja`, ...) |

### Engine

| Option | Default | Description |
|--------|---------|-------------|
| `--engine`, `-e` | `local` | Translation engine: `local` (offline) or `llm` (API-based) |
| `--source-lang` | auto | Source language of the messages (e.g. `es`). Skips per-message detection, which can misfire on short or code-heavy messages and pick worse models |

### Filtering

| Option | Description |
|--------|-------------|
| `--all-branches` | Process all local branches |
| `--branch`, `-b` | Specific branch(es) to process (repeatable) |
| `--author` | Filter commits by author email |
| `--since` | Only commits after this date |
| `--until` | Only commits before this date |

### LLM Configuration (only with `--engine llm`)

| Option | Default | Description |
|--------|---------|-------------|
| `--provider`, `-p` | `openai` | LLM provider (`openai`, `anthropic`, `openai-compatible`) |
| `--model`, `-m` | `gpt-4o-mini` | Model to use |
| `--api-key` | env var | API key (prefer `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` env vars) |
| `--api-base-url` | — | Base URL for OpenAI-compatible providers |
| `--batch-size` | `20` | Messages per LLM request |

### Behavior

| Option | Default | Description |
|--------|---------|-------------|
| `--dry-run`, `-n` | `false` | Preview changes without modifying anything |
| `--samples` | `10` | Number of sample translations to show with `--dry-run` (e.g. `--dry-run --samples 25`; `--samples 0` hides them) |
| `--skip-already-translated` | `true` | Skip messages already in target language |
| `--backup` | `true` | Create backup branch before rewriting |
| `--preserve-conventional` | `true` | Preserve Conventional Commit prefixes |
| `--force`, `-f` | `false` | Skip confirmation prompt |
| `--verbose`, `-v` | `false` | Show detailed logs |
| `--copy-branch-suffix` | `—` | Create a copy of each branch with this suffix and translate the copy, leaving the original untouched (e.g. `-english` turns `main` into `main-english`) |

### Environment Variables

```bash
# Engine and language
export GIT_TRANSLATE_ENGINE="local"   # or "llm"
export GIT_TRANSLATE_LANG="en"
export GIT_TRANSLATE_DEVICE="cpu"     # offline engine device (default: cpu; "cuda" on Linux GPU)

# LLM-only settings
export OPENAI_API_KEY="sk-..."
export ANTHROPIC_API_KEY="sk-ant-..."
export GIT_TRANSLATE_PROVIDER="openai"
export GIT_TRANSLATE_MODEL="gpt-4o-mini"
```

## Examples

```bash
# Offline translation (default) — no API key needed
git-translate-commits --lang en

# Translate commits by a specific author
git-translate-commits --lang en --author "dev@example.com"

# Translate commits from the last year
git-translate-commits --lang en --since "2025-01-01"

# Use LLM engine for better contextual quality
git-translate-commits --lang en --engine llm

# Use Anthropic Claude via LLM engine
git-translate-commits --lang en --engine llm --provider anthropic --model claude-sonnet-4-20250514

# Use a local OpenAI-compatible server (e.g. Ollama) via LLM engine
git-translate-commits --lang en --engine llm \
  --provider openai-compatible \
  --api-base-url http://localhost:11434/v1 \
  --model llama3

# Skip confirmation and backup
git-translate-commits --lang en --force --no-backup
```

### Translating into a branch copy

Use `--copy-branch-suffix` when you want the translations in a separate branch and the original history left untouched. For each processed branch, a copy is created with the given suffix, and only the copies are rewritten:

```bash
# On main: creates main-english with translated messages; main stays as-is
git-translate-commits --lang en --copy-branch-suffix "-english"

# Copies of all branches: main-english, develop-english, ... (originals untouched)
git-translate-commits --lang en --copy-branch-suffix "-english" --all-branches
```

- The branch copy that matches your current branch is checked out automatically.
- Translation is skipped for any copy that already exists — remove or rename it first (or pick another suffix).
- You can then review the translated branch and diff/merge it as you see fit.

## What Gets Preserved

- **File contents** — no code is touched
- **Author/committer** — name, email, timestamps
- **Conventional Commit prefixes** — `feat:`, `fix:`, `chore:`, etc.
- **Issue references** — `#123`, `JIRA-456`
- **Git trailers** — `Co-authored-by`, `Signed-off-by`, etc.

## ⚠️ Important Notes

- **Commit hashes will change.** This is unavoidable since the message is part of the SHA hash. Coordinate with your team before force-pushing.
- A **backup branch** is created automatically before any changes (disable with `--no-backup`).
- A **log file** (`.git-translate-log.json`) is written with the full mapping of changes.
- **Local engine is free**. LLM engine costs ~$0.05 per 1,000 commits with `gpt-4o-mini`.

## Contributing

Contributions are welcome! Please read the [Contributing Guide](CONTRIBUTING.md) for details on how to get started.

- [Report a Bug](https://github.com/nullsumlabs/git-translate-commits-extend/issues)
- [Request a Feature](https://github.com/nullsumlabs/git-translate-commits-extend/issues)

## Development

```bash
git clone https://github.com/nullsumlabs/git-translate-commits-extend.git
cd git-translate-commits-extend
pip install -e ".[dev]"
pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for full development guidelines.

## License

This project is licensed under the [GNU General Public License v3.0](LICENSE) -- see the [LICENSE](LICENSE) file for details.

## Credits

This project is a fork of [git-translate-commits](https://github.com/paladini/git-translate-commits), created by [Fernando Paladini](https://github.com/paladini). All credit for the original idea, design, and core implementation goes to him.

**Original repo homepage:** https://paladini.github.io/git-translate-commits/

Maintained as a fork by [cryptopepy](https://github.com/cryptopepy).
