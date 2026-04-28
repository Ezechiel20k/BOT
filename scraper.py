import requests
from bs4 import BeautifulSoup
import logging
import re

logger = logging.getLogger(__name__)

SITE_URL = "https://johnnygaming.org"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 11; Mobile) AppleWebKit/537.36 Chrome/91.0 Mobile Safari/537.36"
}

def search_game(game_name: str) -> list:
    """
    Recherche tous les articles contenant le nom du jeu sur johnnygaming.org.
    Retourne une liste de dicts triés du plus récent au plus ancien.
    """
    results = []
    try:
        search_url = f"{SITE_URL}/search?q={requests.utils.quote(game_name)}"
        response = requests.get(search_url, headers=HEADERS, timeout=10)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        # Récupérer tous les articles de la page de résultats
        articles = soup.find_all("article")
        if not articles:
            articles = soup.find_all(class_=lambda c: c and ("post" in c.lower() or "item" in c.lower()))

        if not articles:
            logger.warning(f"Aucun article trouvé pour: {game_name}")
            return []

        for article in articles:
            # Extraire le titre de l'article depuis la liste de résultats
            title_tag = article.find(["h2", "h3", "h1"])
            title = title_tag.get_text(strip=True) if title_tag else None

            # Filtrer : garder uniquement les articles dont le titre contient le nom cherché
            if title and game_name.lower() not in title.lower():
                continue

            # Extraire le lien
            link_tag = article.find("a", href=True)
            if not link_tag:
                continue
            href = link_tag["href"]
            article_url = href if href.startswith("http") else SITE_URL + href

            # Scraper l'article complet
            data = scrape_article(article_url)
            if data:
                results.append(data)

        # Si aucun résultat avec filtre strict, relancer sans filtre titre
        if not results:
            for article in articles:
                link_tag = article.find("a", href=True)
                if not link_tag:
                    continue
                href = link_tag["href"]
                article_url = href if href.startswith("http") else SITE_URL + href
                data = scrape_article(article_url)
                if data:
                    results.append(data)

        return results

    except Exception as e:
        logger.error(f"Erreur search_game: {e}")
        return []


def scrape_article(article_url: str) -> dict | None:
    """
    Scrape un article pour extraire titre, images et infos.
    """
    try:
        response = requests.get(article_url, headers=HEADERS, timeout=10)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        # ─── TITRE ───────────────────────────────────────
        title = None
        title_tag = soup.find("h1", class_=lambda c: c and "post" in c.lower()) \
                    or soup.find("h1") \
                    or soup.find("h2", class_=lambda c: c and "post" in c.lower())
        if title_tag:
            title = title_tag.get_text(strip=True)

        if not title:
            title_meta = soup.find("meta", property="og:title")
            if title_meta:
                title = title_meta.get("content", "Jeu inconnu")

        # ─── IMAGES ──────────────────────────────────────
        images = []

        # Image og: en premier
        og_image = soup.find("meta", property="og:image")
        if og_image and og_image.get("content"):
            images.append(og_image["content"])

        # Images dans le corps de l'article
        post_body = soup.find(class_=lambda c: c and ("post-body" in c or "entry-content" in c or "post-content" in c))
        if post_body:
            for img in post_body.find_all("img", src=True):
                src = img.get("src") or img.get("data-src", "")
                if src.startswith("http") and src not in images:
                    src = upgrade_blogger_image(src)
                    images.append(src)

        # Dédupliquer et prendre exactement 5 images max
        images = list(dict.fromkeys(images))[:5]

        return {
            "title": title or "Jeu sans titre",
            "url": article_url,
            "images": images,
        }

    except Exception as e:
        logger.error(f"Erreur scrape_article ({article_url}): {e}")
        return None


def get_password_from_url(url: str) -> str | None:
    """
    Scrape un article et extrait le mot de passe.
    """
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        full_text = soup.get_text(separator="\n")
        lines = [line.strip() for line in full_text.split("\n") if line.strip()]

        for i, line in enumerate(lines):
            if "MOT DE PASSE" in line.upper() or "MOT_DE_PASSE" in line.upper() or "PASSWORD" in line.upper():
                if i + 1 < len(lines):
                    value = lines[i + 1].strip()
                    if "aucun" in value.lower() or "no password" in value.lower() or "none" in value.lower():
                        return None
                    return value

        all_elements = soup.find_all(string=lambda text: text and "MOT DE PASSE" in text.upper())
        for el in all_elements:
            parent = el.parent
            siblings = list(parent.parent.children)
            for i, sib in enumerate(siblings):
                if hasattr(sib, 'get_text') and "MOT DE PASSE" in sib.get_text().upper():
                    next_sib = siblings[i + 1] if i + 1 < len(siblings) else None
                    if next_sib and hasattr(next_sib, 'get_text'):
                        value = next_sib.get_text(strip=True)
                        if value:
                            if "aucun" in value.lower():
                                return None
                            return value

        return None

    except Exception as e:
        logger.error(f"Erreur get_password_from_url: {e}")
        return None


def upgrade_blogger_image(url: str) -> str:
    """
    Convertit les URLs d'images Blogger basse résolution en haute résolution.
    """
    url = re.sub(r"/s\d+-c/", "/s1200/", url)
    url = re.sub(r"/s\d+/", "/s1200/", url)
    return url
