import sys
from pathlib import Path

from scraper import scrape_gmb_reviews
from observer_agent import analyze_patterns, generate_system_prompt


def run(url: str) -> None:
    try:
        if "google.com/maps" not in url:
            raise ValueError("URL inválida. Use uma URL do Google Maps.")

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
