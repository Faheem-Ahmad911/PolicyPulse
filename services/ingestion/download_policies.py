"""
Script to download candidate policy documents from UBL Insurers.
Target URL: https://ublinsurers.com/media/policy-wordings
"""
import os
import requests
from urllib.parse import urljoin
from bs4 import BeautifulSoup

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "raw_policies")
BASE_URL = "https://ublinsurers.com/media/policy-wordings"

def download_policies():
    os.makedirs(DATA_DIR, exist_ok=True)
    print(f"[*] Checking {BASE_URL} for policy PDFs...")
    
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    try:
        resp = requests.get(BASE_URL, headers=headers, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        
        pdf_links = []
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.lower().endswith(".pdf"):
                full_url = urljoin(BASE_URL, href)
                pdf_links.append((a.get_text(strip=True) or os.path.basename(href), full_url))
                
        print(f"[+] Found {len(pdf_links)} policy PDFs.")
        for name, url in pdf_links:
            filename = os.path.basename(url.split("?")[0])
            filepath = os.path.join(DATA_DIR, filename)
            if not os.path.exists(filepath):
                print(f"[*] Downloading {filename} from {url}...")
                pdf_data = requests.get(url, headers=headers, timeout=30).content
                with open(filepath, "wb") as f:
                    f.write(pdf_data)
                print(f"[✓] Saved {filename}")
            else:
                print(f"[✓] {filename} already exists.")
    except Exception as e:
        print(f"[!] Note: Automatic download encountered: {e}")
        print(f"[*] If network is restricted in your environment, place your UBL policy PDFs directly into: {DATA_DIR}")

if __name__ == "__main__":
    download_policies()
