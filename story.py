import os, json, time, random, requests

HISTORY_FILE = "history.txt"
EVOLUTION_FILE = "evolution.json"
ROUND_SIZE = 50

DEFAULT_NICHES = [
    {
        "name": "Friends Cabin Rules Horror",
        "mood": "horror",
        "genre": "four friends staying at a forest cabin who find a strict warning note, one friend ignores it, and something terrifying happens",
        "style": "3D Roblox horror game screenshot, expressive blocky teen characters, dramatic lantern lighting"
    },
    {
        "name": "Late Night Diner Shift Horror",
        "mood": "horror",
        "genre": "two teen friends working the 2 AM shift at a roadside diner when a mysterious stranger tests their rules",
        "style": "3D Roblox Brookhaven night scene, expressive blocky teen characters in diner uniforms, neon lighting"
    },
    {
        "name": "School Exam Plot Twist",
        "mood": "upbeat",
        "genre": "three high school friends trying to pull off a clever secret plan during class that ends with a massive plot twist",
        "style": "bright colorful 3D Roblox high school classroom screenshot, expressive blocky teen avatars"
    },
    {
        "name": "Secret Gaming Glitch Adventure",
        "mood": "upbeat",
        "genre": "three gamer friends who find a hidden glitched portal inside a game and discover a shocking secret",
        "style": "vibrant neon 3D Roblox adventure game screenshot, expressive blocky gamer avatars"
    },
    {
        "name": "Sci-Fi 5-Minute Time Loop",
        "mood": "upbeat",
        "genre": "two friends stuck repeating the exact same 5 minutes who have to outsmart the loop together",
        "style": "colorful 3D Roblox futuristic city screenshot, expressive blocky teen avatars, glowing holograms"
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
            "genre": winners[i%2]["genre"] + " with an even bigger plot twist ending",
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
        f"Write a gripping 8-beat YouTube Short story about {niche['genre']}. "
        "CRITICAL RULE: Do NOT have a narrator describe what characters are physically doing (never say 'he walked to the door' or 'she looked shocked'). "
        "Only use 'narrator' for 1 brief backstory hook at the start; all other beats MUST be natural spoken dialogue ('char1' and 'char2') that advances the plot! "
        "For every beat, give TWO distinct camera shots ('shot1' wide action shot, 'shot2' dramatic close-up reaction) so the visuals change rapidly. "
        f"Do NOT repeat past titles: {past}\n"
        'Return ONLY valid JSON: {"title": "Catchy title under 55 chars", "beats": ['
        '{"speaker": "narrator", "line": "Brief backstory hook (14 words max).", "shot1": "wide shot of friends arriving at location", "shot2": "medium shot of friends looking around"},'
        '{"speaker": "char1", "line": "Character 1 speaks naturally (14 words max).", "shot1": "blocky teen pointing at warning note", "shot2": "close up of yellow warning note"},'
        '{"speaker": "char2", "line": "Character 2 replies or argues (14 words max).", "shot1": "second blocky teen shaking head in worry", "shot2": "close up of worried blocky teen face"},'
        '{"speaker": "char1", "line": "Character 1 makes a bold decision (14 words max).", "shot1": "reckless blocky teen opening forbidden door", "shot2": "close up of hand turning glowing handle"},'
        '{"speaker": "char2", "line": "Character 2 reacts as things go wrong (14 words max).", "shot1": "wide shot of room lighting up dramatically", "shot2": "close up of shocked blocky teen gasping"},'
        '{"speaker": "char1", "line": "Escalating tension dialogue (14 words max).", "shot1": "two blocky friends backing away together", "shot2": "close up of mysterious shadow or portal"},'
        '{"speaker": "char2", "line": "The big realization or clue (14 words max).", "shot1": "blocky teen spotting hidden object on floor", "shot2": "close up of glowing clue"},'
        '{"speaker": "char1", "line": "Shocking final twist punchline (14 words max).", "shot1": "wide dramatic finale shot of friends", "shot2": "intense close up of final twist reaction"}'
        ']}'
    )
    text_url = "https://text." + "pollinations" + ".ai/"
    for _ in range(3):
        try:
            resp = requests.post(text_url, json={"messages": [{"role": "user", "content": prompt}], "model": "openai", "jsonMode": True}, timeout=60)
            raw = resp.text.strip().replace("```json", "").replace("```", "").strip()
            data = json.loads(raw)
            if "title" in data and len(data.get("beats", [])) >= 6:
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
        "beats": [
            {"speaker": "narrator", "line": "Last summer, our boss left one strict rule for the midnight diner shift.", "shot1": "wide shot of neon roadside diner at night", "shot2": "two blocky teen friends behind diner counter"},
            {"speaker": "char1", "line": "Seriously Maya? Never serve anyone wearing a red coat? That sounds fake.", "shot1": "blocky boy holding yellow sticky note", "shot2": "close up of yellow note on cash register"},
            {"speaker": "char2", "line": "Jake, don't mess around. Look outside the window right now!", "shot1": "blocky girl pointing toward foggy diner window", "shot2": "tall mysterious figure in red coat outside"},
            {"speaker": "char1", "line": "Relax, he's just freezing. Hey man, come in and grab a coffee!", "shot1": "blocky boy waving toward front door", "shot2": "close up of blocky boy smiling confidently"},
            {"speaker": "char2", "line": "Jake stop! His eyes aren't blinking and the doors just locked!", "shot1": "tall figure in red coat standing inside doorway", "shot2": "close up of terrified blocky girl"},
            {"speaker": "char1", "line": "Wait... why are there two extra red coats hanging behind you?", "shot1": "two red coats hanging on wall hooks", "shot2": "close up of shocked blocky boy"},
            {"speaker": "char2", "line": "The previous night shift didn't quit—they never left!", "shot1": "two blocky friends backing behind counter in red light", "shot2": "close up of panicked blocky friends"},
            {"speaker": "char1", "line": "And I just poured him the last cup.", "shot1": "wide shot of empty diner under red emergency lights", "shot2": "dramatic close up of steaming coffee cup"}
        ]
    }
