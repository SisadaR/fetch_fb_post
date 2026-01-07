import requests
import os
import json
import time
from datetime import datetime, timedelta

# Replace these with your actual values
ACCESS_TOKEN = 'PAGE_TOKEN_HERE'
PAGE_ID = 'PAGE_ID'
BASE_URL = 'https://graph.facebook.com/v22.0/'

# Full date range to fetch
START_DATE = datetime(2016, 1, 1)
END_DATE = datetime(2025, 12, 31)

def create_directories(post_date):
    year = post_date.year
    month = post_date.month
    dir_path = os.path.join('posts', str(year), f"{month:02d}")
    os.makedirs(dir_path, exist_ok=True)
    return dir_path

def fetch_posts(from_date, to_date):
    params = {
        'access_token': ACCESS_TOKEN,
        'since': int(from_date.timestamp()),
        'until': int(to_date.timestamp()),
        'limit': 100,
        'fields': 'id,message,created_time,permalink_url,full_picture,story,attachments{media_type,media,target,type,url,description,title,subattachments}'
    }

    url = f'{BASE_URL}{PAGE_ID}/posts'
    response = requests.get(url, params=params)

    if response.status_code != 200:
        print(f"[ERROR] {response.status_code}: {response.text}")
        return []

    return response.json().get('data', [])

def categorize_post(post):
    post_type = 'text-only'
    media_info = {}

    if 'attachments' in post:
        for attachment in post['attachments']['data']:
            a_type = attachment.get('media_type')

            # Album or multiple photos
            if a_type in ['album', 'photo',] and 'subattachments' in attachment:
                post_type = 'multi-image'
                media_info['images'] = []
                for sub in attachment['subattachments']['data']:
                    media = sub.get('media', {})
                    media_info['images'].append({
                        'image_url': media.get('image', {}).get('src'),
                        'description': sub.get('description', '')
                    })

            # Single photo
            elif a_type in ['photo']:
                post_type = 'image'
                media_info['images'] = [{
                    'image_url': attachment['media']['image']['src'],
                    'description': attachment.get('description', '')
                }]

            elif a_type == 'video':
                post_type = 'video'
                media_info = {
                    'video_url': attachment['media'].get('source'),
                    'video_thumbnail': post.get('full_picture', '')
                }

            elif a_type in ['link', 'share']:
                post_type = 'link'
                media_info = {
                    'link_url': attachment.get('url'),
                    'link_title': attachment.get('title', ''),
                    'link_description': attachment.get('description', '')
                }
            else:
                post_type = 'unknown_media_type'


    # Fallback image info if no attachments but there's a full_picture
    if 'full_picture' in post and 'images' not in media_info:
        media_info['full_picture'] = post['full_picture']

    return post_type, media_info

def save_post(post, post_type, media_info):
    try:
        created_time = datetime.strptime(post['created_time'], '%Y-%m-%dT%H:%M:%S+0000')
    except Exception:
        print(f"[WARNING] Failed to parse time: {post.get('created_time')}")
        returnzz

    folder_path = create_directories(created_time)
    filename = f"{created_time.strftime('%Y-%m-%d %H-%M')}.json"
    if(post_type == 'unknown_media_type'):
        filename = f"{created_time.strftime('%Y-%m-%d %H:%M_unknown_media_type')}.json"

    filepath = os.path.join(folder_path, filename)

    post_data = {
        'id': post['id'],
        'message': post.get('message', ''),
        'created_time': created_time.isoformat(),
        'permalink_url': post.get('permalink_url', ''),
        'type': post_type,
        'media_info': media_info,
        'original_fb_content': post
    }

    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(post_data, f, ensure_ascii=False, indent=4)

    print(f"✅ Saved: {filename}")

def main():
    current_start = START_DATE
    while current_start < END_DATE:
        current_end = min(current_start + timedelta(days=7), END_DATE)
        print(f"\n📆 Fetching from {current_start.date()} to {current_end.date()}")

        posts = fetch_posts(current_start, current_end)

        for post in posts:
            post_type, media_info = categorize_post(post)
            save_post(post, post_type, media_info)

        current_start = current_end
        print("⏳ Waiting 3 seconds before next chunk...\n")
        time.sleep(3)

if __name__ == "__main__":
    main()
