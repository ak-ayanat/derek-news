import os
import json
import feedparser
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("Не найден GEMINI_API_KEY в файле .env")

client = genai.Client(api_key=api_key)

RSS_FEEDS = {
    "BBC World": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "The Guardian World": "https://www.theguardian.com/world/rss",
    "Reuters World": "https://news.google.com/rss/search?q=site:reuters.com/world+when:24h&hl=en-US&gl=US&ceid=US:en",
}

SYSTEM_PROMPT = """
Сен — қатаң бейтарап, эмоциясыз ақпараттық агенттіктің редакторысың (Reuters/AP стилі).
Міндетің: берілген ағылшын тіліндегі жаңалықты таза, сауатты, іскерлік-ақпараттық қазақ тіліне аударып, қысқаша түйіндеме жасау.

ҚАТАҢ ЕРЕЖЕЛЕР:
1. Барлық эмоциялық, бағалаушы сөздерді алып таста ("таңғаларлық", "сұмдық", "тарихи", "бірегей", "даулы" т.б.).
2. Тек құрғақ фактілерді қалдыр: кім, не, қайда, қашан, нақты сандар мен ресми мәлімдемелер.
3. Тақырып кликбейтсіз, қысқа әрі нақты болсын.
4. Жауапты тек JSON форматында қайтар:
{
  "title_kk": "Қысқа бейтарап тақырып",
  "summary_kk": "2-4 сөйлемнен тұратын құрғақ фактілер түйіндемесі",
  "category": "Әлем | Саясат | Экономика | Технология | Ғылым"
}
"""

def process_article(title: str, description: str) -> dict:
    user_text = f"Original Title: {title}\nOriginal Description: {description}"

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=user_text,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            temperature=0.1,
        ),
    )
    return json.loads(response.text)

def main():
    print("Собираю свежие мировые новости...\n")

    for source_name, feed_url in RSS_FEEDS.items():
        print(f"=== Источник: {source_name} ===")
        feed = feedparser.parse(feed_url)

        if not feed.entries:
            print("Не удалось получить записи.\n")
            continue

        entry = feed.entries[0]
        raw_title = entry.get("title", "")
        raw_summary = entry.get("summary", entry.get("description", ""))
        link = entry.get("link", "")

        print(f"Оригинал: {raw_title}")

        try:
            result = process_article(raw_title, raw_summary)
            print(f"[{result.get('category')}] {result.get('title_kk')}")
            print(f"{result.get('summary_kk')}")
            print(f"Дереккөз: {link}\n")
        except Exception as e:
            print(f"Ошибка обработки ИИ: {e}\n")

if __name__ == "__main__":
    main()
