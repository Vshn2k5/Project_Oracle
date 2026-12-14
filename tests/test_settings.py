"""Tests for the Project Oracle configuration system."""

import os

import pytest

from src.config.settings import ConfigurationError, Settings


class TestSettingsDirectConstruction:
    """Settings can be created directly for testing and DI."""

    def test_create_with_all_fields(self) -> None:
        settings = Settings(
            neo4j_uri="bolt://localhost:7687",
            neo4j_username="neo4j",
            neo4j_password="secret",
            neo4j_database="testdb",
        )
        assert settings.neo4j_uri == "bolt://localhost:7687"
        assert settings.neo4j_username == "neo4j"
        assert settings.neo4j_password == "secret"
        assert settings.neo4j_database == "testdb"

    def test_default_database(self) -> None:
        settings = Settings(
            neo4j_uri="bolt://localhost:7687",
            neo4j_username="neo4j",
            neo4j_password="secret",
        )
        assert settings.neo4j_database == "neo4j"

    def test_settings_are_frozen(self) -> None:
        settings = Settings(
            neo4j_uri="bolt://localhost:7687",
            neo4j_username="neo4j",
            neo4j_password="secret",
        )
        with pytest.raises(AttributeError):
            settings.neo4j_uri = "bolt://other:7687"  # type: ignore[misc]

    def test_password_not_in_repr(self) -> None:
        settings = Settings(
            neo4j_uri="bolt://localhost:7687",
            neo4j_username="neo4j",
            neo4j_password="super-secret",
        )
        representation = repr(settings)
        assert "super-secret" not in representation


class TestSettingsFromEnvironment:
    """Settings.from_environment() reads env vars correctly."""

    @pytest.fixture(autouse=True)
    def mock_load_dotenv(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Prevent tests from reading the real .env file."""
        monkeypatch.setattr("dotenv.load_dotenv", lambda **kwargs: True)
        # Also clean up the environment so tests start fresh
        monkeypatch.delenv("NEO4J_URI", raising=False)
        monkeypatch.delenv("NEO4J_USERNAME", raising=False)
        monkeypatch.delenv("NEO4J_PASSWORD", raising=False)
        monkeypatch.delenv("NEO4J_DATABASE", raising=False)
        monkeypatch.delenv("NEO4J_CONNECTION_TIMEOUT_SECONDS", raising=False)
        monkeypatch.delenv("NEO4J_CONNECTION_ACQUISITION_TIMEOUT_SECONDS", raising=False)
        monkeypatch.delenv("NEO4J_MAX_CONNECTION_POOL_SIZE", raising=False)
        monkeypatch.delenv("NEO4J_MAX_CONNECTION_LIFETIME_SECONDS", raising=False)
        monkeypatch.delenv("NEO4J_CONNECT_RETRIES", raising=False)
        monkeypatch.delenv("NEO4J_RETRY_BACKOFF_SECONDS", raising=False)
        monkeypatch.delenv("EXTRACTION_MODE", raising=False)
        monkeypatch.delenv("FIXTURE_SEED_PATH", raising=False)
        monkeypatch.delenv("VECTOR_SCORE_THRESHOLD", raising=False)
        monkeypatch.delenv("KEYWORD_SCORE_THRESHOLD", raising=False)
        monkeypatch.delenv("ENTITY_CACHE_TTL_SECONDS", raising=False)
        monkeypatch.delenv("GRAPH_MAX_HOPS", raising=False)
        monkeypatch.delenv("GRAPH_MAX_NODES", raising=False)
        monkeypatch.delenv("API_PORT", raising=False)
        monkeypatch.delenv("API_CORS_ORIGINS", raising=False)
        monkeypatch.delenv("LLM_PROVIDER", raising=False)
        monkeypatch.delenv("LLM_MODEL", raising=False)
        monkeypatch.delenv("LLM_API_KEY", raising=False)
        monkeypatch.delenv("LLM_BASE_URL", raising=False)
        monkeypatch.delenv("LLM_TIMEOUT_SECONDS", raising=False)
        monkeypatch.delenv("LLM_MAX_RETRIES", raising=False)
        monkeypatch.delenv("LLM_ENABLE_THINKING", raising=False)

    def test_loads_from_environment(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("NEO4J_URI", "bolt://testhost:7687")
        monkeypatch.setenv("NEO4J_USERNAME", "testuser")
        monkeypatch.setenv("NEO4J_PASSWORD", "testpass")
        monkeypatch.setenv("NEO4J_DATABASE", "testdb")

        settings = Settings.from_environment()

        assert settings.neo4j_uri == "bolt://testhost:7687"
        assert settings.neo4j_username == "testuser"
        assert settings.neo4j_password == "testpass"
        assert settings.neo4j_database == "testdb"

    def test_missing_uri_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("NEO4J_URI", raising=False)
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", "pass")

        with pytest.raises(ConfigurationError, match="NEO4J_URI"):
            Settings.from_environment()

    def test_missing_password_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("NEO4J_URI", "bolt://localhost:7687")
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.delenv("NEO4J_PASSWORD", raising=False)

        with pytest.raises(ConfigurationError, match="NEO4J_PASSWORD"):
            Settings.from_environment()

    def test_empty_uri_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("NEO4J_URI", "   ")
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", "pass")

        with pytest.raises(ConfigurationError, match="NEO4J_URI"):
            Settings.from_environment()

    def test_default_database_from_environment(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setenv("NEO4J_URI", "bolt://localhost:7687")
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", "pass")
        monkeypatch.delenv("NEO4J_DATABASE", raising=False)
        monkeypatch.delenv("VECTOR_SCORE_THRESHOLD", raising=False)
        monkeypatch.delenv("KEYWORD_SCORE_THRESHOLD", raising=False)
        monkeypatch.delenv("ENTITY_CACHE_TTL_SECONDS", raising=False)
        monkeypatch.delenv("GRAPH_MAX_HOPS", raising=False)
        monkeypatch.delenv("GRAPH_MAX_NODES", raising=False)
        monkeypatch.delenv("API_PORT", raising=False)
        monkeypatch.delenv("API_CORS_ORIGINS", raising=False)
        monkeypatch.delenv("LLM_PROVIDER", raising=False)
        monkeypatch.delenv("LLM_MODEL", raising=False)
        monkeypatch.delenv("LLM_API_KEY", raising=False)
        monkeypatch.delenv("LLM_BASE_URL", raising=False)
        monkeypatch.delenv("LLM_TIMEOUT_SECONDS", raising=False)
        monkeypatch.delenv("LLM_MAX_RETRIES", raising=False)
        monkeypatch.delenv("LLM_ENABLE_THINKING", raising=False)

        settings = Settings.from_environment()
        assert settings.neo4j_database == "neo4j"

    def test_loads_openai_compatible_llm_settings(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setenv("NEO4J_URI", "bolt://localhost:7687")
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", "pass")
        monkeypatch.setenv("LLM_PROVIDER", "openai_compatible")
        monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:8000/v1")
        monkeypatch.setenv("LLM_MODEL", "qwen3.5-9b")
        monkeypatch.setenv("LLM_API_KEY", "")
        monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "180")
        monkeypatch.setenv("LLM_MAX_RETRIES", "2")
        monkeypatch.setenv("LLM_ENABLE_THINKING", "false")

        settings = Settings.from_environment()
        assert settings.llm_provider == "openai_compatible"
        assert settings.llm_base_url == "http://127.0.0.1:8000/v1"
        assert settings.llm_model == "qwen3.5-9b"
        assert settings.llm_api_key is None
        assert settings.llm_timeout_seconds == 180.0
        assert settings.llm_max_retries == 2
        assert settings.llm_enable_thinking is False

    def test_invalid_llm_timeout_raises_configuration_error(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setenv("NEO4J_URI", "bolt://localhost:7687")
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", "pass")
        monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "0")

        with pytest.raises(ConfigurationError, match="llm_timeout_seconds"):
            Settings.from_environment()

    def test_invalid_llm_max_retries_raises_configuration_error(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setenv("NEO4J_URI", "bolt://localhost:7687")
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", "pass")
        monkeypatch.setenv("LLM_MAX_RETRIES", "-1")

        with pytest.raises(ConfigurationError, match="llm_max_retries"):
            Settings.from_environment()

    def test_fixture_provider_blocked_in_live_mode(self) -> None:
        with pytest.raises(ConfigurationError, match="extraction_mode='fixture_replay'"):
            Settings(
                neo4j_uri="neo4j://127.0.0.1:7687",
                neo4j_username="neo4j",
                neo4j_password="secret",
                extraction_mode="live",
                llm_provider="fixture_replay",
            )

    def test_fixture_mode_requires_seed_path(self) -> None:
        with pytest.raises(ConfigurationError, match="fixture_seed_path"):
            Settings(
                neo4j_uri="neo4j://127.0.0.1:7687",
                neo4j_username="neo4j",
                neo4j_password="secret",
                extraction_mode="fixture_replay",
                llm_provider="fixture_replay",
                fixture_seed_path=None,
            )

    def test_invalid_extraction_mode_rejected(self) -> None:
        with pytest.raises(ConfigurationError, match="extraction_mode"):
            Settings(
                neo4j_uri="neo4j://127.0.0.1:7687",
                neo4j_username="neo4j",
                neo4j_password="secret",
                extraction_mode="magic",
            )

    def test_empty_neo4j_database_rejected(self) -> None:
        with pytest.raises(ConfigurationError, match="neo4j_database"):
            Settings(
                neo4j_uri="neo4j://127.0.0.1:7687",
                neo4j_username="neo4j",
                neo4j_password="secret",
                neo4j_database="   ",
            )
