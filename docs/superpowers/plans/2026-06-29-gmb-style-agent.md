# GMB Style Agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a CLI tool that scrapes Google My Business owner responses from any GMB profile URL, analyzes the writing style via Claude API in two passes, and generates an operational system prompt for an AI to respond to future reviews mimicking the owner's voice.

**Architecture:** Three-module pipeline — `scraper.py` collects review/reply pairs via Playwright headless browser, `observer_agent.py` runs two Claude API calls (analyze patterns → generate system prompt), and `agent.py` orchestrates the pipeline as a CLI entry point outputting a single Markdown file.

**Tech Stack:** Python 3.14, playwright (sync API), anthropic SDK, python-dotenv, pytest

## Global Constraints

- Python 3.14 — path: `C:\Users\thiag\AppData\Local\Python\pythoncore-3.14-64\python.exe`
- Use `playwright` sync API (not async)
- Claude model: `claude-sonnet-4-6`
- All file I/O must use UTF-8 encoding
- Never hardcode API keys — always via `.env` / `python-dotenv`
- No clicking on "Mais" / "More" links in scraper — read only visible text
- Max 15 scroll attempts in scraper
- Output file: `output_system_prompt.md` in current working directory

---

## File Structure

```
gmb-style-agent/
├── agent.py                        # CLI entry point — orchestrates the pipeline
├── scraper.py                      # Playwright scraping of GMB review pairs
├── observer_agent.py               # Two-pass Claude analysis + prompt generation
├── requirements.txt
├── .env                            # Not committed
├── .env.example
├── .gitignore
├── tests/
│   ├── __init__.py
│   ├── test_scraper.py
│   ├── test_observer_agent.py
│   └── test_agent.py
└── docs/
    └── superpowers/
        ├── specs/
        │   └── 2026-06-29-gmb-style-agent-design.md
        └── plans/
            └── 2026-06-29-gmb-style-agent.md
```

---

### Task 1: Project Scaffold

**Files:**
- Create: `requirements.txt`
- Create: `.env.example`
- Create: `.gitignore`
- Create: `tests/__init__.py`

**Interfaces:**
- Produces: working Python environment with all dependencies installed

- [ ] **Step 1: Create `requirements.txt`**

```
playwright==1.49.0
anthropic==0.40.0
python-dotenv==1.0.1
pytest==8.3.4
```

- [ ] **Step 2: Create `.env.example`**

```
ANTHROPIC_API_KEY=sk-ant-your-key-here
```

- [ ] **Step 3: Create `.gitignore`**

```
.env
__pycache__/
*.pyc
.pytest_cache/
output_system_prompt.md
```

- [ ] **Step 4: Create `tests/__init__.py`** (empty file)

- [ ] **Step 5: Install dependencies**

Run from `gmb-style-agent/` directory:

```
pip install -r requirements.txt
python -m playwright install chromium
```

Expected: all packages install without errors, Playwright downloads Chromium.

- [ ] **Step 6: Create `.env` with your real API key**

```
ANTHROPIC_API_KEY=sk-ant-...your-real-key-here...
```

- [ ] **Step 7: Initialize git and commit**

```bash
git init
git add requirements.txt .env.example .gitignore tests/__init__.py docs/
git commit -m "chore: project scaffold"
```

---

### Task 2: Scraper

**Files:**
- Create: `scraper.py`
- Create: `tests/test_scraper.py`

**Interfaces:**
- Produces: `validate_url(url: str) -> None` — raises `ValueError` if URL is not a Google Maps/GMB URL
- Produces: `scrape_gmb_reviews(url: str) -> list[dict]` — each dict: `{"reviewer": str, "review_text": str, "owner_reply": str}`

> **Note on selectors:** Google Maps uses obfuscated CSS class names (`jftiEf`, `d4r55`, `wiI7pd`) that may change without warning. If the scraper returns 0 pairs on a valid URL, inspect the page HTML and update the selectors in `_extract_pairs`.

- [ ] **Step 1: Write failing tests for URL validation**

Create `tests/test_scraper.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```
pytest tests/test_scraper.py -v
```

Expected: `ImportError` — scraper.py doesn't exist yet.

- [ ] **Step 3: Create `scraper.py`**

```python
from playwright.sync_api import sync_playwright, Page


_VALID_DOMAINS = ("google.com/maps", "maps.google.com", "goo.gl/maps")


def validate_url(url: str) -> None:
    if not url or not any(domain in url for domain in _VALID_DOMAINS):
        raise ValueError(
            f"URL inválida: '{url}'. Esperada uma URL do Google Maps "
            "(ex: https://www.google.com/maps/place/...)"
        )


def scrape_gmb_reviews(url: str) -> list[dict]:
    validate_url(url)
    pairs = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(locale="pt-BR")
        page.goto(url, wait_until="networkidle", timeout=30000)
        _navigate_to_reviews(page)
        _scroll_reviews(page, max_scrolls=15)
        pairs = _extract_pairs(page)
        browser.close()

    if not pairs:
        raise RuntimeError(
            "Nenhuma resposta do proprietário encontrada. "
            "Verifique se a URL está correta e se o perfil tem respostas a avaliações."
        )
    if len(pairs) < 5:
        print(
            f"Aviso: apenas {len(pairs)} respostas encontradas. "
            "A análise pode ser menos precisa com poucos exemplos."
        )

    return pairs


def _navigate_to_reviews(page: Page) -> None:
    try:
        # aria-label contains "Avaliações" (PT) or "Reviews" (EN)
        tab = page.locator('button[aria-label*="valia"], button[aria-label*="eview"]').first
        tab.click(timeout=5000)
        page.wait_for_timeout(2000)
    except Exception:
        pass  # already on reviews or single-section profile


def _scroll_reviews(page: Page, max_scrolls: int = 15) -> None:
    try:
        feed = page.locator('div[role="feed"]').first
        for _ in range(max_scrolls):
            feed.evaluate("el => el.scrollTop += el.clientHeight")
            page.wait_for_timeout(800)
    except Exception:
        pass  # feed not found, reviews already fully loaded


def _extract_pairs(page: Page) -> list[dict]:
    pairs = []
    containers = page.locator("div.jftiEf").all()

    for container in containers:
        try:
            reviewer = container.locator("div.d4r55").inner_text(timeout=1000).strip()
            reviewer = reviewer.split("\n")[0]

            review_text = ""
            try:
                review_text = container.locator("span.wiI7pd").inner_text(timeout=1000).strip()
            except Exception:
                pass

            owner_reply = ""
            try:
                # Owner reply text is the second wiI7pd inside the container
                owner_reply = container.locator("div.wiI7pd").nth(1).inner_text(timeout=1000).strip()
            except Exception:
                pass

            if owner_reply:
                pairs.append({
                    "reviewer": reviewer,
                    "review_text": review_text,
                    "owner_reply": owner_reply,
                })
        except Exception:
            continue

    return pairs
```

- [ ] **Step 4: Run validation tests**

```
pytest tests/test_scraper.py -v
```

Expected: all 4 tests PASS.

- [ ] **Step 5: Add scraping smoke test with mocked Playwright**

Add to `tests/test_scraper.py`:

```python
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
```

- [ ] **Step 6: Run all scraper tests**

```
pytest tests/test_scraper.py -v
```

Expected: all 6 tests PASS.

- [ ] **Step 7: Commit**

```bash
git add scraper.py tests/test_scraper.py
git commit -m "feat: add GMB scraper with Playwright"
```

---

### Task 3: Observer Agent — Pattern Analysis (Passada 1)

**Files:**
- Create: `observer_agent.py`
- Create: `tests/test_observer_agent.py`

**Interfaces:**
- Consumes: `list[dict]` from `scrape_gmb_reviews` — keys: `reviewer`, `review_text`, `owner_reply`
- Produces: `analyze_patterns(pairs: list[dict]) -> dict` — structured pattern dict with keys: `idioma_predominante`, `regra_de_idioma`, `abertura`, `fechamento`, `uso_do_nome`, `emojis`, `frases_assinatura`, `personalizacao`, `tom_geral`, `padrao_por_tipo`

- [ ] **Step 1: Write failing tests**

Create `tests/test_observer_agent.py`:

```python
import pytest
from unittest.mock import patch, MagicMock
from observer_agent import analyze_patterns

SAMPLE_PAIRS = [
    {"reviewer": "Luisa", "review_text": "Experiência incrível!", "owner_reply": "Luisa, teu depoimento nos emociona! 💛"},
    {"reviewer": "Fernando", "review_text": "Ótimos professores.", "owner_reply": "Muito obrigado pelo feedback, Fernando! 💛"},
    {"reviewer": "Bianca", "review_text": "Amo essa escola.", "owner_reply": "Thank you for the support, Bianca! Students like you are gold!"},
    {"reviewer": "Valmor", "review_text": "Ótimo atendimento.", "owner_reply": "Oh... thank you, Valmor! It means a lot! 🌶"},
    {"reviewer": "Gustavo", "review_text": "Me sinto em casa.", "owner_reply": "Gustavo, que alegria ler esse teu depoimento! 🧡"},
]

MOCK_ANALYSIS_JSON = """{
  "idioma_predominante": "misto PT/EN",
  "regra_de_idioma": "Respostas curtas tendem ao inglês; emocionais ao português",
  "abertura": "Usa o primeiro nome do avaliador na abertura",
  "fechamento": "Frase de agradecimento curta, às vezes com emoji",
  "uso_do_nome": "Sempre usa o primeiro nome, na abertura",
  "emojis": {"usa": true, "quais": ["💛", "🧡", "🌶"], "quando": "Em respostas emocionais"},
  "frases_assinatura": ["Thank you for the support", "It means a lot"],
  "personalizacao": "Média: às vezes cita conteúdo da avaliação",
  "tom_geral": "Caloroso, informal, bilíngue, próximo",
  "padrao_por_tipo": {
    "avaliacao_curta": "Resposta curta em inglês com nome",
    "avaliacao_detalhada": "Resposta longa em português espelhando sentimentos",
    "avaliacao_emocional": "Abre em português com nome, demonstra emoção genuína"
  }
}"""


def _mock_client(response_text: str) -> MagicMock:
    mock_response = MagicMock()
    mock_response.content = [MagicMock(text=response_text)]
    mock_client = MagicMock()
    mock_client.messages.create.return_value = mock_response
    return mock_client


def test_analyze_patterns_returns_dict_with_required_keys():
    with patch("observer_agent.anthropic.Anthropic", return_value=_mock_client(MOCK_ANALYSIS_JSON)):
        result = analyze_patterns(SAMPLE_PAIRS)

    assert isinstance(result, dict)
    for key in ("idioma_predominante", "frases_assinatura", "tom_geral", "padrao_por_tipo", "emojis"):
        assert key in result, f"Missing key: {key}"


def test_analyze_patterns_sends_all_replies_to_claude():
    mock_client = _mock_client(MOCK_ANALYSIS_JSON)

    with patch("observer_agent.anthropic.Anthropic", return_value=mock_client):
        analyze_patterns(SAMPLE_PAIRS)

    prompt_text = mock_client.messages.create.call_args.kwargs["messages"][0]["content"]
    assert "Luisa" in prompt_text
    assert "Gustavo" in prompt_text
```

- [ ] **Step 2: Run tests to verify they fail**

```
pytest tests/test_observer_agent.py -v
```

Expected: `ImportError` — observer_agent.py doesn't exist yet.

- [ ] **Step 3: Create `observer_agent.py` with `analyze_patterns`**

```python
import json
import anthropic
from dotenv import load_dotenv

load_dotenv()

_MODEL = "claude-sonnet-4-6"

_ANALYSIS_SYSTEM = (
    "Você é um linguista especializado em análise de estilo de comunicação. "
    "Sua tarefa é analisar respostas de proprietários de negócios a avaliações do Google "
    "e identificar padrões de escrita. "
    "Retorne APENAS um objeto JSON válido, sem markdown, sem explicações adicionais."
)

_ANALYSIS_PROMPT = """\
Analise as seguintes respostas do proprietário a avaliações do Google My Business.

RESPOSTAS DO PROPRIETÁRIO:
{replies_block}

Identifique os padrões e retorne um JSON com exatamente estes campos:
{{
  "idioma_predominante": "descrição do padrão de idioma usado",
  "regra_de_idioma": "quando usa português vs inglês vs mistura",
  "abertura": "como começa cada resposta (usa nome? qual idioma?)",
  "fechamento": "como termina cada resposta",
  "uso_do_nome": "como e quando usa o nome do avaliador",
  "emojis": {{
    "usa": true,
    "quais": ["lista", "de", "emojis"],
    "quando": "em que situações usa emojis"
  }},
  "frases_assinatura": ["lista de frases recorrentes do proprietário"],
  "personalizacao": "nível e tipo de personalização por avaliação",
  "tom_geral": "adjetivos que descrevem o tom (ex: caloroso, informal, próximo)",
  "padrao_por_tipo": {{
    "avaliacao_curta": "como responde avaliações de 1-2 linhas",
    "avaliacao_detalhada": "como responde avaliações longas e detalhadas",
    "avaliacao_emocional": "como responde avaliações emocionais ou pessoais"
  }}
}}"""


def analyze_patterns(pairs: list[dict]) -> dict:
    replies_block = _format_replies(pairs)
    prompt = _ANALYSIS_PROMPT.format(replies_block=replies_block)

    client = anthropic.Anthropic()
    response = client.messages.create(
        model=_MODEL,
        max_tokens=2000,
        system=_ANALYSIS_SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )

    return json.loads(response.content[0].text.strip())


def _format_replies(pairs: list[dict]) -> str:
    lines = []
    for i, pair in enumerate(pairs, 1):
        lines.append(f"--- Avaliação {i} ---")
        lines.append(f"Avaliador: {pair['reviewer']}")
        if pair["review_text"]:
            lines.append(f"Avaliação: {pair['review_text']}")
        lines.append(f"Resposta do proprietário: {pair['owner_reply']}")
        lines.append("")
    return "\n".join(lines)
```

- [ ] **Step 4: Run tests**

```
pytest tests/test_observer_agent.py -v
```

Expected: both tests PASS.

- [ ] **Step 5: Commit**

```bash
git add observer_agent.py tests/test_observer_agent.py
git commit -m "feat: add pattern analysis passada 1"
```

---

### Task 4: Observer Agent — Prompt Generation (Passada 2)

**Files:**
- Modify: `observer_agent.py` (add `generate_system_prompt`)
- Modify: `tests/test_observer_agent.py` (add tests)

**Interfaces:**
- Consumes: `patterns: dict` from `analyze_patterns`; `sample_replies: list[str]` (up to 5 raw owner reply strings)
- Produces: `generate_system_prompt(patterns: dict, sample_replies: list[str]) -> str` — Markdown string with the complete operational system prompt

- [ ] **Step 1: Write failing tests**

Add to `tests/test_observer_agent.py`:

```python
from observer_agent import generate_system_prompt

SAMPLE_PATTERNS = {
    "idioma_predominante": "misto PT/EN",
    "regra_de_idioma": "Curtas em inglês; emocionais em português",
    "abertura": "Usa o primeiro nome do avaliador",
    "fechamento": "Frase curta de agradecimento",
    "uso_do_nome": "Sempre na abertura",
    "emojis": {"usa": True, "quais": ["💛", "🧡"], "quando": "respostas emocionais"},
    "frases_assinatura": ["Thank you for the support", "It means a lot"],
    "personalizacao": "Média",
    "tom_geral": "Caloroso, informal, bilíngue",
    "padrao_por_tipo": {
        "avaliacao_curta": "Resposta curta em inglês",
        "avaliacao_detalhada": "Resposta longa em português",
        "avaliacao_emocional": "Abre em português com nome",
    },
}

SAMPLE_REPLIES = [
    "Thank you for the support, Luisa! It means a lot! 💛",
    "Gustavo, que alegria ler esse teu depoimento! 🧡",
]

MOCK_SYSTEM_PROMPT = """\
# System Prompt: Respondedor de Avaliações

## Identidade
Você é um assistente que responde avaliações do Google em nome do proprietário.

## Tom e Voz
Caloroso, informal e bilíngue (PT/EN).
"""


def test_generate_system_prompt_returns_non_empty_string():
    with patch("observer_agent.anthropic.Anthropic", return_value=_mock_client(MOCK_SYSTEM_PROMPT)):
        result = generate_system_prompt(SAMPLE_PATTERNS, SAMPLE_REPLIES)

    assert isinstance(result, str)
    assert len(result) > 50


def test_generate_system_prompt_passes_patterns_and_examples_to_claude():
    mock_client = _mock_client(MOCK_SYSTEM_PROMPT)

    with patch("observer_agent.anthropic.Anthropic", return_value=mock_client):
        generate_system_prompt(SAMPLE_PATTERNS, SAMPLE_REPLIES)

    prompt_text = mock_client.messages.create.call_args.kwargs["messages"][0]["content"]
    assert "Thank you for the support" in prompt_text
    assert "misto PT/EN" in prompt_text
    assert "Gustavo" in prompt_text
```

- [ ] **Step 2: Run tests to verify they fail**

```
pytest tests/test_observer_agent.py::test_generate_system_prompt_returns_non_empty_string -v
```

Expected: `ImportError` or `AttributeError` — function doesn't exist yet.

- [ ] **Step 3: Add `generate_system_prompt` to `observer_agent.py`**

Add after `_format_replies`:

```python
_GENERATION_SYSTEM = (
    "Você é um especialista em redação de instruções para IA. "
    "Sua tarefa é transformar uma análise de estilo de comunicação em um system prompt "
    "operacional, claro e acionável, para uma IA que responderá avaliações do Google My Business "
    "no lugar do proprietário real."
)

_GENERATION_PROMPT = """\
Com base na análise de estilo abaixo, crie um system prompt completo em Markdown
para uma IA que responderá avaliações futuras do Google My Business exatamente como este proprietário faria.

ANÁLISE DE ESTILO:
{patterns_json}

EXEMPLOS REAIS DE RESPOSTAS DO PROPRIETÁRIO:
{examples_block}

O system prompt deve conter estas 9 seções obrigatórias:
1. **Identidade** — quem a IA representa e qual é o objetivo
2. **Tom e Voz** — adjetivos e descrição do estilo de comunicação
3. **Regras de Idioma** — quando usar português, inglês ou mistura, com exemplos concretos
4. **Estrutura de Resposta** — como abrir, desenvolver e fechar cada resposta
5. **Uso do Nome** — como e quando usar o nome do avaliador
6. **Emojis** — quais usar, quando e com que frequência
7. **Frases-Chave** — expressões reais do proprietário para usar naturalmente (lista)
8. **Respostas por Tipo** — instruções específicas para:
   - Avaliação curta (1-2 linhas)
   - Avaliação detalhada e pessoal
   - Avaliação emocional / tocante
   - Avaliação negativa ou com crítica (mesmo sem exemplos no corpus — infira pelo tom geral)
9. **O Que Nunca Fazer** — comportamentos genéricos a evitar

Escreva o system prompt em primeira pessoa (dirigido à IA), em português, claro e direto.\
"""


def generate_system_prompt(patterns: dict, sample_replies: list[str]) -> str:
    patterns_json = json.dumps(patterns, ensure_ascii=False, indent=2)
    examples_block = "\n".join(f"- {reply}" for reply in sample_replies)
    prompt = _GENERATION_PROMPT.format(
        patterns_json=patterns_json,
        examples_block=examples_block,
    )

    client = anthropic.Anthropic()
    response = client.messages.create(
        model=_MODEL,
        max_tokens=4000,
        system=_GENERATION_SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )

    return response.content[0].text.strip()
```

- [ ] **Step 4: Run all observer_agent tests**

```
pytest tests/test_observer_agent.py -v
```

Expected: all 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add observer_agent.py tests/test_observer_agent.py
git commit -m "feat: add system prompt generation passada 2"
```

---

### Task 5: CLI Orchestrator

**Files:**
- Create: `agent.py`
- Create: `tests/test_agent.py`

**Interfaces:**
- Consumes: `scrape_gmb_reviews(url: str) -> list[dict]` from `scraper.py`
- Consumes: `analyze_patterns(pairs: list[dict]) -> dict` from `observer_agent.py`
- Consumes: `generate_system_prompt(patterns: dict, sample_replies: list[str]) -> str` from `observer_agent.py`
- Produces: `output_system_prompt.md` in current working directory; exits with code 0 on success, 1 on error

- [ ] **Step 1: Write failing tests**

Create `tests/test_agent.py`:

```python
import pytest
from unittest.mock import patch
from pathlib import Path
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
```

- [ ] **Step 2: Run tests to verify they fail**

```
pytest tests/test_agent.py -v
```

Expected: `ImportError` — agent.py doesn't exist yet.

- [ ] **Step 3: Create `agent.py`**

```python
import sys
from pathlib import Path

from scraper import scrape_gmb_reviews
from observer_agent import analyze_patterns, generate_system_prompt


def run(url: str) -> None:
    try:
        print(f"\n[1/3] Coletando avaliações de: {url}")
        pairs = scrape_gmb_reviews(url)
        print(f"      ✓ {len(pairs)} respostas do proprietário encontradas")

        print("[2/3] Analisando padrões de escrita...")
        patterns = analyze_patterns(pairs)
        print("      ✓ Padrões identificados")

        print("[3/3] Gerando system prompt...")
        sample_replies = [p["owner_reply"] for p in pairs[:5]]
        prompt = generate_system_prompt(patterns, sample_replies)
        print("      ✓ System prompt gerado")

        output_path = Path("output_system_prompt.md")
        output_path.write_text(prompt, encoding="utf-8")
        print(f"\nPronto! System prompt salvo em: {output_path.resolve()}\n")

    except (ValueError, RuntimeError) as e:
        print(f"\nErro: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\nErro inesperado: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: python agent.py <url_google_maps>")
        print('Exemplo: python agent.py "https://www.google.com/maps/place/Hey+Peppers"')
        sys.exit(1)

    run(sys.argv[1])
```

- [ ] **Step 4: Run all tests**

```
pytest tests/ -v
```

Expected: all tests PASS.

- [ ] **Step 5: End-to-end manual test**

Run with a real GMB URL:

```
python agent.py "https://www.google.com/maps/place/Hey+Peppers+Santo+Augusto"
```

Expected terminal output:
```
[1/3] Coletando avaliações de: https://...
      ✓ N respostas do proprietário encontradas
[2/3] Analisando padrões de escrita...
      ✓ Padrões identificados
[3/3] Gerando system prompt...
      ✓ System prompt gerado

Pronto! System prompt salvo em: C:\...\output_system_prompt.md
```

Open `output_system_prompt.md` and verify it contains all 9 sections: Identidade, Tom e Voz, Regras de Idioma, Estrutura de Resposta, Uso do Nome, Emojis, Frases-Chave, Respostas por Tipo, O Que Nunca Fazer.

- [ ] **Step 6: Commit**

```bash
git add agent.py tests/test_agent.py
git commit -m "feat: add CLI orchestrator — agent complete"
```
