"""
Tests for utility functions in utils.py
"""

import pytest
import logging
import time
from scholar_doi_pipeline.utils import normalize_title, retry, setup_logging


class TestNormalizeTitle:
    """Test cases for normalize_title function"""

    def test_basic_normalization(self):
        """Test basic lowercase and whitespace normalization"""
        assert normalize_title("Attention Is All You Need") == "attention is all you need"

    def test_punctuation_removal(self):
        """Test removal of punctuation"""
        assert normalize_title("BERT: Pre-training of Deep Bidirectional Transformers") == \
               "bert pretraining of deep bidirectional transformers"

    def test_unicode_normalization(self):
        """Test Unicode NFKD normalization and accent removal"""
        assert normalize_title("Café René") == "cafe rene"
        assert normalize_title("Naïve Bayes") == "naive bayes"

    def test_multiple_spaces(self):
        """Test collapsing multiple spaces"""
        assert normalize_title("Deep    Learning    Networks") == "deep learning networks"

    def test_leading_trailing_whitespace(self):
        """Test removal of leading/trailing whitespace"""
        assert normalize_title("  Neural Networks  ") == "neural networks"

    def test_special_characters(self):
        """Test removal of special characters"""
        assert normalize_title("GANs (Generative Adversarial Networks)") == \
               "gans generative adversarial networks"

    def test_empty_string(self):
        """Test handling of empty string"""
        assert normalize_title("") == ""

    def test_numbers_preserved(self):
        """Test that numbers are preserved"""
        assert normalize_title("BERT-12 Model") == "bert12 model"


class TestRetryDecorator:
    """Test cases for retry decorator"""

    def test_successful_execution(self):
        """Test that successful execution doesn't retry"""
        call_count = 0

        @retry(max_attempts=3, backoff=0.1)
        def success_function():
            nonlocal call_count
            call_count += 1
            return "success"

        result = success_function()
        assert result == "success"
        assert call_count == 1

    def test_retry_on_failure(self):
        """Test that function retries on failure"""
        call_count = 0

        @retry(max_attempts=3, backoff=0.1, exceptions=(ValueError,))
        def failing_function():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("Temporary failure")
            return "success"

        result = failing_function()
        assert result == "success"
        assert call_count == 3

    def test_max_attempts_exceeded(self):
        """Test that exception is raised after max attempts"""
        call_count = 0

        @retry(max_attempts=3, backoff=0.1, exceptions=(ValueError,))
        def always_failing():
            nonlocal call_count
            call_count += 1
            raise ValueError("Always fails")

        with pytest.raises(ValueError, match="Always fails"):
            always_failing()

        assert call_count == 3

    def test_exponential_backoff(self):
        """Test that backoff time increases exponentially"""
        call_times = []

        @retry(max_attempts=3, backoff=0.1, exceptions=(ValueError,))
        def timed_failure():
            call_times.append(time.time())
            if len(call_times) < 3:
                raise ValueError("Retry")
            return "success"

        timed_failure()

        # Check that delays are within expected ranges
        # First delay: backoff * 2^0 + jitter = 0.1 + [0,1] = 0.1-1.1s
        # Second delay: backoff * 2^1 + jitter = 0.2 + [0,1] = 0.2-1.2s
        assert len(call_times) == 3
        delay1 = call_times[1] - call_times[0]
        delay2 = call_times[2] - call_times[1]

        # Check delays are at least the base backoff time
        assert delay1 >= 0.1, f"First delay {delay1} should be >= 0.1"
        assert delay2 >= 0.2, f"Second delay {delay2} should be >= 0.2"

        # Check total time is reasonable (with jitter, could be up to ~2.3s)
        total_time = call_times[2] - call_times[0]
        assert total_time >= 0.3, "Total time should be at least 0.3s (sum of base delays)"

    def test_specific_exception_handling(self):
        """Test that only specified exceptions are caught"""
        @retry(max_attempts=3, backoff=0.1, exceptions=(ValueError,))
        def wrong_exception():
            raise TypeError("Wrong exception type")

        # Should not retry TypeError, should raise immediately
        with pytest.raises(TypeError, match="Wrong exception type"):
            wrong_exception()


class TestSetupLogging:
    """Test cases for setup_logging function"""

    def test_logger_creation(self):
        """Test that logger is created correctly"""
        logger = setup_logging("INFO")
        assert logger.name == "scholar_doi_pipeline"
        assert logger.level == logging.INFO

    def test_debug_level(self):
        """Test DEBUG log level setting"""
        logger = setup_logging("DEBUG")
        assert logger.level == logging.DEBUG

    def test_warning_level(self):
        """Test WARNING log level setting"""
        logger = setup_logging("WARNING")
        assert logger.level == logging.WARNING

    def test_logger_has_handlers(self):
        """Test that logger has console handler"""
        logger = setup_logging("INFO")
        assert len(logger.handlers) > 0
        assert any(isinstance(h, logging.StreamHandler) for h in logger.handlers)

    def test_idempotent_calls(self):
        """Test that multiple calls don't add duplicate handlers"""
        logger1 = setup_logging("INFO")
        handler_count1 = len(logger1.handlers)

        logger2 = setup_logging("INFO")
        handler_count2 = len(logger2.handlers)

        # Should have the same number of handlers
        assert handler_count1 == handler_count2
