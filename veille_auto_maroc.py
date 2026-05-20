"""
Veille Auto Maroc — Script hebdomadaire
Génère un rapport des actualités du marché automobile marocain
et le publie automatiquement dans Notion.
"""

import os
import json
import re
from datetime import datetime, timedelta
import anthropic
from notion_client import Client

ANTHROPIC_API_KEY  = os.environ["ANTHROPIC_API_KEY"]
NOTION_TOKEN       = os.environ["NOTION_TOKEN"]
NOTION_DATABASE_ID = os.environ["NOTION_DATABASE_ID"]

CATEGORIES = {
    "ventes":         "📊 Ventes & immatriculations",
    "nouveautes":     "🆕 Nouveautés & lancements",
    "electrique":     "⚡ Électrique & mobilité",
    "reglementation": "📋 Réglementation",
    "marque":         "🏷️ Actualité marques",
}


def get_week_label() -> str:
    today = datetime.today()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    return f"{monday.strftime('%d/%m/%Y')} – {sunday.strftime('%d/%m/%Y')}"


def fetch_news() -> list[dict]:
    """Interroge Claude avec web_search pour obtenir les actus de la semaine."""
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    prompt = f"""Tu es un agent de veille spécialisé dans le marché automobile au Maroc.

Ta mission : rechercher et synthétiser les principales actualités automobiles du Maroc
de la semaine en cours (semaine du {get_week_label()}).

Utilise l'outil web_search pour chercher des informations récentes sur :
- Les chiffres de ventes / immatriculations de véhicules au Maroc
- Les nouveaux modèles lancés ou annoncés sur le marché marocain
- L'électromobilité et véhicules hybrides au Maroc
- Les évolutions réglementaires (taxes, normes, douanes automobiles)
- Les actualités des constructeurs présents au Maroc (Dacia, Renault, Hyundai, Toyota, etc.)

Retourne UNIQUEMENT un objet JSON valide (sans backticks ni markdown) avec cette structure :
{{
  "items": [
    {{
      "title": "Titre court de l'actualité",
      "summary": "Résumé de 2-3 phrases en français.",
      "category": "ventes" | "nouveautes" | "electrique" | "reglementation" | "marque",
      "date": "date approximative ex: 18 mai 2026",
      "url": "URL source réelle trouvée via web_search"
    }}
  ]
}}

Important :
- Retourne entre 5 et 10 items.
- Utilise UNIQUEMENT des URLs trouvées via web_search, jamais des URLs inventées.
- Si tu ne trouves pas d'info récente sur une catégorie, ne l'inclus pas.
- Réponds UNIQUEMENT avec le JSON, sans texte autour.
"""

    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=4000,
        tools=[{"type": "web_search_20250305", "name": "web_search"}],
        messages=[{"role": "user", "content": prompt}],
    )

    raw_text = ""
    for block in response.content:
        if block.type == "text":
            raw_text += block.text

    clean = re.sub(r"```json|```", "", raw_text).strip()
    data = json.loads(clean)
    return data.get("items", [])


def publish_to_notion(items: list[dict]) -> str:
    """Crée une nouvelle page dans la base Notion et y insère le rapport."""
    notion = Client(auth=NOTION_TOKEN)
    week_label = get_week_label()

    # Regrouper par catégorie
    by_cat: dict[str, list] = {k: [] for k in CATEGORIES}
    for item in items:
        cat = item.get("category", "marque")
        if cat in by_cat:
            by_cat[cat].append(item)

    # Bloc d'introduction
    children = [
        {
            "object": "block",
            "type": "callout",
            "callout": {
                "rich_text": [{"type": "text", "text": {"content": f"Semaine du {week_label} — {len(items)} article(s) trouvé(s). Généré automatiquement par l'agent de veille."}}],
                "icon": {"emoji": "🚗"},
                "color": "blue_background",
            },
        }
    ]

    for cat_key, cat_label in CATEGORIES.items():
        cat_items = by_cat.get(cat_key, [])
        if not cat_items:
            continue

        children.append({
            "object": "block",
            "type": "heading_2",
            "heading_2": {
                "rich_text": [{"type": "text", "text": {"content": cat_label}}]
            },
        })

        for item in cat_items:
            children.append({
                "object": "block",
                "type": "heading_3",
                "heading_3": {
                    "rich_text": [{"type": "text", "text": {"content": item.get("title", "")}}]
                },
            })
            children.append({
                "object": "block",
                "type": "paragraph",
                "paragraph": {
                    "rich_text": [{"type": "text", "text": {"content": item.get("summary", "")}}]
                },
            })
            url = item.get("url", "")
            date_str = item.get("date", "")
            rich = [{"type": "text", "text": {"content": f"🔗 Source — {date_str}", "link": {"url": url}}}] if url else [
                {"type": "text", "text": {"content": date_str}}
            ]
            children.append({
                "object": "block",
                "type": "paragraph",
                "paragraph": {"rich_text": rich, "color": "gray"},
            })
            children.append({"object": "block", "type": "divider", "divider": {}})

    page = notion.pages.create(
        parent={"database_id": NOTION_DATABASE_ID},
        properties={
            "Name": {
                "title": [{"text": {"content": f"🚗 Veille Auto Maroc — {week_label}"}}]
            },
            "Date": {"date": {"start": datetime.today().strftime("%Y-%m-%d")}},
            "Statut": {"select": {"name": "Publié", "color": "green"}},
        },
        children=children,
    )

    return page["url"]


def run():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Démarrage de la veille Auto Maroc...")
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Semaine : {get_week_label()}")

    print(f"[{datetime.now().strftime('%H:%M:%S')}] Recherche des actualités en cours...")
    items = fetch_news()
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {len(items)} article(s) trouvé(s).")

    print(f"[{datetime.now().strftime('%H:%M:%S')}] Publication dans Notion...")
    page_url = publish_to_notion(items)

    print(f"[{datetime.now().strftime('%H:%M:%S')}] ✅ Rapport publié avec succès !")
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🔗 {page_url}")


if __name__ == "__main__":
    run()
