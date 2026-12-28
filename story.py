import os, json, time, random, requests

HISTORY_FILE = "history.txt"
EVOLUTION_FILE = "evolution.json"
ROUND_SIZE = 50

DEFAULT_NICHES = [
    {"name": "Roblox School Plot Twist", "genre": "a funny or shocking high school story with an unexpected plot twist ending", "style": "bright colorful 3D Roblox high school game screenshot, expressive blocky student and teacher avatars, vibrant daytime lighting"},
    {"name": "Roblox Gaming Glitch Mystery", "genre": "a cool gaming story where a player discovers a secret hidden room or rare Easter egg", "style": "bright colorful 3D Roblox adventure game screenshot, blocky gamer avatar exploring glowing secret treasure room, vibrant neon lighting"},
    {"name": "Roblox Sci-Fi Time Loop", "genre": "a clever sci-fi story about repeating the same 5 minutes and figuring out how to escape", "style": "bright colorful 3D Roblox futuristic city screenshot, blocky avatar looking at glowing holographic clock, crisp sci-fi lighting"},
    {"name": "Roblox Detective Whodunit", "genre": "a clever mini-mystery where a character notices one tiny clue that exposes a liar", "style": "bright colorful 3D Roblox Brookhaven mansion screenshot, two blocky avatars talking in sunny living room, sharp 3D game render"},
    {"name": "Roblox Survival Adventure", "genre": "an exciting survival adventure about getting stranded in nature or an elevator and outsmarting the problem", "style": "bright colorful 3D Roblox mountain adventure screenshot, blocky hiker avatars in dramatic weather, vivid cinematic game render"}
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
    mutated = [{"name": f"{winners[i%2]['name']} V{evo['round']+1}-{i+1}", "genre": winners[i%2]["genre"] + " with a huge surprise twist", "style": winners[i%2]["style"]} for i in range(3)]
    evo["round"] += 1
    evo["niches"] = winners + mutated
    evo["videos"] = []
    return evo

def generate_story(niche):
    past = open(HISTORY_FILE, "r", encoding="utf-8").read()[-1500:] if os.path.exists(HISTORY_FILE) else ""
    prompt = (
        f"Write an engaging 8-scene YouTube Short story in this genre: {niche['genre']}. "
        "Keep it fun, suspenseful, and clean—NO creepy horror monsters. "
        "Include dialogue between characters (speaker must be 'narrator', 'main_char', or 'other_char'). "
        f"Do NOT repeat any past titles: {past}\n"
        'Return ONLY valid JSON: {"title": "Short title under 55 chars", "scenes": ['
        '{"speaker": "narrator", "line": "Hook sentence (12 words max).", "visual": "blocky avatar opening scene"},'
        '{"speaker": "main_char", "line": "Character reacts (12 words max).", "visual": "blocky avatar surprised"},'
        '{"speaker": "other_char", "line": "Second character replies (12 words max).", "visual": "second blocky avatar talking"},'
        '{"speaker": "narrator", "line": "Problem escalates (12 words max).", "visual": "both blocky avatars tense"},'
        '{"speaker": "main_char", "line": "Main character spots clue (12 words max).", "visual": "blocky avatar realization"},'
        '{"speaker": "other_char", "line": "Second character challenges them (12 words max).", "visual": "two blocky avatars talking"},'
        '{"speaker": "narrator", "line": "Big reveal happens (12 words max).", "visual": "shocking twist wide shot"},'
        '{"speaker": "main_char", "line": "Final twist line (12 words max).", "visual": "blocky avatar smiling"}'
        ']}'
    )
    url = "https://text." + "pollinations" + ".ai/"
    for _ in range(3):
        try:
            resp = requests.post(url, json={"messages": [{"role": "user", "content": prompt}], "model": "openai", "jsonMode": True}, timeout=60)
            raw = resp.text.strip().replace("```json", "").replace("```", "").strip()
            data = json.loads(raw)
            if "title" in data and len(data.get("scenes", [])) >= 6:
                with open(HISTORY_FILE, "a", encoding="utf-8") as f:
                    f.write(data["title"] + "\n")
                return data
        except Exception:
            time.sleep(2)
    return {
        "title": "The Exam Answer Nobody Was Supposed To See",
        "scenes": [
            {"speaker": "narrator", "line": "During final exams, Jake noticed his teacher drop a folded note.", "visual": "blocky student at school desk looking at folded paper"},
            {"speaker": "main_char", "line": "Wait a second... this isn't an answer key, it's a warning!", "visual": "blocky student holding note with shocked eyes"},
            {"speaker": "other_char", "line": "Put that paper down right now, Jake!", "visual": "strict blocky teacher walking down aisle"},
            {"speaker": "narrator", "line": "The note said: Whoever finishes first gets locked in detention.", "visual": "blocky student looking nervously at clock"},
            {"speaker": "main_char", "line": "Hey Maya, slow down! Don't hand your test in yet!", "visual": "blocky student whispering to classmate"},
            {"speaker": "other_char", "line": "Too late, I'm already walking up to the front desk!", "visual": "blocky girl walking toward teacher desk"},
            {"speaker": "narrator", "line": "The second she handed it in, the teacher smiled.", "visual": "blocky teacher smiling holding golden envelope"},
            {"speaker": "main_char", "line": "Wait... the note was fake so everyone else would stall!", "visual": "shocked blocky student watching classmate win"}
        ]
    }
