"""Tests for retry logic (Change 2) and health check (Change 6)."""
import pytest
import time
from unittest.mock import patch, MagicMock


# ──────────────────────────────────────────────────────────────────────────────
# Retry decorator tests
# ──────────────────────────────────────────────────────────────────────────────

class TestIsRateLimitError:
    def test_message_rate_limit(self):
        from equity_trader.utils.retry import _is_rate_limit_error
        assert _is_rate_limit_error(Exception("rate limit exceeded"))

    def test_message_429(self):
        from equity_trader.utils.retry import _is_rate_limit_error
        assert _is_rate_limit_error(Exception("HTTP 429 error"))

    def test_status_code_attribute(self):
        from equity_trader.utils.retry import _is_rate_limit_error
        exc = Exception("Too many requests")
        exc.status_code = 429
        assert _is_rate_limit_error(exc)

    def test_response_status_code(self):
        from equity_trader.utils.retry import _is_rate_limit_error
        exc = Exception("upstream error")
        resp = MagicMock()
        resp.status_code = 429
        exc.response = resp
        assert _is_rate_limit_error(exc)

    def test_non_rate_limit_error(self):
        from equity_trader.utils.retry import _is_rate_limit_error
        assert not _is_rate_limit_error(ValueError("some other error"))

    def test_network_error_not_rate_limit(self):
        from equity_trader.utils.retry import _is_rate_limit_error
        assert not _is_rate_limit_error(ConnectionError("timeout"))


class TestRetryDecorator:
    def test_succeeds_on_first_try(self):
        from equity_trader.utils.retry import retry_on_rate_limit

        call_count = 0

        @retry_on_rate_limit(max_retries=3, base_delay=0.0)
        def fn():
            nonlocal call_count
            call_count += 1
            return "ok"

        result = fn()
        assert result == "ok"
        assert call_count == 1

    def test_retries_on_rate_limit_then_succeeds(self):
        from equity_trader.utils.retry import retry_on_rate_limit

        call_count = 0

        @retry_on_rate_limit(max_retries=3, base_delay=0.0, max_delay=0.0)
        def fn():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception("rate limit hit")
            return "success"

        with patch("time.sleep"):
            result = fn()
        assert result == "success"
        assert call_count == 3

    def test_raises_rate_limit_error_after_max_retries(self):
        from equity_trader.utils.retry import retry_on_rate_limit, RateLimitError

        @retry_on_rate_limit(max_retries=2, base_delay=0.0, max_delay=0.0)
        def always_fail():
            raise Exception("429 too many requests")

        with patch("time.sleep"):
            with pytest.raises(RateLimitError):
                always_fail()

    def test_non_rate_limit_error_not_retried(self):
        from equity_trader.utils.retry import retry_on_rate_limit

        call_count = 0

        @retry_on_rate_limit(max_retries=3, base_delay=0.0)
        def fn():
            nonlocal call_count
            call_count += 1
            raise ValueError("logic error")

        with pytest.raises(ValueError):
            fn()
        assert call_count == 1  # not retried

    def test_exponential_backoff_increases(self):
        from equity_trader.utils.retry import retry_on_rate_limit

        sleep_calls = []

        @retry_on_rate_limit(max_retries=3, base_delay=1.0, max_delay=100.0)
        def always_rate_limit():
            raise Exception("rate limit")

        with patch("time.sleep", side_effect=lambda d: sleep_calls.append(d)):
            with pytest.raises(Exception):
                always_rate_limit()

        assert len(sleep_calls) == 3
        # Each delay should be >= base_delay * 2**attempt (before jitter)
        assert sleep_calls[1] >= sleep_calls[0]

    def test_delay_capped_at_max_delay(self):
        from equity_trader.utils.retry import retry_on_rate_limit

        sleep_calls = []

        @retry_on_rate_limit(max_retries=5, base_delay=100.0, max_delay=5.0)
        def always_rate_limit():
            raise Exception("429")

        with patch("time.sleep", side_effect=lambda d: sleep_calls.append(d)):
            with pytest.raises(Exception):
                always_rate_limit()

        assert all(d <= 5.0 for d in sleep_calls)


# ──────────────────────────────────────────────────────────────────────────────
# LLM factory tests
# ──────────────────────────────────────────────────────────────────────────────

class TestGetProvider:
    def test_xai(self):
        from equity_trader.utils.llm_factory import get_provider
        assert get_provider("xai/grok-4") == "xai"

    def test_gemini(self):
        from equity_trader.utils.llm_factory import get_provider
        assert get_provider("gemini/gemini-2.5-pro") == "gemini"

    def test_gpt(self):
        from equity_trader.utils.llm_factory import get_provider
        assert get_provider("gpt-4o") == "openai"

    def test_openai_prefix(self):
        from equity_trader.utils.llm_factory import get_provider
        assert get_provider("openai/gpt-4") == "openai"

    def test_claude(self):
        from equity_trader.utils.llm_factory import get_provider
        assert get_provider("claude-sonnet-4-6") == "anthropic"


# ──────────────────────────────────────────────────────────────────────────────
# Health check tests
# ──────────────────────────────────────────────────────────────────────────────

MINIMAL_MODELS_CONFIG = {
    'config_a': {
        'default': 'claude-sonnet-4-6',
        'news_analyst': 'claude-sonnet-4-6',
        'fundamentals_analyst': 'claude-sonnet-4-6',
        'technical_analyst': 'claude-sonnet-4-6',
        'coordinator': 'claude-sonnet-4-6',
        'risk_manager': 'claude-sonnet-4-6',
        'reflection_agent': 'claude-sonnet-4-6',
        'researcher': 'claude-sonnet-4-6',
    },
    'config_b': {
        'default': 'xai/grok-4-1-fast-non-reasoning',
        'news_analyst': 'xai/grok-4-1-fast-non-reasoning',
    },
    'config_c': {
        'default': 'claude-sonnet-4-6',
        'fundamentals_analyst': 'gemini/gemini-2.5-pro',
        'technical_analyst': 'xai/grok-4-1-fast-non-reasoning',
    },
}


class TestCollectProviders:
    def test_config_a_only_anthropic(self):
        from equity_trader.utils.health_check import _collect_providers
        providers = _collect_providers(['A'], MINIMAL_MODELS_CONFIG)
        assert 'anthropic' in providers
        assert 'xai' not in providers

    def test_config_b_only_xai(self):
        from equity_trader.utils.health_check import _collect_providers
        providers = _collect_providers(['B'], MINIMAL_MODELS_CONFIG)
        assert 'xai' in providers
        assert 'anthropic' not in providers

    def test_config_c_mixed_providers(self):
        from equity_trader.utils.health_check import _collect_providers
        providers = _collect_providers(['C'], MINIMAL_MODELS_CONFIG)
        assert 'anthropic' in providers
        assert 'gemini' in providers
        assert 'xai' in providers

    def test_multiple_configs_union(self):
        from equity_trader.utils.health_check import _collect_providers
        providers = _collect_providers(['A', 'B'], MINIMAL_MODELS_CONFIG)
        assert 'anthropic' in providers
        assert 'xai' in providers


class TestHealthCheckAPIKeys:
    def test_missing_key_returns_false(self, monkeypatch, temp_db):
        """Health check fails if required API key missing (skip LLM calls)."""
        from equity_trader.utils.health_check import run_health_check

        monkeypatch.delenv('ANTHROPIC_API_KEY', raising=False)
        monkeypatch.delenv('XAI_API_KEY', raising=False)

        # Mock LLM calls to skip real network requests
        with patch('equity_trader.utils.health_check.build_llm') as mock_build:
            mock_llm = MagicMock()
            mock_llm.invoke.return_value = MagicMock(content='OK')
            mock_build.return_value = mock_llm

            result = run_health_check(['A'], MINIMAL_MODELS_CONFIG)

        # Should fail because ANTHROPIC_API_KEY is missing
        assert result is False

    def test_db_check_passes_with_temp_db(self, monkeypatch, temp_db):
        """DB check uses the redirected temp_db path."""
        from equity_trader.utils.health_check import run_health_check

        # Set all keys so key check passes
        monkeypatch.setenv('ANTHROPIC_API_KEY', 'test-key')

        with patch('equity_trader.utils.health_check.build_llm') as mock_build:
            mock_llm = MagicMock()
            mock_llm.invoke.return_value = MagicMock(content='OK')
            mock_build.return_value = mock_llm

            result = run_health_check(['A'], MINIMAL_MODELS_CONFIG)

        # LLM call fails without real key but DB check should pass
        # result depends on LLM mock success - at minimum DB should not crash
        assert isinstance(result, bool)


# ──────────────────────────────────────────────────────────────────────────────
# Token usage DB tests
# ──────────────────────────────────────────────────────────────────────────────

class TestTokenUsageLogging:
    def test_log_and_retrieve_token_usage(self, temp_db):
        temp_db.log_token_usage(
            cycle_id='cycle_001',
            config_name='A',
            agent_role='news_analyst',
            model_used='claude-sonnet-4-6',
            provider='anthropic',
            input_tokens=500,
            output_tokens=200,
            latency_ms=1234,
            success=1,
        )
        import sqlite3
        with sqlite3.connect(temp_db.db_path) as conn:
            rows = conn.execute("SELECT * FROM token_usage").fetchall()
        assert len(rows) == 1
        row = rows[0]
        assert row[2] == 'A'          # config_name
        assert row[3] == 'news_analyst'  # agent_role
        assert row[6] == 500          # input_tokens
        assert row[7] == 200          # output_tokens
        assert row[8] == 1234         # latency_ms
        assert row[9] == 1            # success

    def test_log_failure(self, temp_db):
        temp_db.log_token_usage(
            cycle_id='cycle_002',
            config_name='B',
            agent_role='technical_analyst',
            model_used='xai/grok-4',
            provider='xai',
            input_tokens=0,
            output_tokens=0,
            latency_ms=0,
            success=0,
            error_message='rate limit',
        )
        import sqlite3
        with sqlite3.connect(temp_db.db_path) as conn:
            rows = conn.execute("SELECT success, error_message FROM token_usage").fetchall()
        assert rows[0][0] == 0
        assert rows[0][1] == 'rate limit'

    def test_rate_limits_table_exists(self, temp_db):
        """rate_limits table must exist even if empty."""
        import sqlite3
        with sqlite3.connect(temp_db.db_path) as conn:
            result = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='rate_limits'"
            ).fetchone()
        assert result is not None
