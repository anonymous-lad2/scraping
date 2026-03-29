import requests
from bs4 import BeautifulSoup
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
import xml.etree.ElementTree as ET
from tqdm import tqdm


def scrape_ad_details(url):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=15)
        soup = BeautifulSoup(response.text, 'html.parser')
        
        data = {}

        # 1. Title & Header Info
        header = soup.select_one('div[id^="campaign_header_"]')
        if header:
            # Brand Info: First <p> inside the header's .mt-2 div
            brand_elem = header.select_one('.mt-2 p')
            data['brand_info'] = brand_elem.get_text(strip=True) if brand_elem else "N/A"
            
            # Title: The <h1> inside the header
            title_elem = header.find('h1')
            data['title'] = title_elem.get_text(strip=True) if title_elem else "N/A"
            
            # Agency: The <p> with class mt-4 inside the header
            agency_elem = header.select_one('p.mt-4')
            if agency_elem:
                # We strip "Agency:" prefix if it exists to get just the name (e.g., "LePub")
                agency_text = agency_elem.get_text(strip=True).replace('Agency:', '').strip()
                data['agency'] = agency_text
            else:
                data['agency'] = "N/A"

        desc_label = soup.find('p', string=lambda t: t and 'Description' in t)
        if desc_label:
            # This finds ALL subsequent div siblings as a list
            all_div_siblings = desc_label.find_next_siblings('div')
            
            if all_div_siblings:
                # Explicitly take only the first one [0]
                first_div = all_div_siblings[0]
                data['description'] = first_div.get_text(separator="\n", strip=True)

            all_p_siblings = desc_label.find_next_siblings('p')
            if all_p_siblings:
                first_p = all_p_siblings[0] 
                data['second_description'] = first_p.get_text(separator="\n", strip=True)

        # 3. Credits (The div right after the 'Credits' label)
        # We find the <p> that contains the text 'Credits'
        credits_label = soup.find('p', string=lambda t: t and 'Credits' in t)
        if credits_label:
            # The next sibling is the <div> class="mb-4" containing the actual credits
            credits_div = credits_label.find_next_sibling('div')
            if credits_div:
                # Using separator="\n" to keep each credit on a new line
                data['credits'] = credits_div.get_text(separator="\n", strip=True)
            else:
                data['credits'] = "N/A"

        # 4. Categories (Clean names only)
        # Targeting the specific ID from your screenshot
        categories = []
        cat_container = soup.find('div', class_='categories')
        if cat_container:
            # We find all <a> tags which contain the category names
            for link in cat_container.find_all('a'):
                # This ignores the SVG and gets only the text like "Doritos" or "Brazil"
                name = link.get_text(strip=True)
                if name:
                    categories.append(name)
        data['categories'] = categories

        # 5. Media Assets (Iframe videos)
        media = []
        
        # We find all media tags that appear visually before the description label
        for tag in soup.find_all(['img', 'iframe', 'video', 'source']):
            # Safety check: Is this tag physically above the description?
            if desc_label and tag.sourceline and desc_label.sourceline:
                if tag.sourceline > desc_label.sourceline:
                    continue
            
            src = tag.get('src') or tag.get('data-src')
            if src and ("image.adsoftheworld.com" in src or any(x in src for x in ["youtube", "vimeo", ".mp4"])):
                media.append(src)

        # Clean up and keep order
        data['media_assets'] = list(dict.fromkeys(media))

        data['url'] = url
        data['status'] = 'success'

        return data
    
    except Exception as e:
        return {"url": url, "error": str(e), "status": "failed"}
    

# --- 2. Extract Campaigns from Sitemap ---
def get_campaign_urls(xml_file):
    print(f"Parsing {xml_file}...")
    tree = ET.parse(xml_file)
    root = tree.getroot()
    # XML Sitemaps usually have this namespace
    namespace = {'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
    
    urls = []
    for url_tag in root.findall('ns:url', namespace):
        loc = url_tag.find('ns:loc', namespace).text
        if "/campaigns/" in loc:
            urls.append(loc)
    
    print(f"Found {len(urls)} campaign links.")
    return urls


def run_automation(xml_path, limit=20):
    all_urls = get_campaign_urls(xml_path)
    print(len(all_urls))
    test_urls = all_urls[:limit]
    
    # We use JSONL (JSON Lines) for the main data so it's resumable/safe
    # We use JSON for the status tracker
    status_list = []

    print(f"Processing top {limit} links...")
    
    # max_workers=10 is safe for home internet; don't go too high or you'll get IP-banned
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {executor.submit(scrape_ad_details, url): url for url in test_urls}
        
        # Added a progress bar for visual feedback
        with open('scraped_content.jsonl', 'w', encoding='utf-8') as content_file:
            for future in tqdm(as_completed(futures), total=len(test_urls)):
                result = future.result()
                
                # Update status tracker
                status_list.append({
                    "url": result['url'],
                    "status": result.get('status', 'failed'),
                    "error": result.get('error', None)
                })
                
                # Save data line-by-line immediately
                if result.get('status') == "success":
                    content_file.write(json.dumps(result, ensure_ascii=False) + "\n")

    # Save the status file separately
    with open('scrape_status.json', 'w', encoding='utf-8') as f:
        json.dump(status_list, f, indent=4)

    print("\nBatch Complete!")

# --- Start ---
# Change 'sitemap1.xml' if the filename is different in your VS Code
run_automation('sitemap1.xml', limit=1000)




# Test Execution
# url = "https://www.adsoftheworld.com/campaigns/the-triangle-theory"
# url = "https://www.adsoftheworld.com/campaigns/tocayos"
# url = "https://www.adsoftheworld.com/campaigns/sporthood-2-0"
# url = "https://www.adsoftheworld.com/campaigns/the-press-concert"

# result = scrape_ad_details(url)
# print(json.dumps(result, indent=4)) 
# print(json.dumps(result, indent=4, ensure_ascii=False))