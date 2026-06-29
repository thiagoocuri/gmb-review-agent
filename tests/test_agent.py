import pytest
from unittest.mock import patch
from pathlib import Path
import sys
from agent import run

SAMPLE_URL = "https://www.google.com/maps/place/Hey+Peppers"

SAMPLE_PAIRS = [
    {"reviewer": "Luisa", "review_text": "Ótimo!", "owner_reply": "Thank you, Luisa!"},
    {"reviewer": "Fernando", "review_text": "Perfeito.", "owner_reply": "Obrigado, Fernando! 💛"},
]

SAMPLE_PATTERNS = {"tom_geral": "caloroso", "idioma_predominante": "misto"}
SAMPLE_PROMPT = "# System Prompt\nResponda com carinho."


def test_run_creates_output_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    with patch("agent.scrape_gmb_reviews", return_value=SAMPLE_PAIRS), \
         patch("agent.analyze_patterns", return_value=SAMPLE_PATTERNS), \
         patch("agent.generate_system_prompt", return_value=SAMPLE_PROMPT):
        run(SAMPLE_URL)

    output = tmp_path / "output_system_prompt.md"
    assert output.exists()
    assert "System Prompt" in output.read_text(encoding="utf-8")


def test_run_exits_1_on_invalid_url():
    with pytest.raises(SystemExit) as exc_info:
        run("https://www.facebook.com/invalid")
    assert exc_info.value.code == 1


def test_run_exits_1_on_scraper_runtime_error(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    with patch("agent.scrape_gmb_reviews", side_effect=RuntimeError("Nenhuma resposta")):
        with pytest.raises(SystemExit) as exc_info:
            run(SAMPLE_URL)
    assert exc_info.value.code == 1


def test_run_passes_cid_url_to_scraper():
    with patch("agent.scrape_gmb_reviews", side_effect=RuntimeError("no replies")) as mock:
        with pytest.raises(SystemExit):
            run("https://maps.google.com/?cid=123456")
    mock.assert_called_once()
