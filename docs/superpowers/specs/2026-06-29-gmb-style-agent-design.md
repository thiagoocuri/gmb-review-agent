# GMB Style Agent — Design Spec
**Date:** 2026-06-29

## O que é

Ferramenta CLI em Python que recebe a URL de um perfil do Google My Business, coleta as respostas do proprietário às avaliações via scraping, analisa o estilo e tom de escrita, e gera um system prompt operacional pronto para ser usado por uma IA dedicada a responder avaliações futuras no lugar do proprietário.

---

## Problema que resolve

Proprietários de negócios no Google recebem avaliações continuamente e precisar responder manualmente é trabalhoso. Uma IA pode responder automaticamente, mas só é útil se soar como o próprio dono — não como um robô genérico. Este agente extrai o padrão real de comunicação do proprietário a partir das respostas existentes e codifica esse padrão em instruções precisas para outra IA.

---

## Fluxo geral

```
python agent.py <url_gmb>
       ↓
 scraper.py
 Playwright abre o Google Maps, rola a aba de avaliações,
 coleta pares (texto_avaliação, resposta_proprietário)
 sem clicar em "Mais" — apenas texto visível
       ↓
 observer_agent.py — Passada 1: Observação
 Analisa o corpus de respostas e extrai padrões linguísticos
       ↓
 observer_agent.py — Passada 2: Síntese
 Transforma os padrões observados em um system prompt operacional
       ↓
 output_system_prompt.md gerado na raiz do projeto
```

---

## Componentes

### `scraper.py`

**Responsabilidade:** Coletar dados do GMB via Playwright (headless).

**Comportamento:**
- Abre a URL informada no browser headless
- Navega até a seção de avaliações do perfil
- Rola a página para carregar avaliações (máximo 15 scrolls para evitar loop infinito)
- Para cada avaliação que tiver resposta do proprietário, extrai:
  - Nome do avaliador (primeiro nome)
  - Texto da avaliação (visível, sem clicar em "Mais")
  - Resposta do proprietário (visível, sem clicar em "Mais")
- Retorna lista de dicts `[{reviewer, review_text, owner_reply}, ...]`
- Se encontrar menos de 5 respostas do proprietário, avisa no terminal que a amostra pode ser insuficiente mas continua

**Não faz:** Login, clique em "Mais", interação com CAPTCHA. Se bloqueado, lança exceção com mensagem clara.

---

### `observer_agent.py`

**Responsabilidade:** Analisar o corpus e gerar o system prompt via Claude API.

#### Passada 1 — Observação

Envia os pares coletados ao Claude com um prompt de análise estruturada. O Claude retorna um JSON com os padrões identificados:

```json
{
  "idioma_predominante": "misto PT/EN",
  "regra_de_idioma": "...",
  "abertura": "...",
  "fechamento": "...",
  "uso_do_nome": "...",
  "emojis": { "usa": true, "quais": ["💛", "🧡"], "quando": "..." },
  "frases_assinatura": ["It means a lot", "Thank you for the support"],
  "personalizacao": "...",
  "tom_geral": "...",
  "padrao_por_tipo": {
    "avaliacao_curta": "...",
    "avaliacao_detalhada": "...",
    "avaliacao_emocional": "..."
  }
}
```

#### Passada 2 — Síntese

Envia o JSON de observações ao Claude com um prompt que instrui a gerar um system prompt operacional. O output é o system prompt final em Markdown, com:

- **Identidade:** quem a IA representa e qual o objetivo
- **Tom e voz:** adjetivos que definem o estilo (caloroso, direto, bilíngue, etc.)
- **Regras de idioma:** quando usar PT, quando usar EN, quando misturar
- **Regras de abertura:** como começar cada resposta (uso do nome, saudação)
- **Regras de fechamento:** como terminar (emojis, frases de encerramento)
- **Personalização:** como adaptar a resposta ao conteúdo da avaliação
- **Respostas por tipo:**
  - Avaliação curta (1-2 linhas)
  - Avaliação detalhada
  - Avaliação emocional/pessoal
  - Avaliação negativa ou com crítica (inferido do tom geral, já que o corpus pode não ter exemplos)
- **Frases-chave:** lista de expressões reais do proprietário para usar naturalmente
- **O que nunca fazer:** comportamentos genéricos a evitar

---

### `agent.py`

**Responsabilidade:** Entry point. Orquestra scraper → observer → output.

```
Usage: python agent.py <url_gmb>
```

- Valida que a URL parece ser do Google Maps/GMB
- Chama `scraper.py`, imprime progresso no terminal
- Chama `observer_agent.py`, imprime progresso no terminal
- Salva o system prompt em `output_system_prompt.md` na pasta atual
- Imprime no terminal: número de avaliações coletadas, número de respostas do proprietário analisadas, caminho do arquivo gerado

---

## Stack

| Componente | Tecnologia |
|---|---|
| Linguagem | Python 3.14 |
| Scraping | `playwright` (sync API) |
| LLM | Anthropic SDK (`anthropic`) |
| Env vars | `python-dotenv` |
| Output | Arquivo `.md` local |

---

## Estrutura de pastas

```
gmb-style-agent/
├── agent.py                   # entry point
├── scraper.py                 # playwright scraping
├── observer_agent.py          # análise + geração do prompt
├── .env                       # ANTHROPIC_API_KEY (não commitado)
├── .env.example
├── .gitignore
├── requirements.txt
├── output_system_prompt.md    # gerado em runtime
└── docs/
    └── superpowers/
        └── specs/
            └── 2026-06-29-gmb-style-agent-design.md
```

---

## Variáveis de ambiente

```
ANTHROPIC_API_KEY=sk-ant-...
```

---

## Modelo Claude

Usar `claude-sonnet-4-6` para ambas as passadas do observer agent. Suficiente para análise linguística com boa qualidade e custo razoável.

---

## Casos de borda

| Situação | Comportamento |
|---|---|
| Menos de 5 respostas do proprietário | Avisa no terminal, continua mesmo assim |
| Nenhuma resposta do proprietário | Lança erro com mensagem clara |
| URL inválida (não é GMB/Maps) | Lança erro antes de abrir o browser |
| Google bloqueia o scraping | Exceção clara: "Não foi possível coletar avaliações. Tente novamente ou cole o texto manualmente." |
| Avaliações negativas ausentes no corpus | Observer Agent infere comportamento sugerido a partir do tom geral e adiciona seção explícita no prompt |

---

## O que está fora do escopo

- Interface web ou frontend de qualquer tipo
- Integração com GMB API oficial
- Postagem automática de respostas no Google
- Login na conta Google do proprietário
- Análise de avaliações sem resposta do proprietário
