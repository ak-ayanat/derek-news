import os
import json
import feedparser
from dotenv import load_dotenv
from google import genai
from google.genai import types
from supabase import create_client, Client

load_dotenv()

gemini_key = os.getenv("GEMINI_API_KEY")
supabase_url = os.getenv("SUPABASE_URL")
supabase_key = os.getenv("SUPABASE_SERVICE_KEY")

if not all([gemini_key, supabase_url, supabase_key]):
    raise ValueError("Проверь, что в .env есть GEMINI_API_KEY, SUPABASE_URL и SUPABASE_SERVICE_KEY")

client = genai.Client(api_key=gemini_key)
supabase: Client = create_client(supabase_url, supabase_key)

RSS_FEEDS = {
    "BBC World": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "The Guardian World": "https://www.theguardian.com/world/rss",
    "Reuters World": "https://news.google.com/rss/search?q=site:reuters.com/world+when:24h&hl=en-US&gl=US&ceid=US:en",
    "TechCrunch": "https://techcrunch.com/feed/",
    "Al Jazeera": "https://www.aljazeera.com/xml/rss/all.xml",
}

SYSTEM_PROMPT = """
Сен — қатаң бейтарап, эмоциясыз ақпараттық агенттіктің редакторысың (Reuters/AP стилі).
Міндетің: берілген ағылшын тіліндегі жаңалықты таза, сауатты, іскерлік-ақпараттық қазақ тіліне аударып, қысқаша түйіндеме жасау.

ҚАТАҢ ЕРЕЖЕЛЕР:
1. Тек таза қазақ кириллицасын қолдан. Түрік, орыс немесе басқа шетел сөздерін араластырма (тек халықаралық аббревиатураларды қалдыруға болады: FAA, БҰҰ, АҚШ, ЕО, НАТО).
2. Барлық эмоциялық, бағалаушы сөздерді алып таста ("таңғаларлық", "сұмдық", "тарихи", "бірегей", "даулы" т.б.).
3. Тек құрғақ фактілерді қалдыр: кім, не, қайда, қашан, нақты сандар мен ресми мәлімдемелер.
4. Тақырып кликбейтсіз, қысқа әрі нақты болсын.
5. Санатты дәл таңда:
   - "Әлем" — халықаралық оқиғалар, төтенше жағдайлар, көлік, сот істері
   - "Саясат" — үкімет, дипломатия, сайлау, заңдар
   - "Экономика" — нарықтар, инфляция, бизнес, сауда, мұнай
   - "Технология" — IT, ЖИ, ғарыш, компаниялар өнімдері
   - "Ғылым" — зерттеулер, медицина, климат
6. Жауапты тек JSON форматында қайтар:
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
    saved_count = 0
    skipped_count = 0

    for source_name, feed_url in RSS_FEEDS.items():
        print(f"=== Проверяю: {source_name} ===")
        feed = feedparser.parse(feed_url)

        for entry in feed.entries[:7]:
            link = entry.get("link", "")
            raw_title = entry.get("title", "")
            raw_summary = entry.get("summary", entry.get("description", ""))

            if not link:
                continue

            existing = supabase.table("articles").select("id").eq("source_url", link).execute()
            if existing.data:
                print(f"  [Пропуск — уже в базе] {raw_title[:60]}...")
                skipped_count += 1
                continue

            try:
                result = process_article(raw_title, raw_summary)
                record = {
                    "title_kk": result.get("title_kk", raw_title),
                    "summary_kk": result.get("summary_kk", ""),
                    "category": result.get("category", "Әлем"),
                    "source_name": source_name,
                    "source_url": link,
                }
                supabase.table("articles").insert(record).execute()
                print(f"  [Сохранено] [{record['category']}] {record['title_kk']}")
                saved_count += 1
            except Exception as e:
                print(f"  [Ошибка] {e}")

    print(f"\nГотово! Сохранено новых: {saved_count}, пропущено дубликатов: {skipped_count}")

if __name__ == "__main__":
    main()
