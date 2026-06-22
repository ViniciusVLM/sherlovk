import re
import requests
import urllib.parse
from PIL import Image
import io
import imagehash
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("sherlovk.analyzer")

# Tracker detection regexes
TRACKER_REGEXES = {
    "Google Analytics (UA)": r"\bUA-\d+-\d+\b",
    "Google Analytics 4 (GA4)": r"\bG-[A-Z0-9]{5,15}\b",
    "Google Tag Manager (GTM)": r"\bGTM-[A-Z0-9]{5,15}\b",
    "Google AdSense": r"\bpub-\d+\b",
    "Facebook Pixel": r"fbq\('init',\s*'(\d+)'\)",
    "Hotjar ID": r"hjid:\s*(\d+)|hotjar-(\d+)\.js"
}

def download_image(url):
    """Download an image from a URL and return a PIL Image object."""
    if not url:
        return None
    try:
        # Some CDNs or platforms might block generic user agents
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        res = requests.get(url, headers=headers, timeout=10)
        if res.status_code == 200:
            return Image.open(io.BytesIO(res.content))
    except Exception as e:
        logger.debug(f"Failed to download image from {url}: {e}")
    return None

def compute_image_similarity(img1_url, img2_url):
    """
    Download two images, calculate their perceptual hashes,
    and return the similarity percentage and their hashes.
    """
    if not img1_url or not img2_url:
        return 0.0, None, None
    
    img1 = download_image(img1_url)
    img2 = download_image(img2_url)
    
    if not img1 or not img2:
        return 0.0, None, None
        
    try:
        # We use three hashing methods to get a robust match:
        # aHash (Average), pHash (Perceptual), dHash (Difference)
        hash1_a = imagehash.average_hash(img1)
        hash2_a = imagehash.average_hash(img2)
        
        hash1_p = imagehash.phash(img1)
        hash2_p = imagehash.phash(img2)
        
        hash1_d = imagehash.dhash(img1)
        hash2_d = imagehash.dhash(img2)
        
        # Distance calculation (Hamming distance)
        dist_a = hash1_a - hash2_a
        dist_p = hash1_p - hash2_p
        dist_d = hash1_d - hash2_d
        
        # Max distance for standard 8x8 hash is 64
        sim_a = (64 - dist_a) / 64.0
        sim_p = (64 - dist_p) / 64.0
        sim_d = (64 - dist_d) / 64.0
        
        # Overall similarity is average of the three
        overall_similarity = (sim_a + sim_p + sim_d) / 3.0 * 100
        
        return overall_similarity, str(hash1_p), str(hash2_p)
    except Exception as e:
        logger.error(f"Error computing image similarity: {e}")
        return 0.0, None, None

def generate_reverse_image_search_links(image_url):
    """Generate search URLs for major reverse image search engines."""
    if not image_url:
        return {}
    
    quoted = urllib.parse.quote_plus(image_url)
    return {
        "Google Lens": f"https://lens.google.com/uploadbyurl?url={quoted}",
        "TinEye": f"https://tineye.com/search?url={quoted}",
        "Yandex": f"https://yandex.com/images/search?rpt=imageview&url={quoted}"
    }

def extract_emojis(text):
    """Extract all emojis from text."""
    # Simple regex range for standard emoji blocks
    emoji_pattern = re.compile(
        "["
        "\U0001f600-\U0001f64f" # emoticons
        "\U0001f300-\U0001f5ff" # symbols & pictographs
        "\U0001f680-\U0001f6ff" # transport & map symbols
        "\U0001f1e0-\U0001f1ff" # flags
        "\u2700-\u27bf"         # dingbats
        "\u2600-\u26ff"         # miscellaneous symbols
        "]", 
        flags=re.UNICODE
    )
    return set(emoji_pattern.findall(text))

def compare_bios(bio1, bio2):
    """
    Compare two biography texts using stylometry and string comparison.
    Returns a breakdown of similarities.
    """
    results = {
        "text1_len": len(bio1),
        "text2_len": len(bio2),
        "jaccard_word_similarity": 0.0,
        "ngram_similarity": 0.0,
        "emoji_match": False,
        "punctuation_similarity": 100.0,
        "overall_similarity": 0.0
    }
    
    if not bio1 or not bio2:
        return results # If one or both are empty, we cannot compare them
        
    # Lowercase clean strings
    clean1 = bio1.lower().strip()
    clean2 = bio2.lower().strip()
    
    # 1. Jaccard Word Similarity
    words1 = set(re.findall(r"\b\w+\b", clean1))
    words2 = set(re.findall(r"\b\w+\b", clean2))
    
    if words1 or words2:
        jaccard = len(words1.intersection(words2)) / len(words1.union(words2))
        results["jaccard_word_similarity"] = jaccard * 100
        
    # 2. Character 3-grams Jaccard
    ngrams1 = set([clean1[i:i+3] for i in range(len(clean1)-2)])
    ngrams2 = set([clean2[i:i+3] for i in range(len(clean2)-2)])
    
    if ngrams1 or ngrams2:
        ngram_sim = len(ngrams1.intersection(ngrams2)) / len(ngrams1.union(ngrams2))
        results["ngram_similarity"] = ngram_sim * 100
        
    # 3. Emoji Analysis
    emojis1 = extract_emojis(bio1)
    emojis2 = extract_emojis(bio2)
    results["emojis_profile1"] = list(emojis1)
    results["emojis_profile2"] = list(emojis2)
    
    if emojis1 and emojis2:
        emoji_intersection = emojis1.intersection(emojis2)
        if emoji_intersection:
            results["emoji_match"] = True
            results["emoji_similarity"] = (len(emoji_intersection) / len(emojis1.union(emojis2))) * 100
        else:
            results["emoji_similarity"] = 0.0
    elif not emojis1 and not emojis2:
        # Both have no emojis (neutral)
        results["emoji_similarity"] = 100.0
    else:
        results["emoji_similarity"] = 0.0

    # 4. Punctuation Profile
    puncts = r"[!?,.:;_\-|/()\"']"
    p1 = re.findall(puncts, bio1)
    p2 = re.findall(puncts, bio2)
    
    p1_counts = {c: p1.count(c) for c in set(p1)}
    p2_counts = {c: p2.count(c) for c in set(p2)}
    
    all_puncts = set(p1_counts.keys()).union(set(p2_counts.keys()))
    if all_puncts:
        diff_sum = 0
        total_p = 0
        for p in all_puncts:
            c1 = p1_counts.get(p, 0)
            c2 = p2_counts.get(p, 0)
            diff_sum += abs(c1 - c2)
            total_p += max(c1, c2)
        results["punctuation_similarity"] = (1 - (diff_sum / total_p)) * 100
    else:
        results["punctuation_similarity"] = 100.0 # Both have no punctuation

    # Overall similarity is a weighted average
    # We weight character n-grams and punctuation highly for short text
    weights = {
        "jaccard": 0.25,
        "ngram": 0.45,
        "punctuation": 0.20,
        "emoji": 0.10
    }
    
    overall = (
        results["jaccard_word_similarity"] * weights["jaccard"] +
        results["ngram_similarity"] * weights["ngram"] +
        results["punctuation_similarity"] * weights["punctuation"] +
        results["emoji_similarity"] * weights["emoji"]
    )
    
    results["overall_similarity"] = overall
    return results

def extract_trackers(html_content):
    """Scan HTML source code for tracking and analytics IDs."""
    found = {}
    if not html_content:
        return found
        
    for tracker_name, regex in TRACKER_REGEXES.items():
        matches = re.findall(regex, html_content)
        if matches:
            # Flatten lists if sub-groups matched
            cleaned = []
            for match in matches:
                if isinstance(match, tuple):
                    cleaned.extend([m for m in match if m])
                else:
                    cleaned.append(match)
            if cleaned:
                found[tracker_name] = sorted(list(set(cleaned)))
                
    return found

def inspect_url(url):
    """
    Fetch a website, resolve redirects, and extract metadata and tracking IDs.
    """
    info = {
        "requested_url": url,
        "final_url": url,
        "title": "",
        "trackers": {},
        "status_code": 0,
        "error": None
    }
    
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        res = requests.get(url, headers=headers, timeout=12, allow_redirects=True)
        info["status_code"] = res.status_code
        info["final_url"] = res.url
        
        if res.status_code == 200:
            html = res.text
            # Parse page title
            title_match = re.search(r"<title>(.*?)</title>", html, re.IGNORECASE)
            if title_match:
                info["title"] = title_match.group(1).strip()
            
            # Extract trackers
            info["trackers"] = extract_trackers(html)
            
    except Exception as e:
        info["error"] = str(e)
        logger.debug(f"Failed to inspect URL {url}: {e}")
        
    return info

def cross_reference_trackers(trackers_profile1, trackers_profile2):
    """
    Compare tracker IDs collected from the links of both profiles.
    Returns matched tracking codes if any.
    """
    matches = {}
    for tracker_type, ids1 in trackers_profile1.items():
        if tracker_type in trackers_profile2:
            ids2 = trackers_profile2[tracker_type]
            intersection = set(ids1).intersection(set(ids2))
            if intersection:
                matches[tracker_type] = list(intersection)
    return matches
