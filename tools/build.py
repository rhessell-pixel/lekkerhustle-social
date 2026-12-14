#!/usr/bin/env python3
"""Builds one day's batch from a content file, in the Lekker Hustle post look
(black, flag-colour stripes, Bebas Neue headings, DM Sans text, gold highlight block).

    python3 tools/build.py queue/2026-11-19/content.json

FROM 11 DEC 2026 (Ruan): ONE reel a day, and every second day also a PHOTO carousel (content.json has "reel1" and, on those days,
"carousel"; old days with "reel2" still build). Posts are "auto": the website posts them (reel 19:02, carousel 12:07). Reels get
upbeat brand music baked in (tools/music/track-1..3.m4a). Writes post1.mp4 + post1.txt, post3-01.png ... + post3.txt and plan.json.
Needs Playwright (chromium) and ffmpeg.
The same mp4 files can be uploaded to YouTube Shorts.

content.json:
{
 "reel1":    {"frames": [{"s": "SMALL LINE", "b": "BIG WHITE WORDS", "h": "GOLD HIGHLIGHT", "u": "optional line under"}], "caption": "...", "photo": "optional"},
 "reel2":    {"frames": [...], "caption": "..."},
 "carousel": {"slides": [
     {"kind": "cover", "small": "...", "big": "...", "hl": "...", "sub": "..."},
     {"n": 1, "tag": "Topic", "title": "SHORT TITLE", "head": "One bold line", "body": "One or two sentences."},
     {"kind": "cta", "small": "...", "big": "...", "hl": "...", "sub": "..."}], "caption": "..."}
}
4-6 frames per reel (about 3 s each), 5-8 carousel slides. One idea per frame or slide.
PHOTOS: add "photo": "2-4 search words" to reel1, reel2 and/or carousel. The FIRST reel frame and the carousel COVER then get a faded
Pexels photo behind the text (other frames stay plain). With PEXELS_API_KEY in the environment it searches Pexels directly (portrait,
one of the top 5 not used before); without it, it asks our backend, which holds the key. The photo is kept as photo-<post>.jpg next to
content.json (rebuilds reuse it; delete it to get a new one). Used photo ids go in tools/used-photos.json so a picture never repeats.
No photo found or any error: the post is built without a photo, the build never fails.
"""
import json, os, sys, re, subprocess, shutil, base64
from pathlib import Path
from html import escape
from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
G, GOLD, RED, BLUE, BLACK = "#007A4D", "#FFB612", "#DE3831", "#002395", "#0A0A0A"
FONTS = {n: base64.b64encode((HERE / "fonts" / f).read_bytes()).decode() for n, f in
         [("bebas", "bebas-neue-latin-400-normal.woff2"), ("dm4", "dm-sans-latin-400-normal.woff2"), ("dm7", "dm-sans-latin-700-normal.woff2")]}
LOGO = base64.b64encode((HERE / "logo.png").read_bytes()).decode()
PEXELS_API = "https://lekker-hustle-production.up.railway.app/api/pexels/search"

CSS = f"""
@font-face{{font-family:Bebas;src:url(data:font/woff2;base64,{FONTS['bebas']})}}
@font-face{{font-family:DM;font-weight:400;src:url(data:font/woff2;base64,{FONTS['dm4']})}}
@font-face{{font-family:DM;font-weight:700;src:url(data:font/woff2;base64,{FONTS['dm7']})}}
*{{box-sizing:border-box;margin:0}}
body{{font-family:DM,sans-serif;color:#fff;background:{BLACK}}}
.slide{{position:relative;overflow:hidden;background:{BLACK}}}
.stripe{{position:absolute;left:0;right:0;height:14px;display:flex}}.stripe i{{flex:1}}
.logo{{position:absolute;left:70px;top:62px;height:64px}}
.url{{position:absolute;left:70px;bottom:52px;font-weight:700;font-size:28px;opacity:.85}}
.hint{{position:absolute;right:70px;bottom:52px;font-size:26px;opacity:.55}}
.cover{{position:absolute;left:70px;right:70px;text-align:center}}
.cover .s{{font-weight:700;font-size:34px;letter-spacing:4px;color:{GOLD};text-transform:uppercase}}
.cover .b{{font-family:Bebas;letter-spacing:2px;line-height:1.0;text-transform:uppercase;margin-top:22px}}
.cover .h{{display:inline-block;background:{GOLD};color:{BLACK};padding:0 26px;margin-top:10px}}
.cover .u{{font-size:40px;color:#d8d8d8;margin-top:46px;line-height:1.4}}
.tip{{position:absolute;left:90px;right:90px}}
.tip .tag{{font-size:28px;color:#9a9a9a;letter-spacing:3px;text-transform:uppercase}}
.tip .num{{font-family:Bebas;color:{GOLD};font-size:170px;line-height:1}}
.tip h1{{font-family:Bebas;font-weight:400;font-size:104px;line-height:1.0;letter-spacing:2px;text-transform:uppercase;color:{GOLD};margin-top:6px}}
.tip h2{{font-size:46px;line-height:1.25;font-weight:700;margin-top:40px}}
.tip p{{font-size:38px;line-height:1.5;color:#cfcfcf;margin-top:26px}}
.dots{{position:absolute;left:0;right:0;display:flex;justify-content:center;gap:14px}}
.dots i{{width:14px;height:14px;border-radius:7px;background:#3a3a3a}}.dots i.on{{background:{GOLD};width:44px}}
"""
STRIPES = "".join(f'<i style="background:{c}"></i>' for c in (G, GOLD, RED, BLUE))


USED_FILE = HERE / "used-photos.json"
try:
    USED = json.loads(USED_FILE.read_text())
except Exception:
    USED = {}
CREDITS = []
UA = {"User-Agent": "Mozilla/5.0 (LekkerHustle social builder)", "Accept": "application/json"}


def photo_for(day: Path, post: str, query, h: int):
    """Photo bytes for a post (reel1, reel2, carousel) or None."""
    if not query:
        return None
    local = day / f"photo-{post}.jpg"
    if local.exists():
        return local.read_bytes()
    import urllib.request, urllib.parse, random
    try:
        key = os.environ.get("PEXELS_API_KEY", "").strip()
        q = urllib.parse.quote(query)
        if key:
            req = urllib.request.Request(f"https://api.pexels.com/v1/search?query={q}&orientation=portrait&per_page=20", headers={**UA, "Authorization": key})
            photos = json.loads(urllib.request.urlopen(req, timeout=20).read()).get("photos", [])
            url_of = lambda p: p["src"]["original"] + f"?auto=compress&cs=tinysrgb&fit=crop&w=1080&h={h}"
        else:
            req = urllib.request.Request(f"{PEXELS_API}?q={q}&per_page=20", headers=UA)
            photos = json.loads(urllib.request.urlopen(req, timeout=20).read()).get("photos", [])
            url_of = lambda p: p["src"].get("large2x") or p["src"].get("large")
        fresh = [p for p in photos if str(p.get("id")) not in USED][:5]
        if not fresh:
            print(f'Pexels: nothing new for "{query}"'); return None
        p = random.choice(fresh)
        img = urllib.request.urlopen(urllib.request.Request(url_of(p), headers=UA), timeout=40).read()
        local.write_bytes(img)
        USED[str(p["id"])] = {"day": day.name, "query": query, "url": p.get("url")}
        CREDITS.append({"post": post, "query": query, "photographer": p.get("photographer"), "url": p.get("url")})
        return img
    except Exception as e:
        print(f'no photo for "{query}": {e}')
        return None


def photo_layer(img, pos="center", op=.5, dark=.12):
    """Faded photo: about 50% opacity (carousel slides 75%), saturation down a little, darker top and bottom."""
    if not img:
        return ""
    return (f'<div style="position:absolute;inset:0;background:url(data:image/jpeg;base64,{base64.b64encode(img).decode()}) {pos}/cover;opacity:{op};filter:saturate(.85) contrast(1.05)"></div>'
            f'<div style="position:absolute;inset:0;background:linear-gradient(rgba(10,10,10,.78),rgba(10,10,10,{dark}) 38%,rgba(10,10,10,{dark}) 62%,rgba(10,10,10,.85))"></div>')


def big_size(txt, tall):
    n = len(txt)
    base = 200 if tall else 150
    return base if n <= 18 else int(base * .82) if n <= 32 else int(base * .68) if n <= 52 else int(base * .56)


def wrap(w, h, inner, photo=None, strong=False, extra="", pos="center", op=.5, dark=.12):
    return f"""<html><head><style>{CSS}</style></head><body><div class="slide" style="width:{w}px;height:{h}px">
{photo_layer(photo, pos, op, dark)}<div class="stripe" style="top:0">{STRIPES}</div><div class="stripe" style="bottom:0">{STRIPES}</div>
<img class="logo" src="data:image/png;base64,{LOGO}">{inner}<div class="url">lekkerhustle.co.za</div>{extra}</div></body></html>"""


def cover_html(w, h, small, big, hl, sub, photo=None, pos="center", op=.5, dark=.12):
    tall = h > 1500
    sz = big_size((big or "") + " " + (hl or ""), tall)
    top = 560 if tall else 300
    inner = (f'<div class="cover" style="top:{top}px"><div class="s">{escape(small or "")}</div>'
             f'<div class="b" style="font-size:{sz}px">{escape(big or "")}'
             + (f'<br><span class="h">{escape(hl)}</span>' if hl else "") + '</div>'
             + (f'<div class="u">{escape(sub)}</div>' if sub else "") + '</div>')
    return wrap(w, h, inner, photo, strong=True, pos=pos, op=op, dark=dark)


def tip_html(w, h, s, idx, total, photo=None, pos="center", op=.5, dark=.12):
    inner = (f'<div class="tip" style="top:210px">'
             + (f'<div class="num">{escape(str(s["n"]))}</div>' if s.get("n") else "")
             + (f'<div class="tag">{escape(s.get("tag", ""))}</div>' if s.get("tag") else "")
             + (f'<h1>{escape(s["title"])}</h1>' if s.get("title") else "")
             + (f'<h2>{escape(s["head"])}</h2>' if s.get("head") else "")
             + (f'<p>{escape(s["body"])}</p>' if s.get("body") else "") + '</div>')
    dots = f'<div class="dots" style="bottom:70px">{"".join(f"<i class=on></i>" if k == idx else "<i></i>" for k in range(total))}</div>'
    return wrap(w, h, inner, photo, extra=dots, pos=pos, op=op, dark=dark)


def shot(page, html, out, w, h):
    page.set_viewport_size({"width": w, "height": h})
    page.set_content(html)
    page.wait_for_timeout(250)
    kw = {"type": "jpeg", "quality": 92} if str(out).endswith(".jpg") else {}   # carousel slides are JPEG: Instagram's API takes JPEG only
    page.screenshot(path=str(out), clip={"x": 0, "y": 0, "width": w, "height": h}, **kw)


def frame_html(f, photo, idx, total):
    """A reel frame: s = small line, b = big words, h = highlight, u = line under. Last frame is the call to action."""
    return cover_html(1080, 1920, f.get("s", ""), f.get("b", ""), f.get("h", ""), f.get("u", ""), photo if idx == 1 else None)


CROPS = ["50% 50%", "20% 30%", "80% 60%", "30% 80%", "70% 20%", "50% 90%", "10% 60%", "90% 40%", "40% 10%"]


def slide_html(s, photo, idx, total):
    """PHOTO CAROUSEL (Ruan, 11 Dec 2026): every slide is a photo (75%, darker in the middle for the text) with its text over it."""
    kw = dict(pos=CROPS[idx % len(CROPS)], op=.7, dark=.55)
    if s.get("kind") in ("cover", "cta"):
        return cover_html(1080, 1350, s.get("small", ""), s.get("big", ""), s.get("hl", ""), s.get("sub", ""), photo, **kw)
    return tip_html(1080, 1350, s, idx, total, photo, **kw)


def add_music(video: Path, secs: float):
    """Brand music mixed into the reel; picture copied untouched. Every reel gets its OWN track (14 Dec 2026, Ruan: "the same song is being
    used, needs to be different every time"), made by tools/make-reel-music.py from a seed (brand + day + post), so it never repeats or
    matches PaceShark's. If that fails, one of the three old tracks (tools/music/track-1..3.m4a)."""
    try:
        import datetime, shutil
        track = video.with_suffix(".music.m4a")
        py = "/usr/bin/python3" if Path("/usr/bin/python3").exists() else (shutil.which("python3") or "python3")
        made = subprocess.run([py, str(HERE / "make-reel-music.py"), "--seed", f"lh-{video.parent.name}-{video.name}", "--dur", str(secs),
                               "--out", str(track), "--brand", "lh"]).returncode == 0 and track.exists()
        if not made:
            print("own track not made, using a stock one")
            n = (datetime.date.fromisoformat(video.parent.name).toordinal() % 3) + 1
            track = HERE / "music" / f"track-{n}.m4a"
        if not track.exists():
            return
        tmp = video.with_suffix(".tmp.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-ss", "0", "-i", str(track), "-t", str(secs), "-map", "0:v", "-map", "1:a",
                        "-af", f"volume=0.85,afade=t=in:d=0.5,afade=t=out:st={max(0, secs - 1.5):.2f}:d=1.5", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                        "-shortest", "-movflags", "+faststart", str(tmp)], check=True)
        tmp.replace(video)
        if track.name.endswith(".music.m4a"):
            track.unlink(missing_ok=True)
    except Exception as e:
        print("music not added:", e)


def main(cfile: Path):
    day = cfile.parent
    c = json.loads(cfile.read_text())
    if "reel1" not in c:
        sys.exit('content.json needs "reel1"')
    with sync_playwright() as p:
        b = p.chromium.launch(); page = b.new_page()
        reels = [(n, key) for n, key in ((1, "reel1"), (2, "reel2")) if key in c]
        for n, key in reels:
            reel = c[key]; tmp = day / f"_frames{n}"; tmp.mkdir(exist_ok=True)
            fs = reel["frames"]
            rphoto = photo_for(day, key, reel.get("photo"), 1920)
            for i, f in enumerate(fs, 1):
                shot(page, frame_html(f, rphoto, i, len(fs)), tmp / f"f{i}.png", 1080, 1920)
            sec = reel.get("seconds", 3)
            (tmp / "list.txt").write_text("".join(f"file 'f{i}.png'\nduration {sec}\n" for i in range(1, len(fs) + 1)) + f"file 'f{len(fs)}.png'\n")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt"),
                            "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an", str(day / f"post{n}.mp4")], check=True)
            add_music(day / f"post{n}.mp4", len(fs) * sec)
            shutil.rmtree(tmp)
            (day / f"post{n}.txt").write_text(reel["caption"].strip() + "\n")
        sl = c.get("carousel", {}).get("slides", [])
        if sl:
            cphoto = photo_for(day, "carousel", c["carousel"].get("photo"), 1350)
            for i, s in enumerate(sl):
                sp = (photo_for(day, f"carousel-{i + 1}", s.get("photo"), 1350) if i and s.get("photo") else None) or cphoto
                shot(page, slide_html(s, sp, i, len(sl)), day / f"post3-{i + 1:02d}.jpg", 1080, 1350)
            (day / "post3.txt").write_text(c["carousel"]["caption"].strip() + "\n")
        b.close()
    # From 11 Dec 2026 (Ruan): all posts are "auto" (the website posts them). Reel 19:02 (SA evening peak), carousel 12:07 (lunch). Odd minutes on purpose.
    posts = []
    if sl:
        posts.append({"slot": 3, "time": "12:07", "type": "carousel", "mode": "auto", "files": [f"post3-{i + 1:02d}.jpg" for i in range(len(sl))], "caption": "post3.txt"})
    posts.append({"slot": 1, "time": "19:02", "type": "reel", "mode": "auto", "files": ["post1.mp4"], "caption": "post1.txt"})
    if "reel2" in c:
        posts.append({"slot": 2, "time": "17:00", "type": "reel", "mode": "auto", "files": ["post2.mp4"], "caption": "post2.txt"})
    plan = {"posts": posts}
    if CREDITS:
        plan["photos"] = CREDITS
        USED_FILE.write_text(json.dumps(USED, indent=1) + "\n")
    (day / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    print("built", day)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
