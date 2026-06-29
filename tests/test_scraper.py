import pytest
from scraper import validate_url, scrape_gmb_reviews
from unittest.mock import patch, MagicMock


def test_valid_google_maps_url():
    validate_url("https://www.google.com/maps/place/Hey+Peppers")


def test_valid_maps_with_cid():
    validate_url("https://maps.google.com/?cid=123456")


def test_invalid_url_raises():
    with pytest.raises(ValueError, match="URL inválida"):
        validate_url("https://www.instagram.com/heypeppers")


def test_empty_url_raises():
    with pytest.raises(ValueError, match="URL inválida"):
        validate_url("")


def test_scrape_raises_on_invalid_url():
    with pytest.raises(ValueError):
        scrape_gmb_reviews("https://www.facebook.com/business")


def test_scrape_raises_runtime_error_when_no_replies(monkeypatch):
    def fake_playwright_context():
        mock_page = MagicMock()
        mock_page.locator.return_value.all.return_value = []
        mock_page.locator.return_value.first = MagicMock()

        mock_browser = MagicMock()
        mock_browser.new_page.return_value = mock_page

        mock_pw = MagicMock()
        mock_pw.chromium.launch.return_value = mock_browser
        mock_pw.__enter__ = MagicMock(return_value=mock_pw)
        mock_pw.__exit__ = MagicMock(return_value=False)
        return mock_pw

    with patch("scraper.sync_playwright", return_value=fake_playwright_context()):
        with pytest.raises(RuntimeError, match="Nenhuma resposta"):
            scrape_gmb_reviews("https://www.google.com/maps/place/Test")
