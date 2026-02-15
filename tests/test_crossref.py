"""
Tests for CrossRef DOI resolution
"""

import pytest
from unittest.mock import Mock, patch
from scholar_doi_pipeline.crossref_resolver import resolve_doi


class TestResolveDOI:
    """Test cases for resolve_doi function"""

    @patch('scholar_doi_pipeline.crossref_resolver.requests.get')
    def test_exact_match(self, mock_get):
        """Test DOI resolution with exact title match"""
        # Mock CrossRef API response
        mock_response = Mock()
        mock_response.json.return_value = {
            "message": {
                "items": [
                    {
                        "DOI": "10.48550/arXiv.1706.03762",
                        "title": ["Attention Is All You Need"],
                        "score": 15.5
                    }
                ]
            }
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        result = resolve_doi("Attention Is All You Need", authors=["Vaswani"])

        assert result is not None
        assert result['doi'] == "10.48550/arXiv.1706.03762"
        assert result['match'] is True
        assert result['similarity_score'] == 1.0  # Exact match
        assert result['crossref_title'] == "Attention Is All You Need"
        assert 'doi_url' in result

    @patch('scholar_doi_pipeline.crossref_resolver.requests.get')
    def test_fuzzy_match(self, mock_get):
        """Test DOI resolution with fuzzy title match"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "message": {
                "items": [
                    {
                        "DOI": "10.1234/example",
                        "title": ["Deep Learning Networks for Image Recognition"],
                        "score": 12.0
                    }
                ]
            }
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        result = resolve_doi(
            "Deep Learning for Image Recognition",
            threshold=0.85  # Lower threshold for fuzzy match
        )

        assert result is not None
        assert result['doi'] == "10.1234/example"
        assert 0.85 <= result['similarity_score'] < 1.0
        assert result['match'] is True

    @patch('scholar_doi_pipeline.crossref_resolver.requests.get')
    def test_no_match_below_threshold(self, mock_get):
        """Test that low similarity results are marked as no match"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "message": {
                "items": [
                    {
                        "DOI": "10.1234/different",
                        "title": ["Completely Different Paper Title"],
                        "score": 8.0
                    }
                ]
            }
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        result = resolve_doi("Deep Learning Networks", threshold=0.90)

        # Should still return result but with match=False
        assert result is not None
        assert result['match'] is False
        assert result['similarity_score'] < 0.90

    @patch('scholar_doi_pipeline.crossref_resolver.requests.get')
    def test_no_results(self, mock_get):
        """Test handling of empty results from CrossRef"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "message": {
                "items": []
            }
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        result = resolve_doi("Nonexistent Paper Title")
        assert result is None

    @patch('scholar_doi_pipeline.crossref_resolver.requests.get')
    def test_api_failure(self, mock_get):
        """Test handling of API request failure"""
        # Mock a network error that will trigger retry
        mock_get.side_effect = Exception("Network error")

        result = resolve_doi("Test Paper")
        assert result is None

    @patch('scholar_doi_pipeline.crossref_resolver.requests.get')
    def test_best_match_selection(self, mock_get):
        """Test that the best matching result is selected from multiple results"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "message": {
                "items": [
                    {
                        "DOI": "10.1234/worse",
                        "title": ["Some Different Paper"],
                        "score": 10.0
                    },
                    {
                        "DOI": "10.1234/best",
                        "title": ["Deep Learning Networks"],  # Exact match
                        "score": 15.0
                    },
                    {
                        "DOI": "10.1234/medium",
                        "title": ["Deep Learning Network Applications"],
                        "score": 12.0
                    }
                ]
            }
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        result = resolve_doi("Deep Learning Networks", threshold=0.85)

        # Should select the best matching result by similarity, not CrossRef score
        assert result is not None
        assert result['doi'] == "10.1234/best"
        assert result['similarity_score'] == 1.0

    @patch('scholar_doi_pipeline.crossref_resolver.requests.get')
    def test_with_author_and_year(self, mock_get):
        """Test that author and year parameters are used in API request"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "message": {
                "items": [
                    {
                        "DOI": "10.1234/test",
                        "title": ["Test Paper"],
                        "score": 10.0
                    }
                ]
            }
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        resolve_doi("Test Paper", authors=["Smith", "Jones"], year="2020")

        # Check that the API was called with author parameter
        call_args = mock_get.call_args
        params = call_args[1]['params']
        assert 'query.author' in params
        assert params['query.author'] == "Smith"  # Should use first author's last name

    @patch('scholar_doi_pipeline.crossref_resolver.requests.get')
    def test_missing_title_in_response(self, mock_get):
        """Test handling of malformed response with missing title"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "message": {
                "items": [
                    {
                        "DOI": "10.1234/notitle",
                        # Missing 'title' field
                        "score": 10.0
                    }
                ]
            }
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        result = resolve_doi("Test Paper")
        # Should handle gracefully and return None
        assert result is None
