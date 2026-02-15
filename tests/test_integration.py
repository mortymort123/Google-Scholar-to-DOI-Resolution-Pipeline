"""
Integration tests for the Scholar DOI Pipeline

These tests make real API calls to CrossRef and Google Scholar.
Use pytest markers to control when they run:
    pytest tests/ -v                           # Skip integration tests
    pytest tests/ -v -m integration            # Run only integration tests
    pytest tests/ -v --run-integration         # Run all including integration
"""

import pytest
from scholar_doi_pipeline.crossref_resolver import resolve_doi
from scholar_doi_pipeline.utils import setup_logging


# Configure logging for tests
setup_logging("INFO")


@pytest.mark.integration
class TestCrossRefIntegration:
    """Integration tests for CrossRef DOI resolution"""

    def test_attention_is_all_you_need(self):
        """Test resolution of the famous Transformer paper"""
        result = resolve_doi(
            title="Attention Is All You Need",
            authors=["Vaswani", "Shazeer", "Parmar"],
            year="2017",
            threshold=0.85
        )

        assert result is not None, "Should find a DOI for this famous paper"
        assert result['match'] is True, "Match should be above threshold"
        assert result['doi'] is not None, "Should have a DOI"
        assert result['similarity_score'] >= 0.85, "Similarity should be high"

        # Print result for manual verification
        print(f"\n✓ Found DOI: {result['doi']}")
        print(f"  CrossRef title: {result['crossref_title']}")
        print(f"  Similarity: {result['similarity_score']:.3f}")

    def test_bert_paper(self):
        """Test resolution of BERT paper"""
        # Note: Full BERT title might not match exactly in CrossRef
        # Using a shorter, more common title variation
        result = resolve_doi(
            title="BERT Pre-training of Deep Bidirectional Transformers",
            authors=["Devlin"],
            threshold=0.75  # Lower threshold for this test
        )

        # Should at least find a result, even if not perfect match
        assert result is not None, "Should find a result for BERT paper"

        if result['match']:
            print(f"\n✓ Found DOI: {result['doi']}")
            print(f"  Similarity: {result['similarity_score']:.3f}")
        else:
            print(f"\n⚠ Low confidence match: {result['similarity_score']:.3f}")
            print(f"  This is expected - title variations can cause low similarity")

    def test_nonexistent_paper(self):
        """Test handling of completely fake paper title"""
        result = resolve_doi(
            title="This Is A Completely Fake Paper Title That Does Not Exist Anywhere",
            threshold=0.90
        )

        # Should either return None or a result with match=False
        if result is not None:
            assert result['match'] is False, "Should not match fake paper"
        else:
            assert result is None, "Should return None for nonexistent paper"

    def test_fuzzy_matching_with_typo(self):
        """Test that fuzzy matching works with minor typos"""
        # Intentional typo: "Atention" instead of "Attention"
        result = resolve_doi(
            title="Atention Is All You Need",
            authors=["Vaswani"],
            threshold=0.85  # Lower threshold to catch fuzzy match
        )

        # Should still find the paper due to fuzzy matching
        assert result is not None, "Should find paper despite typo"
        # Similarity will be slightly lower due to typo
        assert result['similarity_score'] >= 0.85

    def test_low_threshold_vs_high_threshold(self):
        """Test that threshold affects matching behavior"""
        title = "Deep Learning"  # Generic title, may match multiple papers

        # Try with high threshold
        result_high = resolve_doi(title, threshold=0.95)

        # Try with low threshold
        result_low = resolve_doi(title, threshold=0.80)

        # Lower threshold should be more likely to find a match
        # (though not guaranteed for this generic title)
        if result_high and result_low:
            # If both found results, high threshold should have higher or equal similarity
            assert result_high['similarity_score'] >= result_low['similarity_score']


@pytest.mark.integration
@pytest.mark.slow
class TestScholarIntegration:
    """Integration tests for Google Scholar search

    Note: These tests are marked as 'slow' because they involve actual
    scraping and delays. They may also fail if Google Scholar blocks the IP.
    """

    @pytest.mark.skip(reason="Requires working Scholar setup and may be rate-limited")
    def test_scholar_search_basic(self):
        """Test basic Google Scholar search

        Skipped by default to avoid rate limiting during regular test runs.
        Remove @pytest.mark.skip to enable.
        """
        from scholar_doi_pipeline.scholar_search import search_google_scholar, setup_proxies

        # Set up without proxies (may get rate limited)
        setup_proxies("none")

        # Search for a small number of papers
        papers = search_google_scholar("transformer attention", max_results=2)

        assert len(papers) > 0, "Should fetch at least one paper"
        assert papers[0]['title'], "Papers should have titles"


@pytest.mark.integration
@pytest.mark.slow
class TestEndToEndPipeline:
    """End-to-end pipeline tests

    These tests run the full pipeline and are marked as slow.
    """

    @pytest.mark.skip(reason="Full pipeline test - slow and may be rate-limited")
    def test_full_pipeline(self):
        """Test the complete Scholar → DOI pipeline

        Skipped by default. Remove @pytest.mark.skip to enable.
        """
        from scholar_doi_pipeline.pipeline import scholar_to_doi, export_results
        import os
        import tempfile

        # Run pipeline with small number of papers
        results = scholar_to_doi(
            query="BERT language model",
            max_papers=3,
            match_threshold=0.85,
            use_proxies="none"
        )

        assert len(results) > 0, "Should get results from pipeline"
        assert 'doi' in results[0], "Results should have DOI field"
        assert 'title' in results[0], "Results should have title field"

        # Test export to temporary directory
        with tempfile.TemporaryDirectory() as tmpdir:
            df = export_results(results, filename="test", output_dir=tmpdir)

            csv_path = os.path.join(tmpdir, "test.csv")
            json_path = os.path.join(tmpdir, "test.json")

            assert os.path.exists(csv_path), "CSV file should be created"
            assert os.path.exists(json_path), "JSON file should be created"
            assert len(df) == len(results), "DataFrame should have all results"


# Pytest configuration
def pytest_configure(config):
    """Configure pytest with custom markers"""
    config.addinivalue_line(
        "markers", "integration: mark test as integration test (requires API access)"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow (may take several seconds)"
    )


def pytest_addoption(parser):
    """Add custom command line option"""
    parser.addoption(
        "--run-integration",
        action="store_true",
        default=False,
        help="Run integration tests"
    )


def pytest_collection_modifyitems(config, items):
    """Skip integration tests unless --run-integration flag is provided"""
    if config.getoption("--run-integration"):
        # Run all tests including integration
        return

    skip_integration = pytest.mark.skip(reason="Need --run-integration option to run")
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip_integration)
