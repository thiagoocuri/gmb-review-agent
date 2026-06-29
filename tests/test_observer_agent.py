import pytest
from unittest.mock import patch, MagicMock
from observer_agent import analyze_patterns, generate_system_prompt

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
