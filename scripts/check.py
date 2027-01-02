import csv, io, json, re, socket, datetime, urllib.request, urllib.robotparser
from urllib.parse import urlsplit

socket.setdefaulttimeout(20)
AGENT = "NuviaOffersBot"
SKIP = ("facebook.com", "instagram.com", "fb.com")
PATTERN = re.compile(r"(?:خصم|خصومات|تخفيضات)[^.<]{0,25}?\d{1,2}\s*[%٪]|\d{1,2}\s*[%٪]\s*(?:off|خصم)|تخفيضات|تنزيلات|\bsale\b", re.I)

OLD_PRICE = re.compile(r"<(?:del|s)\b[^>]*>(?:\s|<[^>]+>)*[\d٠-٩]|(?:before-price|price-before|old-price|price--compare)[^>]*>(?:\s|<[^>]+>)*[\d٠-٩]|\"is_on_sale\"\s*:\s*true", re.I)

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
    if found:
        return {"state": "offer", "match": found.group(0)}
    if OLD_PRICE.search(html):
        return {"state": "offer", "match": "أسعار مخفضة"}
    return {"state": "none"}

def sync_from_sheet():
    try:
        link = open("sheet_url.txt", encoding="utf-8").read().strip()
    except FileNotFoundError:
        return
    if not link:
        return
    data = urllib.request.urlopen(link).read().decode("utf-8-sig")
    rows = csv.DictReader(io.StringIO(data))
    need = {"الاسم", "الرابط", "القسم", "الدولة"}
    if not need <= set(rows.fieldnames or []):
        raise SystemExit("Sheet columns are missing; stores.json was not changed")
    found = []
    for row in rows:
        v = {k: (x or "").strip() for k, x in row.items() if k}
        state = v.get("الحالة", "") or v.get("الحالة / السبب", "")
        if not v["الاسم"] or not v["الرابط"].startswith("https://"):
            continue
        if state.startswith(("مستبعد", "مؤجل", "مخفي")) or "الإلكترونيات" in v["القسم"]:
            continue
        expiry = v.get("انتهاء العرض", "")
        if expiry:
            try:
                expiry = (datetime.datetime.strptime(expiry, "%d/%m/%Y").date() if "/" in expiry
                          else datetime.date.fromisoformat(expiry)).isoformat()
            except ValueError:
                print("Bad date, offer hidden:", v["الاسم"], expiry)
                v["العرض اليدوي"], expiry = "", ""
        found.append({"name": v["الاسم"], "category": v["القسم"], "country": v["الدولة"],
                      "url": v["الرابط"], "manual_offer": v.get("العرض اليدوي", ""),
                      "offer_expiry": expiry, "logo": v.get("الشعار", ""), "alias": v.get("اسم آخر", "")})
    if not found:
        raise SystemExit("No valid stores in sheet; stores.json was not changed")
    with open("stores.json", "w", encoding="utf-8") as f:
        json.dump(found, f, ensure_ascii=False, indent=2)
    print("Stores from sheet:", len(found))

sync_from_sheet()
stores = json.load(open("stores.json", encoding="utf-8"))
today = datetime.date.today().isoformat()
result = {s["url"]: {**check(s["url"]), "date": today} for s in stores}
json.dump(result, open("status.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
