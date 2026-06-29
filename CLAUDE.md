# gmb-style-agent

CLI tool that scrapes Google My Business owner responses, analyzes the writing style via Claude API (two passes), and generates a Markdown system prompt for an AI to reply to future reviews mimicking the owner's voice.

## Stack

- Python 3.14 (`C:\Users\thiag\AppData\Local\Python\pythoncore-3.14-64\python.exe`)
- playwright (sync API) — headless Chromium scraping
- anthropic SDK — claude-sonnet-4-6
- python-dotenv — secrets management
- pytest — test suite

## Commands

```bash
# Install dependencies
pip install -r requirements.txt
python -m playwright install chromium

# Run
python agent.py "https://www.google.com/maps/place/YourBusiness"

# Tests
pytest tests/ -v
```

## Structure

```
agent.py              # CLI entry point — orchestrates the pipeline
scraper.py            # Playwright GMB review scraper
observer_agent.py     # Two-pass Claude analysis (patterns + system prompt)
tests/                # pytest suite (13 tests)
output_system_prompt.md  # Generated output (git-ignored)
```

## Important rules

- Never commit `.env` — use `.env.example` as template
- Output file `output_system_prompt.md` is git-ignored (generated at runtime)
- CSS selectors in `scraper.py` are obfuscated Google Maps classes — update if scraper returns 0 pairs
- Model: `claude-sonnet-4-6` — do not change without testing
