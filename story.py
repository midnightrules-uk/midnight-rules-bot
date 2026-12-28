import os, json, time, random, requests

HISTORY_FILE = "history.txt"
EVOLUTION_FILE = "evolution.json"
ROUND_SIZE = 50

DEFAULT_NICHES = [
    {"name": "Friends Cabin Rules Twist", "genre": "a suspenseful story where four friends stay at a forest cabin, find 2 strange rules, one friend breaks a rule, and a shocking twist happens", "style": "3D Roblox game screenshot, group of four expressive blocky teenage friends in winter jackets inside wooden cabin, dramatic lantern lighting, high detail 3D render"},
    {"name": "School Exam Heist Plot Twist", "genre": "a clever high school story where three friends try to pull off a funny prank or secret mission during school, someone makes a mistake, and a huge plot twist happens", "style": "3D Roblox high school game screenshot, three expressive blocky teenage friends whispering at desks in bright classroom, clean colorful 3D render"},
    {"name": "Secret Gaming Glitch Adventure", "genre": "an exciting gaming story where three friends discover a hidden glitched room in a game, ignore the warning sign, and get pulled into an epic surprise", "style": "3D Roblox adventure game screenshot, three blocky gamer friends exploring glowing neon secret portal room, vibrant 3D render"},
    {"name": "Late Night Diner Mystery", "genre": "a mysterious night-shift story where two friends working at a 24-hour diner follow strange instructions from a stranger and uncover a shocking secret", "style": "3D Roblox Brookhaven style game screenshot, two blocky teenage friends in diner uniforms behind counter at night, glowing neon signs, high detail 3D render"},
    {"name": "Sci-Fi 5-Minute Time Loop", "genre": "a mind-bending sci-fi story where two friends get stuck repeating the exact same 5 minutes and have to outsmart the loop before time runs out", "style": "3D Roblox futuristic city screenshot, two blocky friends looking at glowing holographic clock in neon street, crisp 3D render"},
    {"name": "Abandoned Mall Security Shift", "genre": "a tense adventure where three friends explore a closed 1990s shopping mall after hours, split up against the rules, and face an unexpected twist", "style": "3D Roblox adventure game screenshot, three blocky friends holding flashlights near mall escalators at night, moody neon lighting, sharp 3D render"}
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
            "name": f"{winners[i%2]['name']} Gen{evo['round']+1}-{i+1}",
            "genre": winners[i%2]["genre"] + " with an even bigger unexpected twist ending",
            "style": winners[i%2]["style"]
        }
        for i in range(4)
    ]
    evo["round"] += 1
    evo["niches"] = winners + mutated
    evo["videos"] = []
    return evo

def generate_story(niche):
    past = open(HISTORY_FILE, "r", encoding="utf-8").read()[-2000:] if os.path.exists(HISTORY_FILE) else ""
    prompt = (
        f"Write a viral 6-scene YouTube Short story in this genre: {niche['genre']}. "
        "One clear narrator tells the whole story smoothly from start to finish. "
        "Scene 1 introduces the group of friends and setting. "
        "Scene 2 introduces the rule, challenge, or mystery. "
        "Scene 3 shows one friend breaking the rule or making a bold move. "
        "Scenes 4 and 5 show the escalating action happening to the group. "
        "Scene 6 delivers a shocking plot twist ending. "
        f"Do NOT repeat any of these past story titles: {past}\n"
        'Return ONLY valid JSON: {"title": "Catchy title under 55 chars", "scenes": ['
        '{"narration": "Hook introducing the friends and location (14 words max).", "visual": "group of friends arriving at location looking excited or curious"},'
        '{"narration": "The rule, challenge, or mystery they discover (14 words max).", "visual": "friends gathered around looking at a note or glowing object"},'
        '{"narration": "One friend ignores the warning and acts anyway (14 words max).", "visual": "one reckless friend pushing open a door while friends react"},'
        '{"narration": "Immediately something unexpected happens (14 words max).", "visual": "group of friends gasping in shock at dramatic event"},'
        '{"narration": "Tension peaks as they try to handle it (14 words max).", "visual": "friends rushing together looking back in urgency"},'
        '{"narration": "Shocking final plot twist ending (14 words max).", "visual": "dramatic close up of friends reacting to final reveal"}'
        ']}'
    )
    text_url = "https://text." + "pollinations" + ".ai/"
    for _ in range(3):
        try:
            resp = requests.post(text_url, json={"messages": [{"role": "user", "content": prompt}], "model": "openai", "jsonMode": True}, timeout=60)
            raw = resp.text.strip().replace("```json", "").replace("```", "").strip()
            data = json.loads(raw)
            if "title" in data and len(data.get("scenes", [])) >= 5:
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
            {"narration": "Jake and Maya took the 2 AM shift at an empty roadside diner.", "visual": "two teenage friends in diner uniforms standing behind counter at night"},
            {"narration": "Their boss left one rule: never serve anyone wearing a red coat.", "visual": "two friends reading a yellow sticky note taped to cash register"},
            {"narration": "At 3 AM, a tall man in red walked in, and Jake poured him coffee.", "visual": "teenage boy pouring coffee for tall mysterious man in red coat while friend shakes head"},
            {"narration": "The man smiled too wide and whispered: You weren't supposed to see me.", "visual": "creepy smiling man in red coat leaning over counter as two friends freeze in fear"},
            {"narration": "Every light in the diner shattered and the front doors locked shut.", "visual": "two terrified friends ducking behind diner counter in dark red emergency light"},
            {"narration": "When morning came, the boss found two new red coats hanging by the door.", "visual": "shocked diner manager staring at two red coats hanging on hooks"}
        ]
    }
