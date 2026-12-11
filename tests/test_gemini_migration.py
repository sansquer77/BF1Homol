import os
import unittest
from pathlib import Path
from unittest.mock import patch

from services import gemini_service


ROOT = Path(__file__).resolve().parents[1]


class _FakeResponse:
    text = "resposta Gemini"


class _FakeModels:
    def __init__(self):
        self.call = None

    def generate_content(self, **kwargs):
        self.call = kwargs
        return _FakeResponse()


class _FakeClient:
    def __init__(self, **kwargs):
        self.init_kwargs = kwargs
        self.models = _FakeModels()
        self.closed = False

    def close(self):
        self.closed = True


class _FakeGenai:
    def __init__(self):
        self.client = None

    def Client(self, **kwargs):
        self.client = _FakeClient(**kwargs)
        return self.client


class _FakeTypes:
    class AutomaticFunctionCallingConfig:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class HttpOptions:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class GenerateContentConfig:
        def __init__(self, **kwargs):
            self.kwargs = kwargs


class GeminiMigrationTests(unittest.TestCase):
    def test_default_model_is_current_stable_flash(self):
        self.assertEqual("gemini-3.5-flash", gemini_service.DEFAULT_GEMINI_MODEL)

    def test_repository_has_no_perplexity_runtime_contract(self):
        searchable = [ROOT / "services", ROOT / "api", ROOT / "frontend", ROOT / "docs", ROOT / "requirements.txt"]
        matches = []
        for path in searchable:
            files = path.rglob("*") if path.is_dir() else [path]
            for file_path in files:
                if file_path.is_file() and file_path.suffix in {".py", ".md", ".txt"}:
                    if "perplexity" in file_path.read_text(encoding="utf-8").lower():
                        matches.append(str(file_path.relative_to(ROOT)))
        self.assertEqual([], matches)

    def test_official_client_uses_gemini_environment_and_is_closed(self):
        fake_genai = _FakeGenai()
        with (
            patch.object(gemini_service, "genai", fake_genai),
            patch.object(gemini_service, "types", _FakeTypes),
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-test"}, clear=False),
        ):
            result = gemini_service.gerar_conteudo_gemini(
                system_instruction="sistema",
                prompt="entrada",
                max_output_tokens=50,
            )

        self.assertEqual("resposta Gemini", result)
        self.assertEqual("test-key", fake_genai.client.init_kwargs["api_key"])
        self.assertEqual("gemini-test", fake_genai.client.models.call["model"])
        config = fake_genai.client.models.call["config"]
        self.assertTrue(config.kwargs["automatic_function_calling"].kwargs["disable"])
        self.assertTrue(fake_genai.client.closed)

    def test_retries_once_only_for_503(self):
        fake_genai = _FakeGenai()
        with (
            patch.object(gemini_service, "genai", fake_genai),
            patch.object(gemini_service, "types", _FakeTypes),
            patch.object(gemini_service.time, "sleep") as sleep,
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}, clear=False),
            patch.object(_FakeModels, "generate_content", side_effect=[RuntimeError("503 UNAVAILABLE"), _FakeResponse()]) as generate,
        ):
            result = gemini_service.gerar_conteudo_gemini(system_instruction="s", prompt="p", max_output_tokens=20)
        self.assertEqual("resposta Gemini", result)
        self.assertEqual(2, generate.call_count)
        sleep.assert_called_once_with(gemini_service.RETRY_BACKOFF_SECONDS)

    def test_does_not_retry_non_transient_error(self):
        fake_genai = _FakeGenai()
        with (
            patch.object(gemini_service, "genai", fake_genai),
            patch.object(gemini_service, "types", _FakeTypes),
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}, clear=False),
            patch.object(_FakeModels, "generate_content", side_effect=RuntimeError("400 INVALID_ARGUMENT")) as generate,
        ):
            result = gemini_service.gerar_conteudo_gemini(system_instruction="s", prompt="p", max_output_tokens=20)
        self.assertIsNone(result)
        self.assertEqual(1, generate.call_count)

    def test_optional_email_mode_does_not_retry_transient_error(self):
        fake_genai = _FakeGenai()
        with (
            patch.object(gemini_service, "genai", fake_genai),
            patch.object(gemini_service, "types", _FakeTypes),
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}, clear=False),
            patch.object(_FakeModels, "generate_content", side_effect=RuntimeError("503 UNAVAILABLE")) as generate,
        ):
            result = gemini_service.gerar_conteudo_gemini(
                system_instruction="s",
                prompt="p",
                max_output_tokens=20,
                retry_transient=False,
                operation_name="comentario_email_aposta",
            )
        self.assertIsNone(result)
        self.assertEqual(1, generate.call_count)

    def test_structured_output_disables_thinking(self):
        fake_genai = _FakeGenai()
        with (
            patch.object(gemini_service, "genai", fake_genai),
            patch.object(gemini_service, "types", _FakeTypes),
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}, clear=False),
        ):
            gemini_service.gerar_conteudo_gemini(
                system_instruction="s", prompt="p", max_output_tokens=50,
                response_schema={"type": "object", "properties": {"value": {"type": "string"}}},
            )
        config = fake_genai.client.models.call["config"]
        self.assertEqual("minimal", config.kwargs["thinking_config"]["thinking_level"])
        self.assertNotIn("thinking_budget", config.kwargs["thinking_config"])
        self.assertNotIn("temperature", config.kwargs)

    def test_plain_text_can_request_minimal_thinking(self):
        fake_genai = _FakeGenai()
        with (
            patch.object(gemini_service, "genai", fake_genai),
            patch.object(gemini_service, "types", _FakeTypes),
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}, clear=False),
        ):
            gemini_service.gerar_conteudo_gemini(
                system_instruction="s",
                prompt="p",
                max_output_tokens=180,
                thinking_level="minimal",
                operation_name="comentario_email_aposta",
            )
        config = fake_genai.client.models.call["config"]
        self.assertEqual("minimal", config.kwargs["thinking_config"]["thinking_level"])
        self.assertNotIn("response_mime_type", config.kwargs)

if __name__ == "__main__":
    unittest.main()
