import os, io, json, time, random, asyncio, urllib.parse, requests, edge_tts
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont
from moviepy import ImageClip, AudioFileClip, CompositeVideoClip, CompositeAudioClip, concatenate_videoclips, afx
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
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

def fetch_horde_image(prompt, out_path):
    horde_base = "https://stablehorde." + "net/api/v2/generate"
    headers = {"apikey": "0000000000", "Client-Agent": "AutoShorts:1.0:bot"}
    payload = {
        "prompt": prompt,
        "params": {"width": 576, "height": 1024, "steps": 20, "cfg_scale": 7.0},
        "nsfw": False,
        "r2": True
    }
    try:
        r = requests.post(f"{horde_base}/async", headers=headers, json=payload, timeout=30)
        if r.status_code == 202:
            job_id = r.json()["id"]
            for _ in range(30):
                time.sleep(3)
                chk = requests.get(f"{horde_base}/check/{job_id}", headers=headers, timeout=15).json()
                if chk.get("done"):
                    st = requests.get(f"{horde_base}/status/{job_id}", headers=headers, timeout=20).json()
                    gens = st.get("generations", [])
                    if gens and gens[0].get("img"):
                        img_data = requests.get(gens[0]["img"], timeout=30).content
                        Image.open(io.BytesIO(img_data)).convert("RGB").resize((1080, 1920)).save(out_path)
                        return True
    except Exception:
        pass
    return False

def fetch_image(prompt, out_path):
    if fetch_horde_image(prompt, out_path):
        return
    encoded = urllib.parse.quote(prompt)
    base_url = "https://image." + "pollinations" + ".ai/prompt/"
    for model in ["flux", "turbo"]:
        try:
            r = requests.get(f"{base_url}{encoded}?width=768&height=1344&model={model}&nologo=true&seed={random.randint(1,999999)}", timeout=45)
            if r.status_code == 200 and len(r.content) > 8000:
                Image.open(io.BytesIO(r.content)).convert("RGB").resize((1080, 1920)).save(out_path)
                return
        except Exception:
            time.sleep(3)
    Image.new("RGB", (1080, 1920), (20, 25, 40)).save(out_path)

async def _edge_save(text, out_path):
    await edge_tts.Communicate(text, "en-US-AndrewNeural", rate="+8%").save(out_path)

def make_tts(text, out_path):
    for attempt in range(3):
        try:
            asyncio.run(_edge_save(text, out_path))
            if os.path.exists(out_path) and os.path.getsize(out_path) > 500:
                return
        except Exception:
            time.sleep(3 + attempt * 2)
    gTTS(text=text, lang="en", tld="com").save(out_path)

def make_caption(text, out_path):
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
    for i, l in enumerate(lines):
        bbox = draw.textbbox((0, 0), l, font=font)
        x = (1080 - (bbox[2] - bbox[0])) // 2
        draw.text((x, y), l, font=font, fill="#FFE600" if i == len(lines)-1 else "white", stroke_width=8, stroke_fill="black")
        y += 90
    img.save(out_path)

def build_video(story, style, video_path):
    clips, temps = [], []
    for idx, s in enumerate(story["scenes"]):
        ip, ap, cp = f"img_{idx}.jpg", f"aud_{idx}.mp3", f"cap_{idx}.png"
        temps.extend([ip, ap, cp])
        line = s.get("narration", "")
        fetch_image(f"{style}, {s.get('visual', 'group of blocky friends in dramatic scene')}, vertical 9:16", ip)
        make_tts(line, ap)
        make_caption(line, cp)
        aud = AudioFileClip(ap)
        dur = aud.duration + 0.15
        bg = ImageClip(ip).resized((1080, 1920)).with_duration(dur).resized(lambda t: 1.0 + 0.10 * (t / dur))
        cap = ImageClip(cp).with_duration(dur).with_position(("center", 1160))
        clips.append(CompositeVideoClip([bg, cap], size=(1080, 1920)).with_audio(aud))
    final = concatenate_videoclips(clips, method="compose")
    if os.path.exists(RAIN_FILE):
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
    story = generate_story(niche)
    build_video(story, niche["style"], "final_short.mp4")
    clean_title = f"{story['title'][:88]} #shorts"
    body = {
        "snippet": {
            "title": clean_title,
            "description": f"What would you have done? ({niche['name']}) #shorts #roblox #storytime #plottwist",
            "tags": ["shorts", "roblox", "storytime", "plottwist", "gaming"],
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
