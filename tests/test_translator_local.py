"""Tests for the local translator module."""

import os

import pytest

from git_translate_commits.translator_local import (
    LocalTranslator,
    _to_argos_code,
)
from git_translate_commits.translator_base import BaseTranslator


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
