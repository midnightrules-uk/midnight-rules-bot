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

VOICES = {
    "narrator": ("en-US-AndrewNeural", "+8%", "+0Hz"),
    "main_char": ("en-US-BrianNeural", "+10%", "+2Hz"),
    "other_char": ("en-US-AvaNeural", "+8%", "+2Hz")
}
SCOPES = [
    "https://googleapis.com",
    "https://googleapis.com"
]
HISTORY_FILE = "history.txt"
EVOLUTION_FILE = "evolution.json"
RAIN_FILE = "rain.mp3"
ROUND_SIZE = 50

DEFAULT_NICHES = [
    {
        "name": "Roblox School Plot Twist",
        "genre": "a funny or shocking high school story with an unexpected plot twist ending",
        "style": "bright colorful 3D Roblox high school game screenshot, expressive blocky student and teacher avatars, vibrant daytime lighting, clean 3D render"
    },
    {
        "name": "Roblox Gaming Glitch Mystery",
        "genre": "a cool gaming story where a player discovers a secret hidden room or rare Easter egg",
        "style": "bright colorful 3D Roblox adventure game screenshot, blocky gamer avatar exploring glowing secret treasure room, vibrant neon lighting"
    },
    {
        "name": "Roblox Sci-Fi Time Loop",
        "genre": "a clever sci-fi story about repeating the same 5 minutes and figuring out how to escape",
        "style": "bright colorful 3D Roblox futuristic city screenshot, blocky avatar looking at glowing holographic clock, crisp sci-fi lighting"
    },
    {
        "name": "Roblox Detective Whodunit",
        "genre": "a clever mini-mystery where a character notices one tiny clue that exposes a liar",
        "style": "bright colorful 3D Roblox Brookhaven mansion screenshot, two blocky avatars talking in sunny living room, sharp 3D game render"
    },
    {
        "name": "Roblox Survival Adventure",
        "genre": "an exciting survival adventure about getting stranded in nature or an elevator and outsmarting the problem",
        "style": "bright colorful 3D Roblox mountain adventure screenshot, blocky hiker avatars in dramatic weather, vivid cinematic game render"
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
    ranked = sorted(
        evo["niches"],
        key=lambda n: sum(scores.get(n["name"], [0])) / max(len(scores.get(n["name"], [1])), 1),
        reverse=True
    )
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
    prompt = (
        f"Write an engaging 8-scene YouTube Short story in this genre: {niche['genre']}. "
        "Keep it fun, suspenseful, and clean—NO creepy horror monsters. "
        "Include dialogue between characters (speaker must be 'narrator', 'main_char', or 'other_char'). "
        f"Do NOT repeat any of these past titles: {past}\n"
        "Return ONLY valid JSON with no markdown or extra text:\n"
        '{"title": "Catchy short title under 55 chars", "scenes": ['
        '{"speaker": "narrator", "line": "Strong hook sentence (12 words max).", "visual": "blocky avatar in dramatic opening scene"},'
        '{"speaker": "main_char", "line": "Character reacts or notices something unusual (12 words max).", "visual": "blocky avatar looking surprised at discovery"},'
        '{"speaker": "other_char", "line": "Second character replies or challenges them (12 words max).", "visual": "second blocky avatar talking with expressive pose"},'
        '{"speaker": "narrator", "line": "The problem escalates quickly (12 words max).", "visual": "both blocky avatars in tense moment"},'
        '{"speaker": "main_char", "line": "Main character spots a clever clue or idea (12 words max).", "visual": "close up of blocky avatar having realization"},'
        '{"speaker": "other_char", "line": "Second character tries to stop or question them (12 words max).", "visual": "dramatic conversation between two blocky avatars"},'
        '{"speaker": "narrator", "line": "The big reveal happens (12 words max).", "visual": "shocking twist moment wide shot"},'
        '{"speaker": "main_char", "line": "Punchy final twist line (12 words max).", "visual": "blocky avatar smiling at final outcome"}'
        ']}'
    )
    for _ in range(3):
        try:
            resp = requests.post(
                "https://pollinations.ai",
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
        ((35, 95, 210), (110, 55, 220)),
        ((25, 145, 175), (35, 75, 185)),
        ((145, 65, 210), (45, 115, 230)),
        ((40, 130, 220), (220, 125, 45))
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
    shirt = (255, 115, 185) if speaker == "other_char" else ((65, 185, 255) if speaker == "main_char" else (255, 215, 55))
    draw.rounded_rectangle([400, 480, 680, 750], radius=45, fill=(255, 220, 140), outline=(30, 35, 55), width=7)
    draw.rounded_rectangle([330, 770, 750, 1260], radius=30, fill=shirt, outline=(30, 35, 55), width=7)
    draw.ellipse([465, 585, 505, 635], fill=(30, 35, 55))
    draw.ellipse([575, 585, 615, 635], fill=(30, 35, 55))
    draw.arc([495, 635, 585, 695], start=10, end=170, fill=(30, 35, 55), width=7)
    img.filter(ImageFilter.GaussianBlur(0.5)).save(out_path)

def fetch_image(prompt, out_path, scene_idx, speaker):
    encoded = urllib.parse.quote(prompt)
    for model in ["flux", "turbo", "flux"]:
        url = f"https://pollinations.ai{encoded}?width=768&height=1344&model={model}&nologo=true&seed={random.randint(1, 999999)}"
        try:
            r = requests.get(url, timeout=45)
if r.status_code == 200 and len(r.content) > 8000:
with open(out_path, "wb") as f:
f.write(r.content)
img = Image.open(out_path).convert("RGB").resize((1080, 1920))
img.save(out_path)
return
except Exception:
time.sleep(3)
make_stylized_fallback(out_path, scene_idx, speaker)
async def make_tts(text, speaker, out_path):
voice, rate, pitch = VOICES.get(speaker, VOICES["narrator"])
communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
await communicate.save(out_path)
def make_caption_image(text, speaker, out_path):
img = Image.new("RGBA", (1080, 520), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)
try:
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 76)
except Exception:
font = ImageFont.load_default()
words = text.upper().split()
lines, line = [], []
for w in words:
if len(" ".join(line + [w])) <= 15:
line.append(w)
else:
lines.append(" ".join(line))
line = [w]
if line:
lines.append(" ".join(line))
y = 30
main_color = "#FF77CC" if speaker == "other_char" else ("#55CCFF" if speaker == "main_char" else "white")
for idx, l in enumerate(lines):
bbox = draw.textbbox((0, 0), l, font=font)
x = (1080 - (bbox[2] - bbox[0])) // 2
color = "#FFE600" if idx == len(lines) - 1 and speaker == "narrator" else main_color
draw.text((x, y), l, font=font, fill=color, stroke_width=8, stroke_fill="black")
y += 92
img.save(out_path)
def build_video(story, niche_style, video_path):
clips = []
temp_files = []
for idx, scene in enumerate(story["scenes"]):
img_p = f"temp_img_{idx}.jpg"
aud_p = f"temp_aud_{idx}.mp3"
cap_p = f"temp_cap_{idx}.png"
temp_files.extend([img_p, aud_p, cap_p])
speaker = scene.get("speaker", "narrator")
line_text = scene.get("line", "")
visual_desc = scene.get("visual", "bright colorful 3D Roblox story scene")
full_prompt = f"{niche_style}, {visual_desc}, vertical 9:16"
fetch_image(full_prompt, img_p, idx, speaker)
time.sleep(2)
asyncio.run(make_tts(line_text, speaker, aud_p))
make_caption_image(line_text, speaker, cap_p)
audio = AudioFileClip(aud_p)
dur = audio.duration + 0.12
bg = ImageClip(img_p).resized((1080, 1920)).with_duration(dur)
bg = bg.resized(lambda t: 1.0 + 0.12 * (t / dur))
cap = ImageClip(cap_p).with_duration(dur).with_position(("center", 1140))
comp = CompositeVideoClip([bg, cap], size=(1080, 1920)).with_audio(audio)
clips.append(comp)
final_video = concatenate_videoclips(clips, method="compose")
if os.path.exists(RAIN_FILE):
rain = AudioFileClip(RAIN_FILE).with_effects([afx.AudioLoop(duration=final_video.duration), afx.MultiplyVolume(0.06)])
final_audio = CompositeAudioClip([final_video.audio, rain])
final_video = final_video.with_audio(final_audio)
final_video.write_videofile(video_path, fps=24, codec="libx264", audio_codec="aac", logger=None)
final_video.close()
for c in clips:
c.close()
for f in temp_files:
if os.path.exists(f):
os.remove(f)
def upload_video(youtube, video_path, title, niche_name):
clean_title = f"{title[:88]} #shorts"
body = {
"snippet": {
"title": clean_title,
"description": f"Did you see that ending coming? ({niche_name}) #shorts #roblox #robloxstory #storytime #plottwist",
"tags": ["shorts", "roblox", "robloxstory", "storytime", "plottwist", "gaming"],
"categoryId": "24"
},
"status": {
"privacyStatus": "public",
"selfDeclaredMadeForKids": False,
"containsSyntheticMedia": True
}
}
media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
res = youtube.videos().insert(part="snippet,status", body=body, media_body=media).execute()
print(f"Uploaded successfully! Video ID: {res['id']} | Niche: {niche_name} | Title: {clean_title}")
return res["id"]
if name == "main":
print("Running Multi-Genre Self-Evolving Story Factory...")
youtube = get_youtube_service()
evo = load_evolution()
evo = evolve_if_needed(youtube, evo)
niche = random.choice(evo["niches"])
story = generate_story(niche)
print(f"Building 8-scene story [{niche['name']}]: {story['title']}")
build_video(story, niche["style"], "final_short.mp4")
vid_id = upload_video(youtube, "final_short.mp4", story["title"], niche["name"])
evo["videos"].append({"id": vid_id, "niche": niche["name"], "title": story["title"]})
save_evolution(evo)
