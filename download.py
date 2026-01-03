# download.py
# Reddit Meme + Video Downloader with Phone Server

import requests
import os
import time
import json
import subprocess
from PIL import Image, ImageDraw, ImageFont

# ================= CONFIG =================

SUBREDDITS = [
    #"AveragePicsOfNZ",
    "linuxmemes",
    "programminghumor",
    "dankmemes",
    "me_irl",
    "funny",
    "trynottolaugh",
    "memes",
    
]

PER_SUBREDDIT_IMAGES = 30
PER_SUBREDDIT_VIDEOS = 10

SORT = "top"          # top | new | hot
TIME_RANGE = "week"   # for top

ADD_HEADERS = True
NORMALIZE_IMAGES = True

MAX_IMAGE_WIDTH = 1080

# (Old constants removed/ignored in favor of dynamic sizing)
SLEEP = 2

BASE_DIR = "memes"
RAW_IMG_DIR = f"{BASE_DIR}/raw_images"
FINAL_IMG_DIR = f"{BASE_DIR}/images"
VIDEO_DIR = f"{BASE_DIR}/videos"
META_DIR = f"{BASE_DIR}/meta"

for d in [RAW_IMG_DIR, FINAL_IMG_DIR, VIDEO_DIR, META_DIR]:
    os.makedirs(d, exist_ok=True)

HEADERS = {
    "User-Agent": "OfflineMemePhone/1.0 (beluga-studios)"
}

# ================= FONT =================

def load_font(size):
    try:
        from PIL import __file__ as pil_file
        font_path = os.path.join(
            os.path.dirname(pil_file),
            "fonts",
            "DejaVuSans.ttf"
        )
        return ImageFont.truetype(font_path, size)
    except Exception as e:
        # Fallback or raise error
        raise RuntimeError("TrueType font required (DejaVuSans)")

# ================= HELPER FUNCTIONS =================

def save_meta(pid, subreddit, title, is_video=False):
    """Saves metadata so server.py knows which sub this belongs to."""
    data = {
        "id": pid,
        "subreddit": subreddit,
        "title": title,
        "type": "video" if is_video else "image"
    }
    with open(os.path.join(META_DIR, f"{pid}.json"), "w") as f:
        json.dump(data, f)

def normalize_image(img):
    if img.width <= MAX_IMAGE_WIDTH:
        return img
    ratio = MAX_IMAGE_WIDTH / img.width
    new_h = int(img.height * ratio)
    return img.resize((MAX_IMAGE_WIDTH, new_h), Image.LANCZOS)

def add_header(img, title, subreddit):
    # Dynamic Header Logic:
    # 1. Base sizes on Image Width (so text looks consistent regardless of image height)
    base_w = img.width
    
    # Title ~4% of width, Subreddit ~2.5% of width
    title_size = max(24, int(base_w * 0.04))
    sub_size = max(16, int(base_w * 0.025))
    
    title_font = load_font(title_size)
    sub_font = load_font(sub_size)
    
    # Margins and Spacing
    padding_x = int(base_w * 0.03) # 3% side padding
    padding_y = int(base_w * 0.02) # 2% vertical padding
    
    # 2. Wrap Text
    max_text_width = base_w - (padding_x * 2)
    draw_dummy = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    
    def wrap(text, font, max_w):
        words = text.split()
        lines = []
        cur_line = ""
        for w in words:
            test_line = cur_line + (" " if cur_line else "") + w
            # usage of draw.textlength or textbbox depending on pillow version
            if draw_dummy.textlength(test_line, font=font) <= max_w:
                cur_line = test_line
            else:
                if cur_line: lines.append(cur_line)
                cur_line = w
        if cur_line:
            lines.append(cur_line)
        return lines

    title_lines = wrap(title, title_font, max_text_width)
    
    # 3. Calculate Header Height
    # Height of "r/subreddit" line + gap + height of all title lines + padding
    sub_line_height = int(sub_size * 1.3)
    title_line_height = int(title_size * 1.25)
    
    total_title_height = len(title_lines) * title_line_height
    
    header_h = padding_y + sub_line_height + (padding_y // 2) + total_title_height + padding_y
    
    # 4. Create Image
    new_img = Image.new("RGB", (img.width, img.height + header_h), (18, 18, 18))
    new_img.paste(img, (0, header_h))
    
    draw = ImageDraw.Draw(new_img)
    
    current_y = padding_y
    
    # Draw Subreddit
    draw.text((padding_x, current_y), f"r/{subreddit}", fill=(170, 170, 170), font=sub_font)
    current_y += sub_line_height + (padding_y // 2)
    
    # Draw Title Lines
    for line in title_lines:
        draw.text((padding_x, current_y), line, fill=(255, 255, 255), font=title_font)
        current_y += title_line_height

    return new_img

# ================= VIDEO =================

def download_reddit_video(post_url, out_name):
    out = os.path.join(VIDEO_DIR, out_name + ".mp4")
    if os.path.exists(out):
        return
    # yt-dlp is great for reddit videos
    subprocess.run([
        "yt-dlp",
        "-f", "bv*+ba/b",
        "--merge-output-format", "mp4",
        "-o", out,
        post_url
    ])

# ================= MAIN =================

seen = set()

for sub in SUBREDDITS:
    print(f"\n=== r/{sub} ===")
    after = None
    img_count = 0
    vid_count = 0

    while img_count < PER_SUBREDDIT_IMAGES or vid_count < PER_SUBREDDIT_VIDEOS:
        url = f"https://www.reddit.com/r/{sub}/{SORT}.json"
        try:
            r = requests.get(url, headers=HEADERS, params={
                "limit": 25,
                "t": TIME_RANGE,
                "after": after
            })
            if r.status_code != 200:
                print(f"Error {r.status_code}")
                break
            data = r.json()
        except Exception as e:
            print(f"Network error: {e}")
            break

        after = data["data"].get("after")
        children = data["data"].get("children", [])
        
        if not children:
            break

        for post in children:
            d = post["data"]
            pid = d["id"]
            if pid in seen:
                continue

            seen.add(pid)
            title = d.get("title", "")

            # ---------- IMAGE ----------
            url_img = d.get("url", "")
            if img_count < PER_SUBREDDIT_IMAGES and url_img.lower().endswith((".jpg", ".png", ".jpeg", ".webp")):
                try:
                    raw = os.path.join(RAW_IMG_DIR, pid + ".jpg")
                    final = os.path.join(FINAL_IMG_DIR, pid + ".jpg")

                    img = Image.open(requests.get(url_img, headers=HEADERS, stream=True).raw).convert("RGB")
                    if NORMALIZE_IMAGES:
                        img = normalize_image(img)

                    img.save(raw, quality=95)

                    if ADD_HEADERS:
                        img = add_header(img, title, sub)

                    img.save(final, quality=95)
                    
                    # SAVE META!
                    save_meta(pid, sub, title, is_video=False)
                    
                    img_count += 1
                    print(f"IMG {img_count}/{PER_SUBREDDIT_IMAGES}")
                except Exception as e:
                    # print(f"Img fail: {e}")
                    pass

            # ---------- VIDEO ----------
            if vid_count < PER_SUBREDDIT_VIDEOS and d.get("is_video"):
                try:
                    download_reddit_video("https://reddit.com" + d["permalink"], pid)
                    
                    # Verify file exists before saving meta
                    if os.path.exists(os.path.join(VIDEO_DIR, pid + ".mp4")):
                        save_meta(pid, sub, title, is_video=True)
                        vid_count += 1
                        print(f"VID {vid_count}/{PER_SUBREDDIT_VIDEOS}")
                except Exception as e:
                    # print(f"Vid fail: {e}")
                    pass

        if after is None:
            break
        time.sleep(SLEEP)

print("\nDownload complete")

# ================= PHONE SERVER =================

print("run server.py to download to android phone")
