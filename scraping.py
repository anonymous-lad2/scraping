import requests
from bs4 import BeautifulSoup
import json

def scrape_ad_details(url):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=15)
        soup = BeautifulSoup(response.text, 'html.parser')
    except Exception as e:
        return {"error": f"Failed: {e}"}

    data = {
        "brand_info": "N/A",
        "title": "N/A",
        "agency": "N/A",
        "media_assets": [],
        "description": "",
        "credits": "",
        "categories": []
    }

    # 1. Header Information
    header = soup.select_one('div[id^="campaign_header_"]')
    if header:
        data['brand_info'] = header.select_one('.mt-2 p').get_text(strip=True) if header.select_one('.mt-2 p') else "N/A"
        data['title'] = header.find('h1').get_text(strip=True) if header.find('h1') else "N/A"
        agency_p = header.select_one('p.mt-4')
        data['agency'] = agency_p.get_text(strip=True).replace('Agency:', '').strip() if agency_p else "N/A"

    # 2. Identify Boundary Anchors
    desc_label = soup.find('p', string=lambda t: t and 'Description' in t)
    credits_label = soup.find('p', string=lambda t: t and 'Credits' in t)
    cats_label = soup.find('p', string=lambda t: t and 'Categories' in t)

    # 3. Media: Everything from Header until Description Label
    if header and desc_label:
        curr = header.find_next()
        while curr and curr != desc_label:
            # Check for images/videos in this element
            if curr.name == 'img' and "image.adsoftheworld.com" in curr.get('src', ''):
                data['media_assets'].append(curr.get('src'))
            elif curr.name == 'video':
                src = curr.get('src') or (curr.find('source').get('src') if curr.find('source') else None)
                if src: data['media_assets'].append(src)
            elif curr.name == 'iframe' and any(x in curr.get('src', '') for x in ['youtube', 'vimeo']):
                data['media_assets'].append(curr.get('src'))
            curr = curr.find_next()

    # 4. Description: Everything between Description Label and Credits Label
    if desc_label:
        curr = desc_label.find_next()
        desc_parts = []
        # Loop until we hit the Credits label
        while curr and curr != credits_label and curr != cats_label:
            # Only grab direct text containers to avoid duplicate nesting
            if curr.name in ['p', 'div'] and curr.get_text(strip=True):
                # Ensure we aren't re-adding text from a parent we already processed
                text = curr.get_text(separator="\n", strip=True)
                if text not in desc_parts:
                    desc_parts.append(text)
            curr = curr.find_next()
        data['description'] = "\n\n".join(desc_parts)

    # 5. Credits: Everything between Credits Label and Categories Label
    if credits_label:
        curr = credits_label.find_next()
        credit_parts = []
        while curr and curr != cats_label:
            if curr.name in ['p', 'div'] and curr.get_text(strip=True):
                text = curr.get_text(separator="\n", strip=True)
                if text not in credit_parts:
                    credit_parts.append(text)
            curr = curr.find_next()
        data['credits'] = "\n".join(credit_parts)

    # 6. Categories: Clean links inside the category container
    if cats_label:
        cat_container = cats_label.find_parent('div')
        if cat_container:
            data['categories'] = [a.get_text(strip=True) for a in cat_container.find_all('a') if a.get_text(strip=True)]

    # Final cleanup
    data['media_assets'] = list(dict.fromkeys(data['media_assets']))
    return data

# Test Run
url = "https://www.adsoftheworld.com/campaigns/the-press-concert"
print(json.dumps(scrape_ad_details(url), indent=4, ensure_ascii=False))