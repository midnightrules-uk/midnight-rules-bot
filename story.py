import os, json, time, random, requests

HISTORY_FILE = "history.txt"
EVOLUTION_FILE = "evolution.json"
ROUND_SIZE = 50

DEFAULT_NICHES = [
    {
        "name": "Friends Cabin Rules Horror",
        "mood": "horror",
        "genre": "a creepy story where four friends stay at a forest cabin, find 2 strict rules, one friend breaks a rule, and a scary twist happens",
        "style": "3D Roblox horror game art, expressive blocky teen characters"
    },
    {
        "name": "Late Night Diner Rules Horror",
        "mood": "horror",
        "genre": "a spooky night-shift story where two friends working at a 24-hour diner ignore a warning rule and face a creepy stranger",
        "style": "3D Roblox Brookhaven night scene, expressive blocky teen characters"
    },
    {
        "name": "School Exam Plot Twist",
        "mood": "upbeat",
        "genre": "a funny and clever high school story where three friends try a secret plan during class and get hit with a huge plot twist",
        "style": "bright colorful 3D Roblox high school scene, expressive blocky teen characters"
    },
    {
        "name": "Secret Gaming Glitch Adventure",
        "mood": "upbeat",
        "genre": "an exciting gaming story where three friends find a hidden glitched portal in a game and discover an epic secret world",
        "style": "vibrant neon 3D Roblox adventure game art, blocky gamer friends"
    },
    {
        "name": "Sci-Fi 5-Minute Time Loop",
        "mood": "upbeat",
        "genre": "a fast-paced sci-fi story where two friends get stuck repeating the same 5 minutes and outsmart the loop",
        "style": "colorful 3D Roblox futuristic city scene, blocky teen friends"
    }
]

def load_evolution():
    if os.path.exists(EVOLUTION_FILE):
        with open(EVOLUTION_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"round": 1, "niches": DEFAULT_NICHES, "videos": []}

def save_evolution(evo):
    with open(EVOLUTION_FILE, "w", encoding="utf-8") as f:
        json.dump(evo, f, indent=2)

def evolve_if_needed(youtube, evo):
    if len(evo["videos"]) < ROUND_SIZE:
        return evo
    ids = [v["id"] for v in evo["videos"][-ROUND_SIZE:]]
    views_map = {}
    for i in range(0, len(ids), 50):
        res = youtube.videos().list(part="statistics", id=",".join(ids[i:i+50])).execute()
        for item in res.get("items", []):
            views_map[item["id"]] = int(item["statistics"].get("viewCount", 0))
    scores = {}
    for v in evo["videos"][-ROUND_SIZE:]:
        scores.setdefault(v["niche"], []).append(views_map.get(v["id"], 0))
    ranked = sorted(evo["niches"], key=lambda n: sum(scores.get(n["name"], [0])) / max(len(scores.get(n["name"], [1])), 1), reverse=True)
    winners = ranked[:2]
    mutated = [
        {
            "name": f"{winners[i%2]['name']} V{evo['round']+1}-{i+1}",
            "mood": winners[i%2].get("mood", "upbeat"),
            "genre": winners[i%2]["genre"] + " with an even bigger twist ending",
            "style": winners[i%2]["style"]
        }
        for i in range(3)
    ]
    evo["round"] += 1
    evo["niches"] = winners + mutated
    evo["videos"] = []
    return evo

def generate_story(niche):
    past = open(HISTORY_FILE, "r", encoding="utf-8").read()[-2000:] if os.path.exists(HISTORY_FILE) else ""
    prompt = (
        f"Write a tight, engaging 5-scene YouTube Short story in this genre: {niche['genre']}. "
        "Keep every sentence connected to one clear story from start to finish. "
        "For each scene, write a super literal 8-word 'visual' describing the exact object/action in that sentence so the picture matches the words 100%. "
        f"Do NOT repeat past titles: {past}\n"
        'Return ONLY valid JSON: {"title": "Catchy title under 55 chars", "scenes": ['
        '{"narration": "Hook introducing the friends and place (13 words max).", "visual": "three blocky teen friends standing outside wooden cabin"},'
        '{"narration": "The rule, challenge, or mystery they find (13 words max).", "visual": "blocky teen holding yellow warning paper note"},'
        '{"narration": "One friend ignores it and does the exact forbidden action (13 words max).", "visual": "blocky boy opening glowing red basement door"},'
        '{"narration": "The immediate consequence hits the group (13 words max).", "visual": "blocky friends looking shocked at giant glowing portal"},'
        '{"narration": "Shocking final plot twist ending (13 words max).", "visual": "close up of shocked blocky teen face in dramatic light"}'
        ']}'
    )
    text_url = "https://text." + "pollinations" + ".ai/"
    for _ in range(3):
        try:
            resp = requests.post(text_url, json={"messages": [{"role": "user", "content": prompt}], "model": "openai", "jsonMode": True}, timeout=60)
            raw = resp.text.strip().replace("```json", "").replace("```", "").strip()
            data = json.loads(raw)
            if "title" in data and len(data.get("scenes", [])) >= 4:
                with open(HISTORY_FILE, "a", encoding="utf-8") as f:
                    f.write(data["title"] + "\n")
                return data
        except Exception:
            time.sleep(2)
    fallback_title = f"Why You Never Break The Rules ({random.randint(100,999)})"
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(fallback_title + "\n")
    return {
        "title": fallback_title,
        "scenes": [
            {"narration": "Jake and Maya took the 2 AM shift at an empty roadside diner.", "visual": "two blocky teen friends behind neon diner counter at night"},
            {"narration": "Their boss left one rule: never serve anyone wearing a red coat.", "visual": "yellow sticky note taped to diner cash register"},
            {"narration": "At 3 AM, a tall man in red walked in, and Jake poured him coffee.", "visual": "blocky boy pouring coffee for tall figure in red coat"},
            {"narration": "Every light shattered and the front doors slammed locked by themselves.", "visual": "two blocky friends ducking behind counter under red lights"},
            {"narration": "By morning, two brand new red coats were hanging by the door.", "visual": "two red coats hanging on hooks inside empty diner"}
        ]
    }
