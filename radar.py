# -*- coding: utf-8 -*-
"""رادار الشقق: بيدور كل 5 دقايق على شقق إيجار جنب مدرسة الراشد الهندية (الفروانية)
ويبعت أي إعلان جديد مناسب على جروب واتساب "Work" مع ملخص وأولوية.

المصادر: 4Sale + بوشملان + مرجان (من غير أي حساب)
         + فيسبوك جروبات وتيك توك عن طريق Apify (لو APIFY_TOKEN موجود)
الإرسال: Green API (واتساب) لو GREEN_ID و GREEN_TOKEN موجودين، وإلا بيطبع بس.
"""
import json, math, os, re, sys, time, urllib.request, urllib.error, urllib.parse, html as htmlmod
from datetime import datetime, timezone, timedelta

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state", "seen.json")
CFG = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))
SCHOOL = (29.2743, 47.9541)  # مدرسة الراشد الهندية - الفروانية (OSM)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36",
      "Accept-Language": "ar,en;q=0.8"}
KW = timezone(timedelta(hours=3))

# المناطق: (الاسم اللي يتكتب، lat, lon, كلمات البحث)
AREAS = [
    ("الفروانية", 29.2775, 47.9590, ["الفروانية", "الفروانيه", "فروانية", "فروانيه", "farwaniya", "farwaniyah"]),
    ("جليب الشيوخ", 29.2610, 47.9380, ["جليب", "العباسية", "العباسيه", "الحساوي", "jleeb", "abbasiya", "hasawi"]),
    ("جنوب خيطان", 29.2680, 47.9930, ["جنوب خيطان", "khaitan-south"]),
    ("خيطان", 29.2880, 47.9740, ["خيطان", "khaitan"]),
    ("العمرية", 29.2950, 47.9560, ["العمرية", "العمريه", "omariya"]),
    ("الرحاب", 29.2830, 47.9330, ["الرحاب", "rehab", "rihab"]),
    ("اشبيلية", 29.2740, 47.9260, ["اشبيلية", "إشبيلية", "اشبيليه", "ishbiliya", "ishbilya"]),
    ("الضجيج", 29.2520, 47.9650, ["الضجيج", "dajeej"]),
    ("الرابية", 29.2960, 47.9330, ["الرابية", "الرابيه", "rabiya"]),
    ("العارضية", 29.2980, 47.9120, ["العارضية", "العارضيه", "ardiya"]),
    ("الأندلس", 29.3040, 47.9110, ["الاندلس", "الأندلس", "andalus"]),
    ("الرقعي", 29.3150, 47.9330, ["الرقعي", "riggae", "riqqa"]),
    ("صباح الناصر", 29.2890, 47.8930, ["صباح الناصر", "sabah-al-nasser"]),
    ("الفردوس", 29.3120, 47.8990, ["الفردوس", "firdous"]),
]
MAX_KM = CFG.get("max_km", 6.5)
MAX_PRICE = CFG.get("max_price", 300)


def km(a, b):
    r = 6371
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    return 2 * r * math.asin(math.sqrt(math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2))


def get(url, data=None, headers=None, timeout=45):
    h = dict(UA); h.update(headers or {})
    if data is not None and not isinstance(data, bytes):
        data = json.dumps(data).encode(); h["Content-Type"] = "application/json"
    return urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=timeout).read().decode("utf-8", "replace")


AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def norm(t):
    return (t or "").translate(AR_DIGITS).replace("أ", "ا").replace("إ", "ا").replace("ة", "ه").lower()


def find_area(text):
    t = norm(text)
    for name, lat, lon, keys in AREAS:
        if any(norm(k) in t for k in keys):
            return name, km(SCHOOL, (lat, lon))
    return None, None


def find_block(text):
    m = re.search(r"(?:قطعه|قطعة|ق)\s*\.?\s*(\d{1,2})\b", (text or "").translate(AR_DIGITS))
    return m.group(1) if m else None


def find_rooms(text):
    t = norm(text)
    if re.search(r"(غرفتين|غرفتان|2\s*غرف|2\s*غرفه|غرفتين نوم|2\s*bed|two bed|2br|2 br)", t): return 2
    if re.search(r"(ثلاث غرف|3\s*غرف|ثلاثه غرف|3\s*bed|three bed|3br)", t): return 3
    if re.search(r"(اربع غرف|4\s*غرف|4\s*bed)", t): return 4
    if re.search(r"(غرفه وصال|غرفه و صال|غرفه\s*\+\s*صال|غرفه واحده|1\s*غرفه|1\s*bed|one bed|استوديو|studio)", t): return 1
    return None


def find_price(text):
    t = norm(text)
    for pat in [r"(?:الايجار|ايجار|السعر|بسعر|اجار)\s*[:\-]?\s*(\d{3})", r"(\d{3})\s*(?:د\.?\s*ك|دينار|kd|k\.d)"]:
        for m in re.finditer(pat, t):
            v = int(m.group(1))
            if 100 <= v <= 900: return v
    return None


def find_size(text):
    m = re.search(r"(\d{2,3})\s*(?:م2|م²|متر|m2|sqm|م\b)", norm(text))
    return int(m.group(1)) if m and 40 <= int(m.group(1)) <= 400 else None


BAD = ["للعزاب", "عزاب", "يومي", "اسبوعي", "ممنوع العوائل", "مطلوب شقه", "مطلوب شقة", "ابحث عن شقه", "for sale", "للبيع"]
BIG = ["واسعه", "واسع", "كبيره", "كبار", "مساحه كبيره", "مساحات", "خادمه", "بلكونه", "حرف l"]


def analyse(ad):
    """يرجّع None لو مش مناسب، وإلا dict فيه الأولوية والملخص."""
    text = f"{ad.get('title','')} \n {ad.get('text','')} \n {ad.get('where','')}"
    t = norm(text)
    if any(norm(b) in t for b in BAD): return None
    if ad.get("rent_only") is False and "ايجار" not in t: return None
    area, dist = find_area(ad.get("where", "")) if ad.get("where") else (None, None)
    if not area: area, dist = find_area(text)
    if not area or dist > MAX_KM: return None
    price = ad.get("price") or find_price(text)
    if price is not None and (price < 120 or price > MAX_PRICE): return None
    rooms = find_rooms(text)
    if rooms == 1: return None
    size = find_size(text)
    big = any(norm(b) in t for b in BIG) or (size or 0) >= 90 or (rooms or 0) >= 3

    # النقاط: قرب (40) + سعر (40) + مساحة (20)
    s_dist = max(0, 40 * (1 - dist / MAX_KM))
    s_price = 20 if price is None else max(0, 40 * (MAX_PRICE - price) / (MAX_PRICE - 200)) if price > 200 else 40
    s_size = 20 if big else (10 if rooms == 2 else 5)
    score = round(min(100, s_dist + s_price + s_size))

    top = (dist <= 2.5 and price is not None and price <= 280 and rooms != 1) or \
          (dist <= 4.5 and price is not None and price <= 240) or score >= 75
    why = []
    why.append("قريبة جداً من المدرسة" if dist <= 1.5 else "قريبة من المدرسة" if dist <= 3 else "بعيدة شوية عن المدرسة (مصاريف نقل أعلى)")
    if price is None: why.append("السعر مش مكتوب — اسأل")
    elif price <= 220: why.append("سعر ممتاز تحت نقطة التعادل 220")
    elif price <= 250: why.append("سعر كويس في حدود السقف 250–270")
    elif price <= 280: why.append("سعر مقبول")
    else: why.append("سعر على الحد الأعلى 300")
    if big: why.append("مساحة كبيرة" + (f" ({size}م)" if size else ""))
    if rooms is None: why.append("عدد الغرف مش واضح")
    return dict(area=area, dist=dist, price=price, rooms=rooms, size=size, score=score, top=top, why=why,
                block=find_block(text))


# ------------------------------------------------------------------ المصادر
def src_4sale():
    out = []
    for page in (1, 2, 3):
        h = get(f"https://www.q84sale.com/ar/property/for-rent/apartment-for-rent/{page}")
        m = re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
        for x in json.loads(m.group(1))["props"]["pageProps"].get("listings", []):
            if not x.get("slug"): continue
            out.append(dict(id=f"4s:{x['id']}", src="4Sale", title=x.get("title") or "", text=x.get("desc_ar") or x.get("desc_en") or "",
                            where=(x.get("district_name_localize") or {}).get("ar", ""), price=x.get("price") or None,
                            url=f"https://www.q84sale.com/ar/listing/{x['slug']}", date=x.get("date_published")))
    return out


def src_boshamlan():
    out = []
    for page in (1, 2, 3):
        d = json.loads(get(f"https://api.boshamlan.com/api/listings?category=1&types=2&page={page}"))
        for x in d.get("data", []):
            if "farwaniya" not in (x.get("slug") or ""): continue
            out.append(dict(id=f"bo:{x['id']}", src="بوشملان", title=x.get("title_ar") or "", text=x.get("description_ar") or "",
                            where=(x.get("title_ar") or "") + " " + (x.get("slug") or "").split("/")[-1], price=x.get("price") or None,
                            url=f"https://www.boshamlan.com{x['slug']}/{x['id']}", date=x.get("published_at")))
    return out


def src_mourjan():
    out = []
    h = get("https://www.mourjan.com/kw/farwaniyah-governorate/apartments/rental/c-165-2/")
    for art in re.findall(r'<article class="al".*?</article>', h, re.S):
        a = re.search(r'href="(/kw/[^"]+/(\d+)/)"><span class="title-clamp">(.*?)</span>', art)
        if not a: continue
        snip = re.search(r'<p class="ad-snippet">(.*?)</p>', art, re.S)
        tail = re.search(r'<div class="tail">.*?<span>(.*?)</span>', art, re.S)
        out.append(dict(id=f"mj:{a.group(2)}", src="مرجان", title=htmlmod.unescape(a.group(3)),
                        text=htmlmod.unescape(snip.group(1)) if snip else "", where=htmlmod.unescape(tail.group(1)) if tail else "",
                        url="https://www.mourjan.com" + a.group(1)))
    return out


def apify(actor, payload):
    tok = os.environ.get("APIFY_TOKEN", "").strip()
    u = f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items?token={tok}&timeout=180"
    try:
        items = json.loads(get(u, data=payload, timeout=200))
    except urllib.error.HTTPError as e:
        print(f"Apify {actor} رد بـ {e.code}: {e.read().decode('utf-8','replace')[:300]}")
        raise
    items = items if isinstance(items, list) else []
    print(f"Apify {actor}: {len(items)} نتيجة" + (f" | الحقول: {sorted(items[0].keys())[:25]}" if items else ""))
    return items


def _first(x, *keys):
    for k in keys:
        v = x.get(k)
        if isinstance(v, dict): v = v.get("url") or v.get("text") or v.get("name")
        if v: return v
    return None


def src_facebook():
    """بوستات فيسبوك العامة: بحث بالكلمات (جروبات وصفحات حتى لو مش عضو فيها) + جروبات محددة."""
    if not os.environ.get("APIFY_TOKEN"): return []
    items = []
    for q in CFG.get("facebook_searches", []):
        items += apify(CFG.get("facebook_actor", "scraper_one~facebook-posts-search"),
                       {"query": q, "searchType": "latest", "resultsCount": CFG.get("facebook_results_per_search", 8),
                        "maxResults": CFG.get("facebook_results_per_search", 8), "maxItems": CFG.get("facebook_results_per_search", 8)})
    groups = [g for g in CFG.get("facebook_groups", []) if g.startswith("http")]
    if groups:
        items += apify("apify~facebook-groups-scraper", {"startUrls": [{"url": g} for g in groups],
                                                         "resultsLimit": CFG.get("facebook_posts_per_group", 15), "viewOption": "CHRONOLOGICAL"})
    out = []
    for x in items:
        url = _first(x, "url", "postUrl", "post_url", "link", "facebookUrl", "permalink")
        if not url: continue
        x["text"] = _first(x, "text", "postText", "message", "content", "description") or ""
        x["groupTitle"] = _first(x, "groupTitle", "pageName", "author", "user")
        out.append(dict(id="fb:" + re.sub(r"\W", "", url)[-40:], src="فيسبوك" + (f" · {x.get('groupTitle')}" if x.get("groupTitle") else ""),
                        title="", text=x.get("text") or "", rent_only=False, url=url))
    return out


def src_tiktok():
    q = CFG.get("tiktok_searches", [])
    if not q or not os.environ.get("APIFY_TOKEN"): return []
    items = apify("clockworks~tiktok-scraper", {"searchQueries": q, "resultsPerPage": CFG.get("tiktok_per_search", 10),
                                                "searchSection": "/video", "videoSearchSorting": "LATEST", "shouldDownloadVideos": False, "shouldDownloadCovers": False})
    out = []
    for x in items:
        url = x.get("webVideoUrl")
        if not url: continue
        ts = x.get("createTime") or 0
        if ts and time.time() - ts > 3 * 86400: continue  # آخر 3 أيام بس
        out.append(dict(id=f"tt:{x.get('id')}", src="تيك توك", title="", text=x.get("text") or "", rent_only=False, url=url))
    return out


# ------------------------------------------------------------------ واتساب
_WA_HOST = []


def wa(path, payload=None):
    gid = re.sub(r"\D", "", os.environ.get("GREEN_ID", ""))
    if len(gid) < 8: gid = CFG.get("green_id", "")
    tok = re.sub(r"[^A-Za-z0-9]", "", os.environ.get("GREEN_TOKEN", "").split(":")[-1])
    print(f"Green ID: {len(gid)} رقم، يبدأ بـ {gid[:2]}.. | التوكن: {len(tok)} حرف")
    raw = (os.environ.get("GREEN_HOST") or "").strip().rstrip("/")
    if "." not in raw: raw = CFG.get("green_host", "")
    hosts = []
    if raw:
        h = raw if raw.startswith("http") else "https://" + raw
        hosts.append(re.sub(r"/waInstance.*$", "", h))
    hosts += [f"https://{gid[:4]}.api.greenapi.com", "https://api.green-api.com"]
    last = None
    for host in (_WA_HOST or hosts):
        try:
            r = json.loads(get(f"{host}/waInstance{gid}/{path}/{tok}", data=payload))
            if not _WA_HOST: _WA_HOST.append(host)
            return r
        except urllib.error.HTTPError as e:
            print(f"Green API رد بـ {e.code}: {e.read().decode('utf-8','replace')[:200]}")
            raise
        except Exception as e:
            last = e; print("Green API host مش شغال، بجرّب اللي بعده")
    raise last


def wa_group(state):
    if os.environ.get("WA_CHAT_ID"): return os.environ["WA_CHAT_ID"]
    name = CFG.get("whatsapp_group", "Work").strip().lower()
    for c in wa("getContacts"):
        if c.get("type") == "group" and (c.get("name") or "").strip().lower() == name:
            return c["id"]  # مش بيتحفظ عشان الـ repo عام
    raise SystemExit(f"مش لاقي جروب واتساب باسم {name}")


def fmt(ad, a):
    rooms = {2: "غرفتين وصالة", 3: "3 غرف وصالة", 4: "4 غرف"}.get(a["rooms"], "مش واضح")
    place = a["area"] + (f" ق{a['block']}" if a["block"] else "")
    pr = "🔴 *أولوية قصوى*" if a["top"] else "🟡 أولوية عادية"
    price = f"{a['price']} د.ك" if a["price"] else "مش مكتوب"
    return (f"🏠 شقة جديدة — {pr}\n"
            f"• الغرف: {rooms}\n"
            f"• السعر: {price}\n"
            f"• المكان: {place} (~{a['dist']:.1f} كم من مدرسة الراشد)\n"
            f"• التقييم: {a['score']}/100 — {'، '.join(a['why'])}\n"
            f"• المصدر: {ad['src']}\n{ad['url']}")


def send(msgs, state):
    if not os.environ.get("GREEN_TOKEN"):
        for m in msgs: print("---- (مش متبعت، واتساب مش متوصّل)\n" + m)
        return
    chat = wa_group(state)
    for m in msgs:
        wa("sendMessage", {"chatId": chat, "message": m}); time.sleep(1.5)


# ------------------------------------------------------------------ التشغيل
def main():
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    state = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else {}
    seen = set(state.get("seen", []))
    first = not seen
    now = time.time()
    sources = [src_4sale, src_boshamlan, src_mourjan]
    for fn, key in ((src_facebook, "facebook"), (src_tiktok, "tiktok")):
        every = CFG.get(f"{key}_every_minutes", 360) * 60
        if os.environ.get("APIFY_TOKEN") and now - state.get(f"{key}_at", 0) >= every - 60:
            sources.append(fn); state[f"{key}_at"] = now

    ads, errors = [], []
    for s in sources:
        try:
            got = s(); ads += got; print(f"{s.__name__}: {len(got)}")
        except Exception as e:
            errors.append(f"{s.__name__}: {e}"); print("ERR", s.__name__, e)

    hits = []
    for ad in ads:
        if ad["id"] in seen: continue
        seen.add(ad["id"])
        a = analyse(ad)
        if a: hits.append((ad, a))
    hits.sort(key=lambda h: (not h[1]["top"], -h[1]["score"]))
    print(f"جديد مناسب: {len(hits)}")

    if first:
        msgs = ["✅ رادار الشقق اشتغل — هيدوّر كل 5 دقايق ويبعت أي إعلان جديد مناسب هنا.\n"
                f"الشروط: غرفتين+، لحد {MAX_PRICE} د.ك، لحد {MAX_KM} كم من مدرسة الراشد. ودي أحسن المعروض حالياً:"]
        msgs += [fmt(ad, a) for ad, a in hits[:5]]
    else:
        msgs = [fmt(ad, a) for ad, a in hits[:10]]
    if msgs: send(msgs, state)

    if not os.environ.get("GREEN_TOKEN"):
        print("تجربة بس: واتساب مش متوصّل، فمش هحفظ اللي اتشاف")
        return
    state["seen"] = list(seen)[-6000:]
    state["last_run"] = datetime.now(KW).isoformat(timespec="seconds")
    state["last_errors"] = errors
    json.dump(state, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=0)


if __name__ == "__main__":
    main()
