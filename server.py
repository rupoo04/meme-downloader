from flask import Flask, send_file, render_template_string
import os
import json
import zipfile
import tempfile

BASE_DIR = os.path.abspath("memes")
# Updated path to match download.py
IMAGE_DIR = os.path.join(BASE_DIR, "images") 
VIDEO_DIR = os.path.join(BASE_DIR, "videos")
META_DIR = os.path.join(BASE_DIR, "meta")

app = Flask(__name__)

HTML = """
<!doctype html>
<title>Meme Drop</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  background: #121212;
  color: #e0e0e0;
  padding: 20px;
  max_width: 600px;
  margin: 0 auto;
}
h1 { color: #fff; }
.btn {
  display: block;
  padding: 16px;
  margin: 12px 0;
  background: #2d2d2d;
  color: #fff;
  text-decoration: none;
  border-radius: 12px;
  font-weight: bold;
  transition: background 0.2s;
  border: 1px solid #333;
}
.btn:hover { background: #3d3d3d; }
.stats {
    color: #888;
    font-size: 0.9em;
    margin-bottom: 20px;
}
.tag {
    display: inline-block;
    background: #000;
    padding: 2px 8px;
    border-radius: 4px;
    font-size: 0.8em;
    color: #4CAF50;
    float: right;
}
</style>

<h1>📦 Meme Downlaoder Server</h1>
<p class="stats">{{ total_files }} items ready ({{ vid_count }} videos)</p>

<a href="/download/all" class="btn">⬇️ Download EVERYTHING</a>

<h2>By subreddit</h2>
{% for sub, count in subs.items() %}
  <a href="/download/{{ sub }}" class="btn">
    ⬇️ r/{{ sub }}
    <span class="tag">{{ count }}</span>
  </a>
{% endfor %}
"""

def get_subreddit_map():
    """
    Reads JSON files from META_DIR and returns a dict:
    { 'subreddit_name': ['id1', 'id2', ...] }
    """
    subs = {}
    if not os.path.exists(META_DIR):
        return subs
        
    for fname in os.listdir(META_DIR):
        if not fname.endswith(".json"):
            continue
        try:
            with open(os.path.join(META_DIR, fname)) as f:
                meta = json.load(f)
                subs.setdefault(meta["subreddit"], []).append(meta["id"])
        except:
            pass
    return subs

def make_zip(ids):
    """
    Creates a zip file containing images OR videos for the given IDs.
    """
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".zip")
    with zipfile.ZipFile(tmp.name, "w", zipfile.ZIP_DEFLATED) as z:
        for pid in ids:
            # Check for Image
            img_path = os.path.join(IMAGE_DIR, f"{pid}.jpg")
            if os.path.exists(img_path):
                z.write(img_path, arcname=f"{pid}.jpg")
            
            # Check for Video
            vid_path = os.path.join(VIDEO_DIR, f"{pid}.mp4")
            if os.path.exists(vid_path):
                z.write(vid_path, arcname=f"{pid}.mp4")
                
    return tmp.name

@app.route("/")
def index():
    subs_map = get_subreddit_map()
    
    # Calculate stats
    total_files = 0
    vid_count = 0
    
    # Simple count check based on file existence
    all_ids = [pid for ids in subs_map.values() for pid in ids]
    for pid in all_ids:
        if os.path.exists(os.path.join(VIDEO_DIR, f"{pid}.mp4")):
            vid_count += 1
        if os.path.exists(os.path.join(IMAGE_DIR, f"{pid}.jpg")):
            total_files += 1
            
    # Add videos to total count (files could be both, but usually exclusive)
    total_files += vid_count 

    # Prepare list for template
    # Convert map to dict with counts: {'funny': 12, ...}
    subs_display = {k: len(v) for k, v in subs_map.items()}
    
    return render_template_string(
        HTML,
        subs=subs_display,
        total_files=total_files,
        vid_count=vid_count
    )

@app.route("/download/all")
def download_all():
    subs = get_subreddit_map()
    all_ids = [pid for ids in subs.values() for pid in ids]
    zip_path = make_zip(all_ids)
    return send_file(zip_path, as_attachment=True, download_name="memes_all.zip")

@app.route("/download/<subreddit>")
def download_subreddit(subreddit):
    subs = get_subreddit_map()
    if subreddit not in subs:
        return "Not found", 404

    zip_path = make_zip(subs[subreddit])
    return send_file(
        zip_path,
        as_attachment=True,
        download_name=f"memes_{subreddit}.zip"
    )

if __name__ == "__main__":
    # Ensure directories exist so server doesn't crash on start
    for d in [IMAGE_DIR, VIDEO_DIR, META_DIR]:
        os.makedirs(d, exist_ok=True)
        
    print(f"Serving memes from: {BASE_DIR}")
    print("Go to http://<your-ip>:5000 on your phone")
    app.run(host="0.0.0.0", port=5000)
