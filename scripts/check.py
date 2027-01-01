import json, re, socket, datetime, urllib.request, urllib.robotparser
from urllib.parse import urlsplit

socket.setdefaulttimeout(20)
AGENT = "NuviaOffersBot"
SKIP = ("facebook.com", "instagram.com", "fb.com")
PATTERN = re.compile(r"(?:خصم|خصومات|تخفيضات)[^.<]{0,25}?\d{1,2}\s*[%٪]|\d{1,2}\s*[%٪]\s*(?:off|خصم)|تخفيضات|تنزيلات|\bsale\b", re.I)

def check(url):
    host = urlsplit(url).netloc.lower()
    if any(host == d or host.endswith("." + d) for d in SKIP):
        return {"state": "failed"}
    try:
        robots = urllib.robotparser.RobotFileParser(f"https://{host}/robots.txt")
        robots.read()
        if not robots.can_fetch(AGENT, url):
            return {"state": "failed"}
        req = urllib.request.Request(url, headers={"User-Agent": AGENT})
        html = urllib.request.urlopen(req).read(2_000_000).decode("utf-8", "ignore")
    except Exception:
        return {"state": "failed"}
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", html, flags=re.S | re.I)
    found = PATTERN.search(" ".join(text.split()))
    return {"state": "offer", "match": found.group(0)} if found else {"state": "none"}

stores = json.load(open("stores.json", encoding="utf-8"))
today = datetime.date.today().isoformat()
result = {s["url"]: {**check(s["url"]), "date": today} for s in stores}
json.dump(result, open("status.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
