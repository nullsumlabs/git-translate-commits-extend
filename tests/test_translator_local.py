"""Tests for the local translator module."""

import os

from unittest.mock import MagicMock

import pytest

from git_translate_commits.translator_local import (
    LocalTranslator,
    _to_argos_code,
)
from git_translate_commits.translator_base import BaseTranslator
from git_translate_commits.models import Config


class TestArgosCodeMapping:
    def test_maps_pt_br(self):
        assert _to_argos_code("pt-BR") == "pt"

    def test_maps_zh_tw(self):
        assert _to_argos_code("zh-TW") == "zh"

    def test_passes_simple_code(self):
        assert _to_argos_code("en") == "en"
        assert _to_argos_code("fr") == "fr"

    def test_strips_region(self):
        assert _to_argos_code("es-MX") == "es"


class TestLocalTranslatorInterface:
    def test_inherits_base_translator(self):
        assert issubclass(LocalTranslator, BaseTranslator)

    def test_estimate_tokens_is_zero(self):
        translator = LocalTranslator(target_lang="en")
        assert translator.estimate_tokens(["any message"]) == 0

    def test_default_batch_size(self):
        translator = LocalTranslator(target_lang="en")
        assert translator.batch_size == 50


class TestDevicePinning:
    @pytest.fixture
    def restore_argos_device(self):
        import argostranslate.settings

        saved = argostranslate.settings.device
        yield
        argostranslate.settings.device = saved

    def test_pins_device_to_cpu_even_if_env_forces_mps(self, monkeypatch, restore_argos_device):
        monkeypatch.setenv("ARGOS_DEVICE_TYPE", "mps")
        monkeypatch.delenv("GIT_TRANSLATE_DEVICE", raising=False)

        LocalTranslator(target_lang="en")

        assert os.environ["ARGOS_DEVICE_TYPE"] == "cpu"
        import argostranslate.settings

        assert argostranslate.settings.device == "cpu"

    def test_git_translate_device_env_overrides(self, monkeypatch, restore_argos_device):
        monkeypatch.setenv("GIT_TRANSLATE_DEVICE", "cuda")

        LocalTranslator(target_lang="en")

        assert os.environ["ARGOS_DEVICE_TYPE"] == "cuda"
        import argostranslate.settings

        assert argostranslate.settings.device == "cuda"


class TestForcedSourceLanguage:
    def test_forced_source_skips_detection(self, monkeypatch):
        calls: list[tuple[str, str]] = []

        tr = LocalTranslator(target_lang="en", source_lang="es")

        def fake_get_fn(self, from_code, to_code):
            calls.append((from_code, to_code))
            fn = MagicMock()
            fn.translate.return_value = "hello world"
            return fn

        monkeypatch.setattr(LocalTranslator, "_get_translation_fn", fake_get_fn)

        result = tr._translate_single("hola mundo como estas")

        assert result == "hello world"
        assert calls == [("es", "en")]

    def test_no_forced_source_still_detects(self, monkeypatch):
        tr = LocalTranslator(target_lang="en")
        assert tr._forced_source_code is None

    def test_config_source_lang_defaults_to_none(self):
        config = Config(lang="en")
        assert config.source_lang is None


class TestDegenerateOutputRetry:
    """Degenerate model output (e.g. 'social.chat: ...' -> 'Social') gets retried."""

    def _translator_with_fn(self, monkeypatch, outputs: list[str]) -> MagicMock:
        tr = LocalTranslator(target_lang="en")
        fn = MagicMock()
        fn.translate.side_effect = outputs
        monkeypatch.setattr(LocalTranslator, "_get_translation_fn", lambda self, f, t: fn)
        return fn

    def test_retries_with_low_beam(self, monkeypatch):
        fn = self._translator_with_fn(
            monkeypatch,
            ["Social", "Social .bubbles: clear and border bubble emoji"],
        )
        tr = LocalTranslator(target_lang="en")

        result = tr._translate_single(
            "social.bubbles: los emojis de la burbuja nítidos y con borde"
        )

        assert "clear and border bubble emoji" in result
        assert fn.translate.call_count == 2

    def test_falls_back_to_preserving_dotted_prefix(self, monkeypatch):
        fn = self._translator_with_fn(
            monkeypatch,
            ["Social", "Social", "The line to write shows new indicator"],
        )
        tr = LocalTranslator(target_lang="en")

        result = tr._translate_single(
            "social.chat: la línea para escribir muestra nuevo indicador"
        )

        assert result == "social.chat: The line to write shows new indicator"

    def test_no_retry_when_output_is_complete(self, monkeypatch):
        fn = self._translator_with_fn(monkeypatch, ["save, record and test"])
        tr = LocalTranslator(target_lang="en")

        result = tr._translate_single("feat(quest-editor): guardar, historial y prueba")

        assert result == "feat(quest-editor): save, record and test"
        assert fn.translate.call_count == 1

    def test_looks_truncated_heuristics(self):
        assert LocalTranslator._looks_truncated("one two three four", "one")
        assert LocalTranslator._looks_truncated(
            "social.chat: la línea para escribir muestra nuevo indicador", "Social"
        )
        # Short sources are never flagged
        assert not LocalTranslator._looks_truncated("vista previa", "preview")
        # A reasonable ratio is not flagged
        assert not LocalTranslator._looks_truncated(
            "docs: propuesta de outfits guardados (sin aprobar)",
            "propuesta of saved outfits (sin aprobar)",
        )
