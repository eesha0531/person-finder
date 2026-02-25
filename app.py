# app.py
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from ddgs import DDGS
import requests
from bs4 import BeautifulSoup
import re
import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
CORS(app)

DESIGNATION_ALIASES = {
    "CEO": ["CEO", "Chief Executive Officer", "Chief Executive", "chief executive"],
    "CTO": ["CTO", "Chief Technology Officer"],
    "CFO": ["CFO", "Chief Financial Officer"],
    "Founder": ["Founder", "Co-Founder", "Founders", "Co-Founders"]
}

def generate_queries(company, designation):
    aliases = DESIGNATION_ALIASES.get(designation.upper(), [designation])
    queries = []
    clean_company = company.strip()
    
    for alias in aliases:
        queries.append(f"{clean_company} {alias} site:en.wikipedia.org")  # Wikipedia for big companies
        queries.append(f"{clean_company} {alias} site:linkedin.com")  # LinkedIn for smaller roles
        queries.append(f"{clean_company} {alias} OR \"{designation}\"")
        queries.append(f"{clean_company} leadership OR \"executive team\" OR \"{alias} name\"")
        queries.append(f"who is the {alias} of {clean_company}")
        queries.append(f"{clean_company} {alias} site:crunchbase.com")
        domain = clean_company.replace(' ', '').lower() + '.com'
        queries.append(f"{clean_company} {alias} site:{domain}")
    
    return queries[:12] 

def search_duckduckgo(query):
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=10))
        return results
    except Exception as e:
        print(f"DDGS search failed for '{query}': {e}")
        return []

def clean_company_name(company):
    company = company.lower().strip()
    suffixes = ['inc', 'inc.', 'corporation', 'corp', 'corp.', 'ltd', 'ltd.', 'llc', 'plc', 'holdings', 'group', 'international', 'platforms']
    for s in suffixes:
        company = re.sub(rf'\b{s}\b', '', company, flags=re.I)
    return company.strip()

def looks_like_name(text):
    text = text.strip().title()
    parts = text.split()
    if len(parts) < 2 or len(parts) > 4:
        return False
    
    forbidden = {
        'one', 'dollar', 'salary', 'as', 'the', 'and', 'of', 'chief', 'officer',
        'executive', 'president', 'director', 'chairman', 'founder', 'co', 'inc',
        'since', 'board', 'member', 'role', 'position', 'known', 'for'
    }
    if any(word.lower() in forbidden for word in parts):
        return False
    
    name_pattern = r'^[A-Z][a-zA-Z\'\-\.]+(?:\s+[A-Z][a-zA-Z\'\-\.]+)+$'
    if not re.match(name_pattern, text):
        return False
    
    return True

def extract_name_from_page(url, company, designation):
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36'
        }
        resp = requests.get(url, headers=headers, timeout=12)
        resp.raise_for_status()
        
        soup = BeautifulSoup(resp.text, 'html.parser')
        
        desig_lower = designation.lower()
        desig_vars = [desig_lower] + [v.lower() for v in DESIGNATION_ALIASES.get(designation.upper(), [])]
        comp_clean = clean_company_name(company)
        
        # --------------------------------------------------------------------
        # Priority 1: Wikipedia-style infobox (most reliable for public figures)
        # --------------------------------------------------------------------
        infobox = soup.find('table', {'class': 'infobox'})
        if infobox:
            # 1A: Caption (usually the person's full name on biography pages)
            caption = infobox.find('caption')
            if caption:
                name_text = caption.get_text(strip=True)
                name_text = re.sub(r'\[\d+\]|\s*\(.+?\)|\s*born.*|\s*died.*', '', name_text).strip()
                if looks_like_name(name_text):
                    print(f"WIN [Wikipedia caption]: {name_text} → {url}")
                    return name_text.title(), url

            rows = infobox.find_all('tr')
            # 1B: Key people row (very useful for CFO, CTO, etc. on company pages)
            for row in rows:
                th = row.find('th')
                if th and 'key people' in th.get_text(strip=True).lower():
                    td = row.find('td')
                    if td:
                        key_text = td.get_text(strip=True)
                        # Parse lines like "Mark Zuckerberg (CEO)"
                        lines = re.split(r'\n|;', key_text)
                        for line in lines:
                            match = re.search(r'([\w\.\-’\'’]+\s+[\w\.\-’\'’]+(?:\s+[\w\.\-’\'’]+)?)\s*\(\s*([\w\s]+)\s*\)', line.strip(), re.I)
                            if match:
                                name = match.group(1).strip().title()
                                role = match.group(2).strip().lower()
                                if role in desig_vars:
                                    if looks_like_name(name):
                                        print(f"WIN [Wikipedia key people]: {name} → {url}")
                                        return name, url
            
            # 1C: Founder(s) row (especially useful when designation is Founder/Co-Founder)
            if 'founder' in desig_lower:
                for row in rows:
                    th = row.find('th')
                    if th and 'founder' in th.get_text(strip=True).lower():
                        td = row.find('td')
                        if td:
                            txt = td.get_text(strip=True)
                            txt = re.sub(r'\[\d+\]|\(.*?\)', '', txt).strip()
                            name_match = re.search(r'([\w\.\-’\'’]+\s+[\w\.\-’\'’]+(?:\s+[\w\.\-’\'’]+)?)', txt)
                            if name_match:
                                candidate = name_match.group(1).strip().title()
                                if looks_like_name(candidate):
                                    print(f"WIN [Wikipedia founder row]: {candidate} → {url}")
                                    return candidate, url
            
            # 1D: Early rows fallback
            for row in rows[:8]:
                text = row.get_text(" ", strip=True)
                text = re.sub(r'\[\d+\]|\(.*?\)|born.*|died.*|since.*', '', text, flags=re.I)
                text = re.sub(r'\s+', ' ', text).strip()
                
                name_match = re.search(r'^([\w\.\-’\'’]+\s+[\w\.\-’\'’]+(?:\s+[\w\.\-’\'’]+)?)', text)
                if name_match:
                    candidate = name_match.group(1).strip().title()
                    if looks_like_name(candidate):
                        print(f"WIN [Wikipedia early row]: {candidate} → {url}")
                        return candidate, url

            # 1E: Title/Position row fallback
            for row in rows:
                th = row.find('th')
                if th and any(term in th.get_text(strip=True).lower() for term in ['title', 'position', 'office', 'occupation', desig_lower]):
                    td = row.find('td')
                    if td:
                        txt = td.get_text(strip=True)
                        txt = re.sub(r'\[\d+\]|\(.*?\)|since \d{4}|–present|born.*|co-founder.*', '', txt, flags=re.I)
                        txt = re.sub(r'\s+', ' ', txt).strip()
                        
                        name_match = re.search(r'([\w\.\-’\'’]+\s+[\w\.\-’\'’]+(?:\s+[\w\.\-’\'’]+)?)', txt)
                        if name_match:
                            candidate = name_match.group(1).strip().title()
                            if looks_like_name(candidate):
                                print(f"WIN [Wikipedia title row]: {candidate} → {url}")
                                return candidate, url
        
        # --------------------------------------------------------------------
        # Priority 2: LinkedIn profile page (very common for smaller companies)
        # --------------------------------------------------------------------
        if 'linkedin.com/in/' in url.lower() or 'linkedin.com/company/' in url.lower():
            # A. Title tag – LinkedIn often formats: "First Last - Title - Company | LinkedIn"
            title_tag = soup.find('title')
            if title_tag:
                title_text = title_tag.get_text(strip=True)
                # Common patterns
                patterns_li = [
                    r'^([\w\.\-’\'’]+\s+[\w\.\-’\'’]+(?:\s+[\w\.\-’\'’]+)?)\s*[-–—]\s*(?:CEO|Chief Executive Officer|Managing Director|Founder)',
                    r'^([\w\.\-’\'’]+\s+[\w\.\-’\'’]+(?:\s+[\w\.\-’\'’]+)?)\s*[|]\s*[\w\s]+(?:at|of)?\s*',
                ]
                for pat in patterns_li:
                    m = re.search(pat, title_text, re.I)
                    if m:
                        candidate = m.group(1).strip().title()
                        if looks_like_name(candidate):
                            print(f"WIN [LinkedIn title tag]: {candidate} → {url}")
                            return candidate, url
            
            # B. h1 (full name on profile pages)
            h1 = soup.find('h1', class_=['text-heading-xlarge', 'top-card-layout__title'])
            if h1:
                name = h1.get_text(strip=True).title()
                if looks_like_name(name):
                    print(f"WIN [LinkedIn h1]: {name} → {url}")
                    return name, url
        
        # --------------------------------------------------------------------
        # Priority 3: Page title fallback (works surprisingly well for many sites)
        # --------------------------------------------------------------------
        title_tag = soup.find('title')
        if title_tag:
            title_text = title_tag.get_text(strip=True)
            # Common executive title patterns in page <title>
            title_patterns = [
                rf'([\w\.\-’\'’]+\s+[\w\.\-’\'’]+(?:\s+[\w\.\-’\'’]+)?)\s*[-–—]\s*(?:{desig_lower}|CEO|CFO|CTO|Founder|Co-Founder)\s*(?:of|at|-)?\s*{re.escape(company)}',
                rf'([\w\.\-’\'’]+\s+[\w\.\-’\'’]+(?:\s+[\w\.\-’\'’]+)?)\s*[-–—]\s*[\w\s]+{desig_lower}',
                rf'([\w\.\-’\'’]+\s+[\w\.\-’\'’]+(?:\s+[\w\.\-’\'’]+)?)\s*[-–—]\s*{re.escape(company)}',
            ]
            for pat in title_patterns:
                m = re.search(pat, title_text, re.I)
                if m:
                    candidate = m.group(1).strip().title()
                    if looks_like_name(candidate):
                        print(f"WIN [Page title]: {candidate} → {url}")
                        return candidate, url
        
        # --------------------------------------------------------------------
        # Priority 4: Lead paragraph / first <p> (last resort)
        # --------------------------------------------------------------------
        mw_content = soup.find('div', {'class': 'mw-parser-output'}) or soup.find('article') or soup.body
        if mw_content:
            lead = mw_content.find('p')
            if lead:
                lead_text = lead.get_text(strip=True).lower()
                lead_text = re.sub(r'\s+', ' ', lead_text)
                
                patterns = [
                    rf'([\w\.\-’\'’]+\s+[\w\.\-’\'’]+(?:\s+[\w\.\-’\'’]+)?)\s+(?:is|serves as|currently|the)?\s*(?:the|current)?\s*({"|".join(map(re.escape, desig_vars))})\s*(?:of|at|for|and)?\s*{re.escape(comp_clean)}',
                    rf'(?:the|current)?\s*({"|".join(map(re.escape, desig_vars))})\s*(?:of|at|for)\s*{re.escape(comp_clean)}\s*[:\-–•]\s*([\w\.\-’\'’]+\s+[\w\.\-’\'’]+(?:\s+[\w\.\-’\'’]+)?)',
                    rf'([\w\.\-’\'’]+\s+[\w\.\-’\'’]+(?:\s+[\w\.\-’\'’]+)?),\s*({"|".join(map(re.escape, desig_vars))})\s*(?:of|at)\s*{re.escape(comp_clean)}',
                ]
                
                for pattern in patterns:
                    match = re.search(pattern, lead_text, re.IGNORECASE | re.DOTALL)
                    if match:
                        name = (match.group(1) or match.group(2) or '').strip().title()
                        if looks_like_name(name):
                            print(f"WIN [Lead paragraph]: {name} → {url}")
                            return name, url
        
        print(f"NO GOOD NAME from {url}")
        return None, None
    
    except requests.exceptions.RequestException as e:
        print(f"Request failed for {url}: {e}")
        return None, None
    except Exception as e:
        print(f"Unexpected error on {url}: {e}")
        return None, None

def find_person(company, designation):
    queries = generate_queries(company, designation)
    seen_urls = set()
    
    for query in queries:
        results = search_duckduckgo(query)
        for res in results:
            url = res.get('href', '')
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            
            name, source = extract_name_from_page(url, company, designation)
            if name:
                confidence = 95 if 'wikipedia.org' in url.lower() else 80
                parts = name.split()
                first = parts[0]
                last = " ".join(parts[1:]) if len(parts) > 1 else ""
                
                return {
                    "first_name": first,
                    "last_name": last,
                    "current_title": designation.upper(),
                    "source_url": source,
                    "confidence_score": confidence
                }
    
    return {
        "first_name": None,
        "last_name": None,
        "current_title": designation.upper(),
        "source_url": None,
        "confidence_score": 0
    }

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/static/<path:filename>')
def static_files(filename):
    return send_from_directory('static', filename)

@app.route('/search', methods=['POST'])
def search():
    data = request.get_json()
    company = data.get('company', '').strip()
    designation = data.get('designation', '').strip()
    
    if not company or not designation:
        return jsonify({"error": "Company and designation are required"}), 400
    
    result = find_person(company, designation)
    return jsonify(result)

if __name__ == '__main__':
    app.run(debug=True, port=5000)