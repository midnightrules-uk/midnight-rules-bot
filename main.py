import os
import json
import time
import random
import asyncio
import urllib.parse
import requests
import edge_tts
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from moviepy import ImageClip, AudioFileClip, CompositeVideoClip, CompositeAudioClip, concatenate_videoclips, afx
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

# ================= SETTINGS =================
VOICES = {
    "narrator": ("en-US-AndrewNeural", "+8%", "+0Hz"),
    "main_char": ("en-US-BrianNeural", "+10%", "+2Hz"),
    "other_char": ("en-US-AvaNeural", "+8%", "+2Hz")
}
SCOPES = [
    "https://www." + "googleapis" + ".com/auth/youtube.upload",
    "https://www." + "googleapis" + ".com/auth/youtube.readonly"
]
HISTORY_FILE = "history.txt"
EVOLUTION_FILE = "evolution.json"
RAIN_FILE = "rain.mp3"
ROUND_SIZE = 50
# ============================================

DEFAULT_NICHES = [
    {
        "name": "Roblox School Plot Twist",
        "genre": "a funny or shocking high school story with an unexpected plot twist ending",
        "style": "3D Roblox high school game screenshot, expressive blocky student and teacher avatars, bright colorful cinematic lighting"
    },
    {
        "name": "Roblox Gaming Glitch Mystery",
        "genre": "a mysterious gaming story where a player discovers a secret hidden room or rare glitch",
        "style": "3D Roblox adventure game screenshot, blocky gamer character exploring glowing secret portal room, vibrant neon lighting"
    },
    {
        "name": "Roblox Sci-Fi Time Loop",
        "genre": "a mind-bending sci-fi story about repeating the same 5 minutes and solving how to escape",
        "style": "3D Roblox futuristic city screenshot, blocky character looking at glowing holographic clock, dramatic sci-fi lighting"
    },
    {
        "name": "Roblox Detective Whodunit",
        "genre": "a clever mini-mystery where a character notices one tiny clue that exposes a liar",
        "style": "3D Roblox Brookhaven mansion screenshot, two blocky characters talking with dramatic spotlight, sharp colorful 3D render"
    },
    {
        "name": "Roblox Survival Adventure",
        "genre": "a tense survival story about getting stranded in nature or an elevator and outsmarting the problem",
        "style": "3D Roblox mountain adventure screenshot, blocky hiker characters in dramatic weather, vivid cinematic lighting"
    }
]

def get_youtube_service():
    token_data = json.loads(os.environ["YOUTUBE_TOKEN"])
    creds = Credentials.from_authorized_user_info(token_data, SCOPES)
    if not creds.valid and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)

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
    mutated = []
    for idx in range(3):
        base = winners[idx % len(winners)]
        mutated.append({
            "name": f"{base['name']} V{evo['round']+1}-{idx+1}",
            "genre": base["genre"] + " with an even bigger surprise twist at the end",
            "style": base["style"]
        })
    evo["round"] += 1
    evo["niches"] = winners + mutated
    evo["videos"] = []
    return evo

def generate_story(niche):
    past = ""
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            past = f.read()[-1500:]
    prompt = f"""Write an engaging 8-scene YouTube Short story in this genre: {niche['genre']}.
Include dialogue between characters (speaker must be 'narrator', 'main_char', or 'other_char').
Do NOT repeat any of these past titles: {past}
Return ONLY valid JSON with no markdown or extra text:
{{
  "title": "Catchy short title under 55 chars",
  "scenes": [
    {{"speaker": "narrator", "line": "Strong hook sentence (12 words max).", "visual": "character in dramatic opening scene"}},
    {{"speaker": "main_char", "line": "Character reacts or notices something unusual (12 words max).", "visual": "character looking surprised at discovery"}},
    {{"speaker": "other_char", "line": "Second character replies or challenges them (12 words max).", "visual": "second character talking with expressive pose"}},
    {{"speaker": "narrator", "line": "The problem escalates quickly (12 words max).", "visual": "both characters in tense moment"}},
    {{"speaker": "main_char", "line": "Main character spots a clever clue or idea (12 words max).", "visual": "close up of character having realization"}},
    {{"speaker": "other_char", "line": "Second character tries to stop or question them (12 words max).", "visual": "dramatic confrontation between characters"}},
    {{"speaker": "narrator", "line": "The big reveal happens (12 words max).", "visual": "shocking twist moment wide shot"}},
    {{"speaker": "main_char", "line": "Punchy final twist line (12 words max).", "visual": "character smirking or shocked at final outcome"}}
  ]
}}"""
    text_url = "https://text." + "pollinations" + ".ai/"
    for _ in range(3):
        try:
            resp = requests.post(
                text_url,
                json={"messages": [{"role": "user", "content": prompt}], "model": "openai", "jsonMode": True},
                timeout=60
            )
            raw = resp.text.strip()
            if "```" in raw:
                raw = raw.split("```")[1].replace("json", "", 1).strip()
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
            {"speaker": "narrator", "line": "During final exams, Jake noticed his teacher drop a folded note.", "visual": "blocky student at school desk looking at folded paper on floor"},
            {"speaker": "main_char", "line": "Wait a second... this isn't an answer key, it's a warning!", "visual": "blocky student holding note with wide shocked eyes"},
            {"speaker": "other_char", "line": "Put that paper down right now, Jake!", "visual": "strict blocky teacher walking down classroom aisle"},
            {"speaker": "narrator", "line": "The note said: Whoever finishes first gets locked in detention.", "visual": "close up of blocky student looking nervously at clock"},
            {"speaker": "main_char", "line": "Hey Maya, slow down! Don't hand your test in yet!", "visual": "blocky student whispering across desk to classmate"},
            {"speaker": "other_char", "line": "Too late, I'm already walking up to the front desk!", "visual": "blocky girl walking toward teacher desk with test paper"},
            {"speaker": "narrator", "line": "The second she handed it in, the teacher smiled.", "visual": "blocky teacher smiling while holding golden envelope"},
            {"speaker": "main_char", "line": "Wait... the note was fake so everyone else would stall!", "visual": "shocked blocky student watching classmate win prize"}
        ]
    }

def make_stylized_fallback(out_path, scene_idx, speaker):
    palettes = [
        ((25, 45, 95), (95, 35, 85)),
        ((20, 75, 85), (25, 35, 75)),
        ((75, 35, 90), (20, 50, 95)),
        ((30, 65, 95), (90, 55, 25))
    ]
    c1, c2 = palettes[scene_idx % len(palettes)]
    img = Image.new("RGB", (1080, 1920), c1)
    draw = ImageDraw.Draw(img)
    for y in range(1920):
        ratio = y / 1920
        r = int(c1[0] * (1 - ratio) + c2[0] * ratio)
        g = int(c1[1] * (1 - ratio) + c2[1] * ratio)
        b = int(c1[2] * (1 - ratio) + c2[2] * ratio)
        draw.line([(0, y), (1080, y)], fill=(r, g, b))
    outline_color = (255, 110, 180) if speaker == "other_char" else ((100, 210, 255) if speaker == "main_char" else (255, 230, 0))
    draw.rounded_rectangle([390, 500, 690, 780], radius=45, fill=(22, 26, 40), outline=outline_color, width=8)
    draw.rectangle([330, 800, 750, 1300], fill=(18, 22, 35), outline=(255, 255, 255), width=5)
    draw.ellipse([455, 600, 505, 645], fill=(255, 255, 255))
    draw.ellipse([575, 600, 625, 645], fill=(255, 255, 255))
    img.filter(ImageFilter.GaussianBlur(1)).save(out_path)

def fetch_image(prompt, out_path, scene_idx, speaker):
    encoded = urllib.parse.quote(prompt)
    base_url = "https://image." + "pollinations" + ".ai/prompt/"
    for model in ["flux", "turbo", "flux"]:
        url = f"{base_url}{encoded}?width=768&height=1344&model={model}&nologo=true&seed={random.randint(1,999999)}"
        try:
            r = requests.get(url, timeout=45)
            if r.status_code == 200 and len(r.content) > 8000:
                with open(out_path, "wb") as f:
                    f.write(r.content)
                img = Image.open(out_path).convert("RGB").resize((1080, 1920))
