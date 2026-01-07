import os
import json
import re
import requests
import time
from datetime import datetime
from urllib.parse import urlparse, parse_qs, unquote

# Configuration
SOURCE_DIR = "./posts" 
OUTPUT_BASE = "Output"
POSTS_BEFORE_DELAY = 10  
DELAY_SECONDS = 3        

def sanitize_filename(text, length=40):
    clean = re.sub(r'#[^\s#]+', '', text)
    clean = re.sub(r'[\\/*?:"<>|]', "", clean)
    clean = " ".join(clean.split())
    return clean[:length].strip()

def extract_tags_and_clean_title(title_text, descriptions, raw_message):
    found_tags = {"archived"} 
    frog_patterns = ["กบโอเค", "กบชอบ", "กบเผา", "กบไม่เล่น", "กบโปรด", "กบเฉย"]
    
    scan_text = raw_message + " "
    for d in descriptions:
        if d: scan_text += d + " "

    hashtags = re.findall(r'#([^\s#]+)', scan_text)
    for h in hashtags:
        clean_h = h.strip('.,!?;:')
        if clean_h: found_tags.add(clean_h.lower())

    for frog in frog_patterns:
        if f"[{frog}]" in scan_text: found_tags.add(frog)

    cleaned_title = re.sub(r'#[^\s#]+', '', title_text).strip()
    cleaned_title = " ".join(cleaned_title.split())
    return cleaned_title, sorted(list(found_tags))

def extract_original_url(expired_url):
    try:
        parsed_url = urlparse(expired_url)
        params = parse_qs(parsed_url.query)
        if 'url' in params:
            return unquote(params['url'][0])
    except: return None
    return None

def download_image(url, folder_path):
    if not url: return None
    
    # Try to extract the real filename from nested URL first
    real_url = extract_original_url(url) or url
    filename = real_url.split('/')[-1].split('?')[0]
    
    if not filename or len(filename) < 5:
        filename = f"img_{hash(url)}.jpg"
    if not filename.lower().endswith(('.jpg', '.png', '.jpeg', '.webp')):
        filename += ".jpg"
    
    target_path = os.path.join(folder_path, filename)
    if os.path.exists(target_path): return filename

    try:
        response = requests.get(url, stream=True, timeout=5)
        if response.status_code == 200:
            with open(target_path, 'wb') as f:
                for chunk in response.iter_content(1024): f.write(chunk)
            return filename
    except: pass

    if real_url != url:
        try:
            response = requests.get(real_url, stream=True, timeout=5)
            if response.status_code == 200:
                with open(target_path, 'wb') as f:
                    for chunk in response.iter_content(1024): f.write(chunk)
                return filename
        except: pass
    return None

def process_file(file_path):
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except: return False

    # 1. Image Priority Logic
    # Check media_info first, then fallback to original_fb_content
    media_info = data.get("media_info", {})
    main_pic_url = media_info.get("full_picture")
    
    content = data.get("original_fb_content", {})
    if not content: return False
    
    if not main_pic_url:
        main_pic_url = content.get("full_picture")

    # 2. Date/Path Setup
    dt = datetime.strptime(content.get("created_time", "")[:19], "%Y-%m-%dT%H:%M:%S")
    year, month, day = dt.strftime("%Y"), dt.strftime("%m"), dt.strftime("%d")
    hour_min = dt.strftime("%H-%M")

    target_dir = os.path.join(OUTPUT_BASE, year, month, day)
    img_dir = os.path.join(target_dir, "images")
    os.makedirs(img_dir, exist_ok=True)

    # 3. Content Logic
    raw_message = content.get("message", "")
    clean_msg_for_file = sanitize_filename(raw_message, 45)
    new_filename = f"{year}-{month}-{day} {hour_min}_{clean_msg_for_file}.md"

    body_parts, descriptions = [], []
    
    # Download Main Hero Image
    hero_image_name = download_image(main_pic_url, img_dir)

    # Handle Attachments
    attachments = content.get("attachments", {}).get("data", [])
    for att in attachments:
        sub_items = att.get("subattachments", {}).get("data", [att])
        for item in sub_items:
            desc = item.get("description")
            if desc: 
                body_parts.append(desc)
                descriptions.append(desc)
            
            img_url = item.get("media", {}).get("image", {}).get("src")
            if img_url:
                img_name = download_image(img_url, img_dir)
                # DEDUP LOGIC: Only append to body if it's NOT the hero image
                if img_name and img_name != hero_image_name:
                    body_parts.append(f"![](./images/{img_name})")
            elif item.get("url") and item.get("type") != "photo":
                body_parts.append(f"Link: {item.get('url')}")

    # 4. Frontmatter
    raw_title_line = raw_message.split('\n')[0] if raw_message else "Archived Post"
    clean_title, tags = extract_tags_and_clean_title(raw_title_line, descriptions, raw_message)
    
    image_field = f"image: ./images/{hero_image_name}\n" if hero_image_name else ""
    yaml_tags = "\n".join([f"  - {t}" for t in tags])

    markdown_content = f"""---
title: "{clean_title.replace('"', "'")}"
published: {year}-{day}-{month}
description: ""
{image_field}tags:
{yaml_tags}
category: archived
draft: false
---

{raw_message}

{"\n\n".join(body_parts)}
"""
    with open(os.path.join(target_dir, new_filename), "w", encoding="utf-8") as f:
        f.write(markdown_content)
    return True

def main():
    post_counter = 0
    for root, dirs, files in os.walk(SOURCE_DIR):
        if OUTPUT_BASE in root: continue
        for file in files:
            if file.endswith(".json"):
                if process_file(os.path.join(root, file)):
                    post_counter += 1
                    print(f"[{post_counter}] Processed: {file}")
                    if post_counter % POSTS_BEFORE_DELAY == 0:
                        print(f"--- Sleeping {DELAY_SECONDS}s ---")
                        time.sleep(DELAY_SECONDS)

if __name__ == "__main__":
    main()