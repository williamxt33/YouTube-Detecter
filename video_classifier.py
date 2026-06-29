from ollama import chat
import requests
from bs4 import BeautifulSoup
from data_files import read_json, write_json

analyze_cache = read_json("analyze_cache.json")

def fetch_description(url):
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    try:
        response = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(response.text, "html.parser")

        title = soup.title.string if soup.title else ""

        desc_tag = soup.find("meta", attrs={"name": "description"})
        description = desc_tag["content"] if desc_tag else ""

        return {"title": title, "description": description}
    
    except Exception as e:
        print(f"Unable to retrieve video description: {e}")
        return {"title": "", "description": ""}

def classify_video_with_ai(title, description):
    prompt = f"""You are a video classification expert. Please help me determine whether the following video:

Title: {title}
Description: {description}

Please answer with only ONE word from exactly these three options, and do NOT add any extra explanation or quotes:
educational(Academic subjects, coding & tech, language learning, exam prep, practical skills.)
entertainment(other than educational video)
musical

Return ONLY the one word, no quotes, no punctuation, no extra text.
"""

    response = chat(model="phi3", messages=[
        {"role": "user", "content": prompt}
    ])

    raw = response['message']['content'].strip()

    for word in ["educational", "entertainment", "musical"]:
        if word in raw.lower():
            return word
    return None
        


def analyze_content(url):
    if url in analyze_cache:
        print(f"Cache Hit：{url}")
        return analyze_cache[url]

    print(f"Analyzing：{url}")
    title_desc = fetch_description(url)
    title = title_desc["title"]
    desc = title_desc["description"]

    result = classify_video_with_ai(title, desc)
    print(f"Classified Result：{result}")

    analyze_cache[url] = result
    write_json("analyze_cache.json", analyze_cache)

    print(result)
    return result 



__all__ = ["analyze_content"]

