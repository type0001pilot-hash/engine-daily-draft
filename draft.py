import json, os, sys, urllib.request, urllib.error, datetime

KEY = os.environ["GEMINI_API_KEY"]
GH = os.environ["GITHUB_TOKEN"]
REPO = os.environ["GITHUB_REPOSITORY"]
def pick_models():
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=100", headers={"x-goog-api-key": KEY})
    with urllib.request.urlopen(req, timeout=30) as r:
        items = json.load(r).get("models", [])
    names = [m["name"].split("/")[-1] for m in items if "generateContent" in m.get("supportedGenerationMethods", [])]
    bad = ("image", "tts", "live", "audio", "embed", "thinking", "robotics", "computer", "customtools", "gemma", "nano", "learnlm")
    good = [n for n in names if "flash" in n and not any(b in n for b in bad)]
    lite = [n for n in good if "lite" in n]
    return [n for n in good if n not in lite] + lite, names

try:
    MODELS, ALL = pick_models()
except Exception as e:
    MODELS, ALL = ["gemini-flash-latest"], ["list failed: " + str(e)[:80]]

PROMPT = """You write one short TikTok video draft per day for a small-engine channel
(minibikes, go-karts, mowers, paragliders, flipping and fixing).
Voice: blunt, experienced shop owner. Gravelly, no fluff, trustworthy.
Rules:
- Public how-to or shop-truth content only. Nothing private, no customer info.
- Start with a hook aimed at people who turn wrenches or buy used engines.
- About 40 seconds spoken (roughly 90 to 110 words).
- Do not invent specs, torque numbers, or part numbers. If unsure, keep it general.
Today is {today}. Pick a fresh topic and give:
TOPIC:
HOOK (first line):
SCRIPT:
CAPTION (one line):
HASHTAGS:
MUSIC: low rock-and-roll, not overbearing
REMINDER: tick the AI-generated label when posting
"""

def call(model):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = json.dumps({"contents": [{"parts": [{"text": PROMPT.format(today=datetime.date.today().isoformat())}]}]}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json", "x-goog-api-key": KEY})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    return data["candidates"][0]["content"]["parts"][0]["text"]

import time
draft, errs, used = None, [], "none"
for attempt in range(3):
    for m in MODELS:
        try:
            draft = call(m)
            used = m
            break
        except Exception as e:
            errs.append(m + ": " + str(e)[:80])
    if draft:
        break
    time.sleep(20)
if draft is None:
    draft = "Draft failed. Errors: " + "; ".join(errs[-4:]) + " | models: " + ", ".join(ALL[:12])

title = "Daily draft " + datetime.date.today().isoformat()
body = draft + "\n\n---\nReply YES to approve, or tell me what to change. Nothing posts without a yes.\n(model: " + used + ")"
req = urllib.request.Request(
    f"https://api.github.com/repos/{REPO}/issues",
    json.dumps({"title": title, "body": body}).encode(),
    {"Authorization": "Bearer " + GH, "Accept": "application/vnd.github+json", "Content-Type": "application/json"},
)
print(urllib.request.urlopen(req, timeout=30).status)
