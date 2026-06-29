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
