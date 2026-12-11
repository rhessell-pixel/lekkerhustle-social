> **From 11 Dec 2026 (Ruan): ONE post a day, and every second day two (a reel + a PHOTO carousel), all `"mode": "auto"` (the website posts them
> to Instagram; if the Instagram connection is not set up yet it emails them instead), reels with upbeat brand music baked in
> (tools/music/track-1..3.m4a, original tracks). Reel 19:02, carousel 12:07 (SA time; from posting-time research, 11 Dec).** Two-post days are
> the even date ordinals (12, 14, 16 Dec ...). The older text below about three manual posts a day no longer applies.

# Lekker Hustle daily social posts

The website (backend, social_posts.py) reads this repo and, at 18:00 SA time every evening, emails Ruan tomorrow's three
posts with a "Save post N" button for each. Everything here goes public on Instagram and YouTube Shorts anyway, so the
repo is public. Never put keys or private files here. Nothing is posted automatically.

## One folder per day

```
queue/2026-11-19/
  content.json     (the words; input for tools/build.py)
  plan.json
  post1.mp4        post1.txt      (reel, 06:30)
  post2.mp4        post2.txt      (reel, 12:30)
  post3-01.png ... post3-07.png   post3.txt   (carousel, 18:30)
```

`plan.json`:

```json
{ "posts": [
  { "slot": 1, "time": "06:30", "type": "reel",     "mode": "manual", "files": ["post1.mp4"], "caption": "post1.txt" },
  { "slot": 2, "time": "12:30", "type": "reel",     "mode": "manual", "files": ["post2.mp4"], "caption": "post2.txt" },
  { "slot": 3, "time": "18:30", "type": "carousel", "mode": "manual", "files": ["post3-01.png", "post3-02.png"], "caption": "post3.txt" } ] }
```

- Times are Cape Town time. `type`: `reel` (one mp4), `carousel` (2-10 png/jpg, in order) or `image` (one png/jpg).
- File names: letters, numbers, `.`, `_`, `-` only. Reels: mp4 (H.264) 1080x1920 under 90 s. Carousel slides: 1080x1350.
- Captions: plain UTF-8 text exactly as it should appear, hook on line 1, ONE call to action, 3-5 hashtags at the end.
- The same reels are uploaded to YouTube Shorts; the save page shows a title and description to copy.

## Build a day

```
python3 tools/build.py queue/YYYY-MM-DD/content.json
```

Needs Playwright (chromium) and ffmpeg. See the header of `tools/build.py` for the content.json format.
Push the batch before 17:30 SA time so the 18:00 email can include it. `sample/` is a trial day, never emailed.

## Content rules

Audience: South African small business owners and side hustlers. Topics: how to build a business, entrepreneur tips,
getting customers, pricing, money habits, side hustles, using a website to be found. Only real, checkable facts; never invent
clients, quotes, results or statistics; no emojis on slides; do not advertise features Lekker Hustle has not built.

## Photos

Add `"photo": "2-4 search words"` to `reel1`, `reel2` and `carousel` in content.json (specific and visual, e.g. "busy barber shop").
The first reel frame and the carousel cover get a faded Pexels photo; other frames stay plain. The GitHub workflow
`.github/workflows/build-posts.yml` adds them after each push (Actions > "Add photos to posts" > Run workflow to redo a day).
It uses the repo secret `PEXELS_API_KEY` if set, otherwise the builder asks the Lekker Hustle backend. A picture never repeats
(`tools/used-photos.json`); delete `queue/<day>/photo-<post>.jpg` and rerun to get a different one.
