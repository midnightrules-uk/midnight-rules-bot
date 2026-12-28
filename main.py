import os, io, json, time, random, asyncio, urllib.parse, requests, edge_tts
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont
from moviepy import ImageClip, AudioFileClip, CompositeVideoClip, CompositeAudioClip, concatenate_videoclips, afx
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from story import load_evolution, save_evolution, evolve_if_needed, generate_story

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

def fetch_image(prompt, out_path, prev_path):
    encoded = urllib.parse.quote(prompt)
    base_url = "https://image." + "pollinations" + ".ai/prompt/"
    for model in ["flux", "turbo"]:
        try:
            r = requests.get(f"{base_url}{encoded}?width=768&height=1344&model={model}&nologo=true&seed={random.randint(1,999999)}", timeout=35)
            if r.status_code == 200 and len(r.content) > 8000:
                Image.open(io.BytesIO(r.content)).convert("RGB").resize((1080, 1920)).save(out_path)
                return
        except Exception:
            time.sleep(2)
    if prev_path and os.path.exists(prev_path):
        img = Image.open(prev_path).convert("RGB")
        w, h = img.size
        img.crop((90, 160, w - 90, h - 160)).resize((1080, 1920)).save(out_path)
        return
    img = Image.new("RGB", (1080, 1920), (35, 85, 190))
    draw = ImageDraw.Draw(img)
    for y in range(1920):
        draw.line([(0, y), (1080, y)], fill=(int(35 + 90*(y/1920)), int(85 - 30*(y/1920)), 190))
    img.save(out_path)

async def _edge_save(text, voice, rate, out_path):
    await edge_tts.Communicate(text, voice, rate=rate).save(out_path)

def make_tts(text, speaker, mood, out_path):
    if speaker == "narrator":
        voice = "en-US-ChristopherNeural" if mood == "horror" else "en-US-AndrewNeural"
        rate = "+4%" if mood == "horror" else "+10%"
    elif speaker == "char2":
        voice = "en-US-AvaNeural"
        rate = "+10%"
    else:
        voice = "en-US-BrianNeural"
        rate = "+10%"
    for attempt in range(3):
        try:
            asyncio.run(_edge_save(text, voice, rate, out_path))
            if os.path.exists(out_path) and os.path.getsize(out_path) > 500:
                return
        except Exception:
            time.sleep(3 + attempt * 2)
    tld = "co.uk" if speaker == "char2" else "com"
    gTTS(text=text, lang="en", tld=tld).save(out_path)

def make_caption(text, speaker, out_path):
    img = Image.new("RGBA", (1080, 520), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 74)
    except Exception:
        font = ImageFont.load_default()
    lines, line = [], []
    for w in text.upper().split():
        if len(" ".join(line + [w])) <= 16:
            line.append(w)
        else:
            lines.append(" ".join(line))
            line = [w]
    if line:
        lines.append(" ".join(line))
    y = 30
    color = "#FF77CC" if speaker == "char2" else ("#55CCFF" if speaker == "char1" else "#FFE600")
    for l in lines:
        bbox = draw.textbbox((0, 0), l, font=font)
        x = (1080 - (bbox[2] - bbox[0])) // 2
        draw.text((x, y), l, font=font, fill=color, stroke_width=8, stroke_fill="black")
        y += 90
    img.save(out_path)

def build_video(story, style, mood, video_path):
    clips, temps = [], []
    prev_img = None
    for idx, b in enumerate(story["beats"]):
        img1, img2 = f"img_{idx}_a.jpg", f"img_{idx}_b.jpg"
        aud_p, cap_p = f"aud_{idx}.mp3", f"cap_{idx}.png"
        temps.extend([img1, img2, aud_p, cap_p])

        speaker = b.get("speaker", "char1")
        line = b.get("line", "")
        shot1 = b.get("shot1", "wide shot of blocky teen friends")
        shot2 = b.get("shot2", "close up of blocky teen reacting")

        fetch_image(f"{shot1}, {style}, vertical 9:16", img1, prev_img)
        prev_img = img1
        fetch_image(f"{shot2}, {style}, vertical 9:16", img2, prev_img)
        prev_img = img2

        make_tts(line, speaker, mood, aud_p)
        make_caption(line, speaker, cap_p)

        aud = AudioFileClip(aud_p)
        total_dur = aud.duration + 0.12
        half_dur = total_dur / 2.0

        bg1 = ImageClip(img1).resized((1080, 1920)).with_duration(half_dur).resized(lambda t, d=half_dur: 1.0 + 0.08 * (t / d))
        bg2 = ImageClip(img2).resized((1080, 1920)).with_duration(half_dur).resized(lambda t, d=half_dur: 1.08 - 0.08 * (t / d))
        bg_seq = concatenate_videoclips([bg1, bg2], method="compose")

        cap = ImageClip(cap_p).with_duration(total_dur).with_position(("center", 1160))
        comp = CompositeVideoClip([bg_seq, cap], size=(1080, 1920)).with_audio(aud)
        clips.append(comp)

    final = concatenate_videoclips(clips, method="compose")
    if mood == "horror" and os.path.exists(RAIN_FILE):
        rain = AudioFileClip(RAIN_FILE).with_effects([afx.AudioLoop(duration=final.duration), afx.MultiplyVolume(0.08)])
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
    mood = niche.get("mood", "upbeat")
    story = generate_story(niche)
    build_video(story, niche["style"], mood, "final_short.mp4")
    clean_title = f"{story['title'][:88]} #shorts"
    body = {
        "snippet": {
            "title": clean_title,
            "description": f"What would you do? ({niche['name']}) #shorts #roblox #storytime #plottwist",
            "tags": ["shorts", "roblox", "storytime", "plottwist", "gaming"],
            "categoryId": "24"
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True
        }
    }
    try:
        res = yt.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload("final_short.mp4", chunksize=-1, resumable=True, mimetype="video/mp4")).execute()
        evo["videos"].append({"id": res["id"], "niche": niche["name"], "title": story["title"]})
        save_evolution(evo)
        print(f"Uploaded! ID: {res['id']} | Niche: {niche['name']}")
    except HttpError as e:
        if "uploadLimitExceeded" in str(e):
            print("YouTube daily upload limit reached—will upload automatically on the next scheduled run.")
        else:
            raise
