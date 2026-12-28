import os, json, time, random, asyncio, urllib.parse, requests, edge_tts
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from moviepy import ImageClip, AudioFileClip, CompositeVideoClip, CompositeAudioClip, concatenate_videoclips, afx
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from story import load_evolution, save_evolution, evolve_if_needed, generate_story

VOICES = {
    "narrator": ("en-US-AndrewNeural", "+8%", "+0Hz"),
    "main_char": ("en-US-BrianNeural", "+10%", "+2Hz"),
    "other_char": ("en-US-AvaNeural", "+8%", "+2Hz")
}
SCOPES = [
    "https://www." + "googleapis" + ".com/auth/youtube.upload",
    "https://www." + "googleapis" + ".com/auth/youtube.readonly"
]
RAIN_FILE = "rain.mp3"

def get_youtube_service():
    creds = Credentials.from_authorized_user_info(json.loads(os.environ["YOUTUBE_TOKEN"]), SCOPES)
    if not creds.valid and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)

def make_fallback(out_path, idx, speaker):
    palettes = [
        ((35, 95, 210), (110, 55, 220)),
        ((25, 145, 175), (35, 75, 185)),
        ((145, 65, 210), (45, 115, 230)),
        ((40, 130, 220), (220, 125, 45))
    ]
    c1, c2 = palettes[idx % 4]
    img = Image.new("RGB", (1080, 1920), c1)
    draw = ImageDraw.Draw(img)
    for y in range(1920):
        r = y / 1920
        draw.line([(0, y), (1080, y)], fill=(int(c1[0]*(1-r)+c2[0]*r), int(c1[1]*(1-r)+c2[1]*r), int(c1[2]*(1-r)+c2[2]*r)))
    shirt = (255, 115, 185) if speaker == "other_char" else ((65, 185, 255) if speaker == "main_char" else (255, 215, 55))
    draw.rounded_rectangle([400, 480, 680, 750], radius=45, fill=(255, 220, 140), outline=(30, 35, 55), width=7)
    draw.rounded_rectangle([330, 770, 750, 1260], radius=30, fill=shirt, outline=(30, 35, 55), width=7)
    draw.ellipse([465, 585, 505, 635], fill=(30, 35, 55))
    draw.ellipse([575, 585, 615, 635], fill=(30, 35, 55))
    draw.arc([495, 635, 585, 695], start=10, end=170, fill=(30, 35, 55), width=7)
    img.filter(ImageFilter.GaussianBlur(0.5)).save(out_path)

def fetch_image(prompt, out_path, idx, speaker):
    encoded = urllib.parse.quote(prompt)
    base = "https://image." + "pollinations" + ".ai/prompt/"
    for model in ["flux", "turbo"]:
        try:
            r = requests.get(f"{base}{encoded}?width=768&height=1344&model={model}&nologo=true&seed={random.randint(1,999999)}", timeout=45)
            if r.status_code == 200 and len(r.content) > 8000:
                with open(out_path, "wb") as f:
                    f.write(r.content)
                Image.open(out_path).convert("RGB").resize((1080, 1920)).save(out_path)
                return
        except Exception:
            time.sleep(3)
    make_fallback(out_path, idx, speaker)

async def _edge_save(text, speaker, out_path):
    v, r, p = VOICES.get(speaker, VOICES["narrator"])
    await edge_tts.Communicate(text, v, rate=r, pitch=p).save(out_path)

def make_tts(text, speaker, out_path):
    for attempt in range(3):
        try:
            asyncio.run(_edge_save(text, speaker, out_path))
            if os.path.exists(out_path) and os.path.getsize(out_path) > 500:
                return
        except Exception:
            time.sleep(3 + attempt * 2)
    tld = "co.uk" if speaker == "other_char" else ("ca" if speaker == "main_char" else "com")
    gTTS(text=text, lang="en", tld=tld).save(out_path)

def make_caption(text, speaker, out_path):
    img = Image.new("RGBA", (1080, 520), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 76)
    except Exception:
        font = ImageFont.load_default()
    lines, line = [], []
    for w in text.upper().split():
        if len(" ".join(line + [w])) <= 15:
            line.append(w)
        else:
            lines.append(" ".join(line))
            line = [w]
    if line:
        lines.append(" ".join(line))
    y = 30
    main_color = "#FF77CC" if speaker == "other_char" else ("#55CCFF" if speaker == "main_char" else "white")
    for i, l in enumerate(lines):
        bbox = draw.textbbox((0, 0), l, font=font)
        x = (1080 - (bbox[2] - bbox[0])) // 2
        draw.text((x, y), l, font=font, fill="#FFE600" if i == len(lines)-1 and speaker == "narrator" else main_color, stroke_width=8, stroke_fill="black")
        y += 92
    img.save(out_path)

def build_video(story, style, video_path):
    clips, temps = [], []
    for idx, s in enumerate(story["scenes"]):
        ip, ap, cp = f"img_{idx}.jpg", f"aud_{idx}.mp3", f"cap_{idx}.png"
        temps.extend([ip, ap, cp])
        sp, line = s.get("speaker", "narrator"), s.get("line", "")
        fetch_image(f"{style}, {s.get('visual', '3D Roblox scene')}, vertical 9:16", ip, idx, sp)
        time.sleep(2)
        make_tts(line, sp, ap)
        make_caption(line, sp, cp)
        aud = AudioFileClip(ap)
        dur = aud.duration + 0.12
        bg = ImageClip(ip).resized((1080, 1920)).with_duration(dur).resized(lambda t: 1.0 + 0.12 * (t / dur))
        cap = ImageClip(cp).with_duration(dur).with_position(("center", 1140))
        clips.append(CompositeVideoClip([bg, cap], size=(1080, 1920)).with_audio(aud))
    final = concatenate_videoclips(clips, method="compose")
    if os.path.exists(RAIN_FILE):
        rain = AudioFileClip(RAIN_FILE).with_effects([afx.AudioLoop(duration=final.duration), afx.MultiplyVolume(0.06)])
        final = final.with_audio(CompositeAudioClip([final.audio, rain]))
    final.write_videofile(video_path, fps=24, codec="libx264", audio_codec="aac", logger=None)
    final.close()
    for c in clips:
        c.close()
    for f in temps:
        if os.path.exists(f):
            os.remove(f)

if __name__ == "__main__":
    yt = get_youtube_service()
    evo = evolve_if_needed(yt, load_evolution())
    niche = random.choice(evo["niches"])
    story = generate_story(niche)
    build_video(story, niche["style"], "final_short.mp4")
    clean_title = f"{story['title'][:88]} #shorts"
    body = {
        "snippet": {
            "title": clean_title,
            "description": "Did you see that ending coming? #shorts #roblox #storytime",
            "tags": ["shorts", "roblox", "storytime", "plottwist"],
            "categoryId": "24"
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True
        }
    }
    res = yt.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload("final_short.mp4", chunksize=-1, resumable=True, mimetype="video/mp4")).execute()
    evo["videos"].append({"id": res["id"], "niche": niche["name"], "title": story["title"]})
    save_evolution(evo)
    print(f"Uploaded! ID: {res['id']} | Niche: {niche['name']}")
