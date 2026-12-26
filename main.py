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
VOICE = "en-US-ChristopherNeural"
SCOPES = ["https://www." + "googleapis" + ".com/auth/youtube.upload"]
HISTORY_FILE = "history.txt"
RAIN_FILE = "rain.mp3"
# ============================================

LOCATIONS = [
    "a 24-hour laundromat at 3 AM", "an isolated pine forest fire lookout tower",
    "the last night bus route in London", "an underground subway station after midnight",
    "a roadside petrol station in the middle of nowhere", "an empty 1990s shopping mall security shift",
    "a lighthouse on a foggy cliff", "a secluded cabin in the Scottish Highlands",
    "an abandoned hospital basement", "a snowy mountain ranger station"
]

def get_youtube_service():
    token_data = json.loads(os.environ["YOUTUBE_TOKEN"])
    creds = Credentials.from_authorized_user_info(token_data, SCOPES)
    if not creds.valid and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)

def generate_story():
    past = ""
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            past = f.read()[-1500:]
    place = random.choice(LOCATIONS)
    prompt = f"""Write a short, creepy 'Survival Rules' horror story set in {place} featuring distinct characters.
Do NOT repeat any of these past titles: {past}
Return ONLY valid JSON with no markdown or extra text, using this exact format:
{{
  "title": "Catchy short title under 55 chars",
  "scenes": [
    {{"narration": "Hook sentence introducing your shift and Rule 1 (14 words max).", "image_prompt": "3D Roblox horror game character in security uniform looking terrified inside {place}, dramatic cinematic lighting, vertical"}},
    {{"narration": "Rule 2 warning about the stranger at 2 AM (14 words max).", "image_prompt": "3D Roblox horror game character with pale face and glowing white eyes tapping on glass window at night, creepy atmosphere"}},
    {{"narration": "Rule 3 warning what happens if you answer them (14 words max).", "image_prompt": "3D Roblox horror game character hiding behind counter with flashlight while tall shadow monster stands in doorway, dramatic lighting"}},
    {{"narration": "Creepy twist ending sentence (14 words max).", "image_prompt": "3D Roblox horror game character looking back over shoulder in horror at smiling entity in dark hallway, cinematic"}}
  ]
}}"""
    text_url = "https://text." + "pollinations" + ".ai/"
    for _ in range(3):
        try:
            resp = requests.post(
                text_url,
                json={
                    "messages": [{"role": "user", "content": prompt}],
                    "model": "openai",
                    "jsonMode": True
                },
                timeout=60
            )
            raw = resp.text.strip()
            if "```" in raw:
                raw = raw.split("```")[1].replace("json", "", 1).strip()
            data = json.loads(raw)
            if "title" in data and "scenes" in data:
                with open(HISTORY_FILE, "a", encoding="utf-8") as f:
                    f.write(data["title"] + "\n")
                return data
        except Exception:
            time.sleep(2)

    return {
        "title": f"3 Rules For Surviving {place[:30]}",
        "scenes": [
            {"narration": f"If you work the night shift at {place}, memorize these three rules.", "image_prompt": f"3D Roblox horror game character in uniform looking nervous inside {place}, dramatic lighting"},
            {"narration": "Rule one: if a tall smiling man knocks at 2 AM, never look up.", "image_prompt": "3D Roblox horror game character with wide smile tapping on glass door at night, eerie lighting"},
            {"narration": "Rule two: if the lights flicker red, hide under the desk immediately.", "image_prompt": "3D Roblox horror game character hiding under desk in red emergency light while shadow figure walks past"},
            {"narration": "Rule three: the person checking on you at 5 AM is not your boss.", "image_prompt": "3D Roblox horror game character staring in shock at doppelganger in hallway, cinematic horror"}
        ]
    }

def fetch_image(prompt, out_path):
    encoded = urllib.parse.quote(prompt)
    base_url = "https://image." + "pollinations" + ".ai/prompt/"
    url = f"{base_url}{encoded}?width=1080&height=1920&nologo=true&seed={random.randint(1,99999)}"
    for _ in range(3):
        try:
            r = requests.get(url, timeout=60)
            if r.status_code == 200 and len(r.content) > 5000:
                with open(out_path, "wb") as f:
                    f.write(r.content)
                return
        except Exception:
            time.sleep(2)
    img = Image.new("RGB", (1080, 1920), (18, 22, 32))
    draw = ImageDraw.Draw(img)
    for _ in range(4000):
        x, y = random.randint(0, 1079), random.randint(0, 1919)
        v = random.randint(20, 55)
        draw.point((x, y), fill=(v, v + 5, v + 15))
    img.filter(ImageFilter.GaussianBlur(1)).save(out_path)

async def make_tts(text, out_path):
    communicate = edge_tts.Communicate(text, VOICE, rate="+8%")
    await communicate.save(out_path)

def make_caption_image(text, out_path):
    img = Image.new("RGBA", (1080, 500), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 76)
    except Exception:
        font = ImageFont.load_default()
    words = text.upper().split()
    lines, line = [], []
    for w in words:
        if len(" ".join(line + [w])) <= 16:
            line.append(w)
        else:
            lines.append(" ".join(line))
            line = [w]
    if line:
        lines.append(" ".join(line))
    y = 30
    for l in lines:
        bbox = draw.textbbox((0, 0), l, font=font)
        x = (1080 - (bbox[2] - bbox[0])) // 2
        draw.text((x, y), l, font=font, fill="#FFE600" if "RULE" in l else "white", stroke_width=7, stroke_fill="black")
        y += 92
    img.save(out_path)

def build_video(story, video_path):
    clips = []
    temp_files = []
    for idx, scene in enumerate(story["scenes"]):
        img_p = f"temp_img_{idx}.jpg"
        aud_p = f"temp_aud_{idx}.mp3"
        cap_p = f"temp_cap_{idx}.png"
        temp_files.extend([img_p, aud_p, cap_p])

        fetch_image(scene["image_prompt"], img_p)
        asyncio.run(make_tts(scene["narration"], aud_p))
        make_caption_image(scene["narration"], cap_p)

        audio = AudioFileClip(aud_p)
        dur = audio.duration + 0.2
        bg = ImageClip(img_p).resized((1080, 1920)).with_duration(dur)
        bg = bg.resized(lambda t: 1.0 + 0.08 * (t / dur))
        cap = ImageClip(cap_p).with_duration(dur).with_position(("center", 1180))

        comp = CompositeVideoClip([bg, cap], size=(1080, 1920)).with_audio(audio)
        clips.append(comp)

    final_video = concatenate_videoclips(clips, method="compose")
    if os.path.exists(RAIN_FILE):
        rain = AudioFileClip(RAIN_FILE).with_effects([afx.AudioLoop(duration=final_video.duration), afx.MultiplyVolume(0.15)])
        final_audio = CompositeAudioClip([final_video.audio, rain])
        final_video = final_video.with_audio(final_audio)

    final_video.write_videofile(video_path, fps=24, codec="libx264", audio_codec="aac", logger=None)
    final_video.close()
    for c in clips:
        c.close()
    for f in temp_files:
        if os.path.exists(f):
            os.remove(f)

def upload_video(youtube, video_path, title):
    clean_title = f"{title[:88]} #shorts"
    body = {
        "snippet": {
            "title": clean_title,
            "description": "Which rule would you break first? #shorts #robloxhorror #scarystories #horror #rules",
            "tags": ["shorts", "roblox", "horror", "scary", "rules", "creepy"],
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
    print(f"Uploaded successfully! Video ID: {res['id']} | Title: {clean_title}")

if __name__ == "__main__":
    print("Running Midnight Rules Cloud AutoShorts...")
    youtube = get_youtube_service()
    story = generate_story()
    print(f"Building video: {story['title']}")
    build_video(story, "final_short.mp4")
    print("Uploading to YouTube...")
    upload_video(youtube, "final_short.mp4", story["title"])
