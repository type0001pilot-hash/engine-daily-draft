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

# Queued hooks: if QUEUE.txt has a hook on its first non-empty line, draft from
# that hook today. The line is consumed only after a draft succeeds, so a
# failed run keeps the queue intact.
queued_hook = None
queue_rest = None
if os.path.exists("QUEUE.txt"):
    lines = open("QUEUE.txt").read().splitlines()
    for i, l in enumerate(lines):
        if l.strip():
            queued_hook = l.strip()
            del lines[i]
            break
    if queued_hook is not None:
        queue_rest = [l for l in lines if l.strip()]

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

PROMPT_QUEUED = """You write one short TikTok video draft for a creator's channel.
Voice: blunt, deadpan, a little gruff. Trustworthy, no fluff.
Today's draft must use this exact first line, unchanged:
HOOK: {hook}
Rules:
- Build on the hook with a roughly 40-second script (90 to 110 words). Sarcastic dark-story tone fits.
- Keep it first-person, about the creator's own experience. No invented stats presented as fact.
- No calls to harass anyone and no slurs. Profanity at the hook's register is fine.
- Public content only. Nothing private.
Today is {today}. Give:
TOPIC:
HOOK (first line): (repeat the hook exactly)
SCRIPT:
CAPTION (one line):
HASHTAGS:
MUSIC: low rock-and-roll, not overbearing
REMINDER: tick the AI-generated label when posting
"""

def call(model):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    if queued_hook:
        text = PROMPT_QUEUED.format(today=datetime.date.today().isoformat(), hook=queued_hook)
    else:
        text = PROMPT.format(today=datetime.date.today().isoformat())
    body = json.dumps({"contents": [{"parts": [{"text": text}]}]}).encode()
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
elif queued_hook is not None:
    open("QUEUE.txt", "w").write(("\n".join(queue_rest) + "\n") if queue_rest else "")

title = "Daily draft " + datetime.date.today().isoformat()
if queued_hook:
    title += " (queued hook)"
body = draft + "\n\n---\nReply YES to approve, or tell me what to change. Nothing posts without a yes.\n(model: " + used + ")"
req = urllib.request.Request(
    f"https://api.github.com/repos/{REPO}/issues",
    json.dumps({"title": title, "body": body}).encode(),
    {"Authorization": "Bearer " + GH, "Accept": "application/vnd.github+json", "Content-Type": "application/json"},
)
print(urllib.request.urlopen(req, timeout=30).status)
