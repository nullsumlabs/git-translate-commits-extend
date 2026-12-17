# SPDX-FileCopyrightText: 2026 Fernando Paladini
# SPDX-License-Identifier: GPL-3.0-or-later

"""Local translation backend using Argos Translate (offline, no API key needed)."""

from __future__ import annotations

import re

import os

from .language_detector import CONVENTIONAL_PREFIXES, TRAILER_PATTERN
from .translator_base import BaseTranslator, get_language_name


# Argos Translate uses ISO 639-1 codes. Map our codes to theirs.
ARGOS_LANG_MAP = {
    "pt-BR": "pt",
    "pt-PT": "pt",
    "zh-TW": "zh",
}


def _to_argos_code(lang: str) -> str:
    """Convert our language code to an Argos Translate compatible code."""
    return ARGOS_LANG_MAP.get(lang, lang.split("-")[0].lower())


# Dotted scope prefixes like 'social.chat:' or 'docs.save:' — tool-generated
# scope tokens, not translatable content. The local model collapses to a
# fragment on some of these, so in the degenerate-output retry we keep the
# prefix verbatim and translate only the body.
DOTTED_SCOPE_PREFIX = re.compile(r"^[A-Za-z][A-Za-z0-9]*(?:\.[A-Za-z0-9]+)+:\s*")


def _ensure_package_installed(from_code: str, to_code: str) -> None:
    """Download and install the Argos Translate package for the given language pair if missing."""
    import argostranslate.package
    import argostranslate.translate

    installed = argostranslate.translate.get_installed_languages()
    installed_codes = {lang.code for lang in installed}

    if from_code in installed_codes and to_code in installed_codes:
        # Check if the actual translation pair exists
        from_lang = next((l for l in installed if l.code == from_code), None)
        if from_lang:
            translations = from_lang.get_translation(
                next((l for l in installed if l.code == to_code), None)
            )
            if translations:
                return

    # Need to download
    argostranslate.package.update_package_index()
    available = argostranslate.package.get_available_packages()
    pkg = next(
        (
            p
            for p in available
            if p.from_code == from_code and p.to_code == to_code
        ),
        None,
    )
    if pkg is None:
        raise RuntimeError(
            f"No Argos Translate package available for {from_code} → {to_code}. "
            f"Available pairs: {[(p.from_code, p.to_code) for p in available[:20]]}..."
        )
    pkg.install()


def _pin_stable_device() -> None:
    """Force the CTranslate2 device to a setting that produces complete output.

    CTranslate2's experimental Apple Metal (MPS) backend silently truncates or
    garbles translations on some inputs. Pin the device to CPU (correct, and
    plenty fast for commit messages) unless the user explicitly opts into
    another device via GIT_TRANSLATE_DEVICE (e.g. "cuda" on Linux).
    """
    device = os.getenv("GIT_TRANSLATE_DEVICE", "cpu")
    os.environ["ARGOS_DEVICE_TYPE"] = device
    try:
        import argostranslate.settings

        # translate.py reads settings.device each time it builds a Translator,
        # so patching the module attribute overrides env vars and settings.json.
        argostranslate.settings.device = device
    except ImportError:
        pass


class LocalTranslator(BaseTranslator):
    """Translates commit messages using Argos Translate (fully offline)."""

    def __init__(
        self,
        target_lang: str,
        preserve_conventional: bool = True,
        batch_size: int = 50,
        verbose: bool = False,
        source_lang: str | None = None,
    ) -> None:
        super().__init__(
            target_lang=target_lang,
            preserve_conventional=preserve_conventional,
            batch_size=batch_size,
            verbose=verbose,
        )
        _pin_stable_device()
        self._target_code = _to_argos_code(target_lang)
        self._forced_source_code = _to_argos_code(source_lang) if source_lang else None
        self._installed_pairs: set[tuple[str, str]] = set()

    def _get_translation_fn(self, from_code: str, to_code: str):
        """Get the argos translate function for a language pair, installing if needed."""
        import argostranslate.translate

        pair = (from_code, to_code)
        if pair not in self._installed_pairs:
            _ensure_package_installed(from_code, to_code)
            self._installed_pairs.add(pair)

        installed = argostranslate.translate.get_installed_languages()
        from_lang = next((l for l in installed if l.code == from_code), None)
        to_lang = next((l for l in installed if l.code == to_code), None)

        if from_lang is None or to_lang is None:
            raise RuntimeError(
                f"Language not found after installation: {from_code} → {to_code}"
            )

        translation = from_lang.get_translation(to_lang)
        if translation is None:
            raise RuntimeError(
                f"Translation pair not available: {from_code} → {to_code}"
            )
        return translation

    @staticmethod
    def _looks_truncated(source: str, translated: str) -> bool:
        """Detect degenerate output: far fewer words than the source.

        Some inputs (e.g. dotted prefixes like 'social.bubbles:') collapse the
        beam search to a single word. A healthy translation of comparable
        languages keeps most of the source's word count.
        """
        source_words = len(source.split())
        translated_words = len(translated.split())
        return source_words >= 4 and translated_words < source_words * 0.5

    @staticmethod
    def _translate_with_beam(text: str, translation_fn, beam_size: int) -> str:
        """Re-translate with a different beam size (read per call by Argos).

        Argos caches per-paragraph results in CachedTranslation, so the cache
        must be cleared or the retry just returns the first result again.
        """
        import argostranslate.settings

        saved = argostranslate.settings.beam_size
        try:
            argostranslate.settings.beam_size = beam_size
            cache = getattr(translation_fn, "cache", None)
            if isinstance(cache, dict):
                cache.clear()
            return translation_fn.translate(text)
        finally:
            argostranslate.settings.beam_size = saved

    def _translate_degenerate_retry(self, text: str, translation_fn) -> str:
        """Retry strategies for degenerate (truncated) model output.

        1. Greedy decoding (beam_size=1) — fixes some beam-search collapses.
        2. Keep a dotted scope prefix verbatim and translate only the body.
        Returns the best result even if it still looks truncated.
        """
        retried = self._translate_with_beam(text, translation_fn, 1)
        if not self._looks_truncated(text, retried):
            return retried

        match = DOTTED_SCOPE_PREFIX.match(text)
        if match:
            prefix = match.group(0)
            body = text[len(prefix):]
            translated_body = self._translate_with_beam(body, translation_fn, 1)
            if not self._looks_truncated(body, translated_body):
                return f"{prefix}{translated_body}"

        return retried

    def _translate_single(self, message: str, source_lang: str | None = None) -> str:
        """Translate a single commit message, preserving structure."""
        if self._forced_source_code:
            from_code = self._forced_source_code
        else:
            from_code = _to_argos_code(source_lang) if source_lang else "auto"

        # If we can't determine source, try auto-detect via argos
        if from_code == "auto" or from_code == "unknown":
            from_code = self._detect_source_language(message)

        if from_code == self._target_code:
            return message

        translation_fn = self._get_translation_fn(from_code, self._target_code)

        # Extract and preserve conventional commit prefix
        prefix = ""
        text_to_translate = message
        if self.preserve_conventional:
            match = CONVENTIONAL_PREFIXES.match(message)
            if match:
                prefix = match.group(0)
                text_to_translate = message[len(prefix):]

        # Extract and preserve trailers
        lines = text_to_translate.split("\n")
        body_lines: list[str] = []
        trailer_lines: list[str] = []
        in_trailers = False

        for line in reversed(lines):
            if not in_trailers and TRAILER_PATTERN.match(line):
                in_trailers = True
                trailer_lines.insert(0, line)
            elif in_trailers and (TRAILER_PATTERN.match(line) or line.strip() == ""):
                trailer_lines.insert(0, line)
            else:
                in_trailers = False
                body_lines = lines[: len(lines) - len(trailer_lines)]
                break

        if not body_lines:
            body_lines = lines
            trailer_lines = []

        translatable_text = "\n".join(body_lines)

        # Translate the main text
        translated = translation_fn.translate(translatable_text)

        # Retry when the default beam search collapses to a fragment
        # (e.g. 'social.chat: la línea...' -> 'Social')
        if self._looks_truncated(translatable_text, translated):
            if self.verbose:
                print("  Output looks truncated, retrying translation")
            retried = self._translate_degenerate_retry(
                translatable_text, translation_fn
            )
            if not self._looks_truncated(translatable_text, retried):
                translated = retried

        # Reassemble
        result = prefix + translated
        if trailer_lines:
            result = result.rstrip() + "\n\n" + "\n".join(trailer_lines)

        return result

    def _detect_source_language(self, message: str) -> str:
        """Detect source language using langdetect (already a dependency)."""
        from .language_detector import detect_language

        detected = detect_language(message)
        return _to_argos_code(detected) if detected else "en"

    def translate_batch(self, messages: list[str]) -> list[str]:
        """Translate a batch of messages one by one (Argos doesn't batch natively)."""
        results: list[str] = []
        for msg in messages:
            try:
                translated = self._translate_single(msg)
                results.append(translated)
            except Exception as e:
                if self.verbose:
                    print(f"  Warning: translation failed, keeping original: {e}")
                results.append(msg)
        return results

    def estimate_tokens(self, messages: list[str]) -> int:
        """Local translation has no token cost. Return 0."""
        return 0
