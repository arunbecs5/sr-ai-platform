"""Unit tests for application settings."""
import os
import pytest


def test_default_settings():
    from ai_platform_runtime.config.settings import AppSettings
    settings = AppSettings()
    assert settings.app_name == "Conversational AI Platform"
    assert settings.app_version == "0.1.0"
    assert settings.debug is False
    assert settings.api_prefix == "/api/v1"


def test_database_dsn():
    from ai_platform_runtime.config.settings import DatabaseSettings
    db = DatabaseSettings()
    assert db.dsn == "postgresql://ai_platform:ai_platform_dev@localhost:5432/ai_platform"


def test_redis_url():
    from ai_platform_runtime.config.settings import RedisSettings
    redis = RedisSettings()
    assert redis.url == "redis://localhost:6379/0"


def test_redis_url_with_password():
    from ai_platform_runtime.config.settings import RedisSettings
    redis = RedisSettings(password="secret")
    assert redis.url == "redis://:secret@localhost:6379/0"


def test_llm_settings_defaults():
    from ai_platform_runtime.config.settings import LLMSettings
    llm = LLMSettings()
    assert llm.default_provider == "ollama"
    assert llm.default_model == "llama3.2"
    assert llm.default_temperature == 0.7
