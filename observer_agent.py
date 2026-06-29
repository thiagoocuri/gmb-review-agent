import json
import re
import os
import anthropic
from dotenv import load_dotenv

load_dotenv()

if not os.getenv("ANTHROPIC_API_KEY"):
    raise EnvironmentError(
        "ANTHROPIC_API_KEY não definida. Crie um arquivo .env com base no .env.example."
    )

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

    raw = response.content[0].text.strip()
    # Strip markdown code fences Claude may add despite "APENAS JSON" instruction
    raw = re.sub(r'^```(?:json)?\n?', '', raw)
    raw = re.sub(r'\n?```$', '', raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(
            f"Claude retornou JSON inválido: {e}\n\nResposta recebida (primeiros 300 chars): {raw[:300]}"
        ) from e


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
