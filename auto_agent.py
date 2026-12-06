#!/usr/bin/env python3
"""Auto video agent: Gemini writes a motivational Hindi couplet, Pexels gives a real photo,
quote_video.py renders the animated video. Keys come from env vars (GitHub Secrets):
GEMINI_API_KEY, PEXELS_API_KEY. Uses only the standard library for the network part."""
import json, os, random, subprocess, sys, urllib.parse, urllib.request

THEME = os.environ.get("THEME") or "success and hard work"
LINE1, LINE2, TAG = os.environ.get("LINE1", ""), os.environ.get("LINE2", ""), os.environ.get("TAG", "")
MUSIC = os.environ.get("MUSIC", "")
GKEY, PKEY = os.environ.get("GEMINI_API_KEY", ""), os.environ.get("PEXELS_API_KEY", "")
MODELS = [m for m in [os.environ.get("GEMINI_MODEL"), "gemini-2.5-flash", "gemini-2.0-flash", "gemini-flash-latest"] if m]
FALLBACKS = [
 ("जब तक सपने पूरे न हों...", "तब तक रुकना मना है", "Never Give Up", "sunrise mountain silhouette"),
 ("आज की मेहनत चुभेगी ज़रूर...", "पर कल की पहचान बनाएगी", "Hard Work", "man running sunrise"),
 ("सपने वो नहीं जो नींद में आएँ...", "सपने वो हैं जो सोने न दें", "Dream Big", "student studying desk night"),
 ("मंज़िल उन्हीं को मिलती है...", "जिनके सपनों में जान होती है", "Success", "climber mountain summit"),
 ("वक़्त बदलेगा ज़रूर...", "बस तू रुकना मत", "Keep Going", "road sunrise alone"),
 ("अभी नहीं तो कभी नहीं...", "उठ, चल, कर दिखा", "Rise Up", "gym workout silhouette"),
 ("हार उन्हीं की होती है...", "जो कोशिश करना छोड़ देते हैं", "Try Again", "runner morning city"),
 ("अकेले चलना सीख ले...", "भीड़ मंज़िल पर नहीं मिलती", "Stay Strong", "man standing mountain top"),
]
_f = random.choice(FALLBACKS)
FALLBACK = {"line1": _f[0], "line2": _f[1], "tag": _f[2], "photo_query": _f[3]}

def http(url, data=None, headers=None, timeout=60):
    h = {"User-Agent": "Mozilla/5.0 (video-agent)"}; h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def discover_models():
    try:
        out = json.loads(http("https://generativelanguage.googleapis.com/v1beta/models?pageSize=100", headers={"x-goog-api-key": GKEY}))
        names = [m["name"].split("/")[-1] for m in out.get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]
        flash = [n for n in names if "flash" in n and "image" not in n and "tts" not in n and "live" not in n]
        print("gemini models available:", flash[:8]); return flash
    except Exception as e:
        print(f"!!! gemini model list failed: {e}", file=sys.stderr); return []

def ask_gemini():
    prompt = (
        f"Write ONE original motivational Hindi (Devanagari) two-line quote about: {THEME}. Be fresh and different; variation seed {random.randint(1, 99999)}, angle: {random.choice(['discipline', 'patience', 'courage', 'self-belief', 'late-night effort', 'second chances', 'small steps'])}. "
        "Each line max 32 characters. Also give a 2-3 word English tag and an English Pexels photo search query "
        "(portrait, real photo, no text, e.g. 'man running sunrise', 'student studying desk night'). "
        'Reply ONLY JSON: {"line1":"","line2":"","tag":"","photo_query":""}')
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                       "generationConfig": {"responseMimeType": "application/json", "temperature": 1.0}}).encode()
    for m in MODELS + discover_models():
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
            out = json.loads(http(url, body, {"Content-Type": "application/json", "x-goog-api-key": GKEY}))
            txt = out["candidates"][0]["content"]["parts"][0]["text"]
            d = json.loads(txt.strip().strip("`").removeprefix("json").strip())
            if isinstance(d, list): d = d[0]
            if all(d.get(k) for k in ("line1", "line2", "photo_query")):
                d.setdefault("tag", "Never Give Up"); print("gemini ok:", m); return d
        except Exception as e:
            print(f"!!! gemini {m} failed: {e}", file=sys.stderr)
    return None

def pexels_photo(query):
    for q in (query, "sunrise mountain silhouette"):
        try:
            u = "https://api.pexels.com/v1/search?" + urllib.parse.urlencode(
                {"query": q, "orientation": "portrait", "size": "large", "per_page": 15, "page": random.randint(1, 3)})
            res = json.loads(http(u, headers={"Authorization": PKEY, "User-Agent": "video-agent"}))
            photos = res.get("photos") or []
            if photos:
                p = random.choice(photos)
                data = http(p["src"].get("portrait") or p["src"]["large"])
                open("photo.jpg", "wb").write(data)
                open("credit.txt", "w").write(f"Photo by {p.get('photographer')} on Pexels: {p.get('url')}\n")
                print("pexels ok:", q, "-", p.get("photographer")); return "photo.jpg"
        except Exception as e:
            print(f"!!! pexels '{q}' failed: {e}", file=sys.stderr)
    return None

def main():
    d = dict(FALLBACK)
    if not (LINE1 and LINE2):
        g = ask_gemini() if GKEY else None
        if g: d.update(g)
        else: print("using built-in quote (no Gemini result)", file=sys.stderr)
    else:
        d.update({"line1": LINE1, "line2": LINE2})
    if TAG: d["tag"] = TAG
    if not PKEY: print('!!! PEXELS_API_KEY is EMPTY: add secret named exactly PEXELS_API_KEY', file=sys.stderr)
    if not GKEY: print('!!! GEMINI_API_KEY is EMPTY: add secret named exactly GEMINI_API_KEY', file=sys.stderr)
    photo = pexels_photo(d["photo_query"]) if PKEY else None
    print("quote:", d["line1"], "/", d["line2"], "| tag:", d["tag"], "| photo:", photo or "built-in scene")
    open("quote.json", "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=1))
    cmd = [sys.executable, "quote_video.py", "--line1", d["line1"], "--line2", d["line2"], "--tag", d["tag"],
           "--tag-pos", "center", "--out", "video.mp4"]
    if photo: cmd += ["--bg", photo, "--color-bg"]
    else: cmd += ["--bg", "mountain"]
    if MUSIC: cmd += ["--music", MUSIC]
    sys.exit(subprocess.call(cmd))

if __name__ == "__main__": main()
