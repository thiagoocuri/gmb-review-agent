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
        feed.wait_for(timeout=3000)
    except Exception:
        return  # feed not found, reviews already fully loaded
    for _ in range(max_scrolls):
        feed.evaluate("el => el.scrollTop += el.clientHeight")
        page.wait_for_timeout(800)


def _extract_pairs(page: Page) -> list[dict]:
    # Assumed DOM structure within container:
    #   div.d4r55          → reviewer name block
    #   span.wiI7pd        → review text (reviewer's words)
    #   div.wiI7pd nth(0)  → owner reply label/header
    #   div.wiI7pd nth(1)  → owner reply text
    # These obfuscated class names may change — inspect page HTML if 0 pairs returned.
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
