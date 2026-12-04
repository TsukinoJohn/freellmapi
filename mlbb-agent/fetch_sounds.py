"""Download a few CC0 sound effects from Freesound into sfx/<event>/.
The Freesound API is free for non-commercial use. Before earning money with the
channel, stop using it or arrange a commercial licence (see README).
"""
import csv
import json
import sys
import urllib.parse
import urllib.request

from common import ROOT

API = "https://freesound.org/apiv2/search/"
PER_EVENT = 3


def api_key():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "FREESOUND_API_KEY" and value.strip():
                return value.strip()
    sys.exit("Создайте файл .env со строкой FREESOUND_API_KEY=ваш_ключ")


def search(query, key):
    params = urllib.parse.urlencode({
        "query": query, "filter": 'license:"Creative Commons 0" duration:[0.2 TO 4]',
        "fields": "id,name,username,license,url,previews", "page_size": PER_EVENT})
    request = urllib.request.Request(f"{API}?{params}", headers={"Authorization": f"Token {key}"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)["results"]


def main():
    key = api_key()
    queries = json.loads((ROOT / "sounds.json").read_text(encoding="utf-8"))
    log = ROOT / "sounds_log.csv"
    is_new = not log.exists()
    with open(log, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(["file", "name", "author", "license", "page"])
        for event, query in queries.items():
            folder = ROOT / "sfx" / event
            folder.mkdir(parents=True, exist_ok=True)
            if len(list(folder.glob("*.mp3"))) >= PER_EVENT:
                print(f"{event}: звуки уже есть")
                continue
            try:
                for sound in search(query, key):
                    if "zero" not in sound["license"].lower() and sound["license"] != "Creative Commons 0":
                        continue
                    target = folder / f"{int(sound['id'])}.mp3"
                    if target.exists():
                        continue
                    with urllib.request.urlopen(sound["previews"]["preview-hq-mp3"], timeout=60) as r:
                        data = r.read()
                    target.write_bytes(data)
                    writer.writerow([f"{event}/{target.name}", sound["name"], sound["username"],
                                     sound["license"], sound["url"]])
                    print(f"{event}: {sound['name']}")
            except Exception as error:
                print(f"{event}: не удалось скачать ({error})")


if __name__ == "__main__":
    main()
