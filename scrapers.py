import requests
from bs4 import BeautifulSoup
import re
import urllib.parse
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("sherlovk.scrapers")

# Fallback headers to bypass basic user-agent blocks
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

# Public Nitter instances to query for Twitter details
NITTER_INSTANCES = [
    "nitter.privacydev.net",
    "nitter.poast.org",
    "nitter.cz",
    "nitter.net"
]

def clean_url(url, base_url):
    """Resolve relative URLs and clean tracking params."""
    if not url:
        return ""
    joined = urllib.parse.urljoin(base_url, url)
    # Remove simple tracking fragments
    parsed = urllib.parse.urlparse(joined)
    qs = urllib.parse.parse_qs(parsed.query)
    clean_qs = {k: v for k, v in qs.items() if not k.startswith("utm_")}
    new_query = urllib.parse.urlencode(clean_qs, doseq=True)
    return urllib.parse.urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, new_query, parsed.fragment))

def fetch_github(username):
    """
    Fetch user details from GitHub.
    Tries the public API first, falls back to HTML scraping.
    """
    url = f"https://github.com/{username}"
    api_url = f"https://api.github.com/users/{username}"
    profile = {
        "platform": "GitHub",
        "username": username,
        "profile_url": url,
        "avatar_url": "",
        "bio": "",
        "links": []
    }
    
    try:
        # Try API first
        response = requests.get(api_url, headers=HEADERS, timeout=10)
        if response.status_code == 200:
            data = response.json()
            profile["avatar_url"] = data.get("avatar_url", "")
            profile["bio"] = data.get("bio", "") or ""
            links = []
            if data.get("blog"):
                links.append(clean_url(data["blog"], url))
            profile["links"] = [l for l in links if l]
            return profile
        elif response.status_code == 404:
            return None # User doesn't exist
    except Exception as e:
        logger.debug(f"GitHub API check failed: {e}. Falling back to scraping.")

    # Fallback to web scraping
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        if res.status_code == 200:
            soup = BeautifulSoup(res.text, "html.parser")
            # Avatar
            meta_og_image = soup.find("meta", property="og:image")
            if meta_og_image:
                profile["avatar_url"] = meta_og_image.get("content", "")
            
            # Bio
            bio_div = soup.find("div", class_="js-profile-editable-area")
            if bio_div:
                bio_note = bio_div.find("div", class_="p-note")
                if bio_note:
                    profile["bio"] = bio_note.get_text().strip()
            
            if not profile["bio"]:
                meta_og_desc = soup.find("meta", property="og:description")
                if meta_og_desc:
                    # github puts user details in og:description, clean it
                    desc = meta_og_desc.get("content", "")
                    if "has" in desc and "repositories" in desc:
                        # Extract the bio part if present or leave blank
                        parts = desc.split(" - ")
                        if len(parts) > 1:
                            profile["bio"] = parts[1].strip()
                    else:
                        profile["bio"] = desc
            
            # Links
            links = []
            # Find the user links section
            link_lis = soup.find_all("li", itemprop="url")
            for li in link_lis:
                a = li.find("a")
                if a and a.get("href"):
                    links.append(clean_url(a.get("href"), url))
            
            # Also extract links from the bio itself
            if bio_div:
                for a in bio_div.find_all("a", href=True):
                    links.append(clean_url(a.get("href"), url))

            profile["links"] = sorted(list(set([l for l in links if l])))
            return profile
        elif res.status_code == 404:
            return None
    except Exception as e:
        logger.error(f"GitHub scraping failed: {e}")
    
    return profile

def fetch_gitlab(username):
    """
    Fetch user details from GitLab by scraping.
    """
    url = f"https://gitlab.com/{username}"
    profile = {
        "platform": "GitLab",
        "username": username,
        "profile_url": url,
        "avatar_url": "",
        "bio": "",
        "links": []
    }
    
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        if res.status_code == 200:
            soup = BeautifulSoup(res.text, "html.parser")
            
            # Avatar
            meta_og_image = soup.find("meta", property="og:image")
            if meta_og_image:
                profile["avatar_url"] = meta_og_image.get("content", "")
            
            # Bio
            bio_div = soup.find("div", class_="profile-user-bio")
            if bio_div:
                profile["bio"] = bio_div.get_text().strip()
            else:
                # Look in metadata
                meta_og_desc = soup.find("meta", property="og:description")
                if meta_og_desc:
                    profile["bio"] = meta_og_desc.get("content", "").strip()
            
            # Links
            links = []
            # Find links in biography
            if bio_div:
                for a in bio_div.find_all("a", href=True):
                    links.append(clean_url(a.get("href"), url))
                    
            # Check for website field on GitLab
            website_link = soup.find("a", itemprop="url")
            if website_link and website_link.get("href"):
                links.append(clean_url(website_link.get("href"), url))
                
            # GitLab social links
            for a in soup.find_all("a", class_="gl-button btn btn-default btn-md btn-icon"):
                href = a.get("href")
                if href:
                    links.append(clean_url(href, url))
                    
            profile["links"] = sorted(list(set([l for l in links if l])))
            return profile
        elif res.status_code == 404:
            return None
    except Exception as e:
        logger.error(f"GitLab scraping failed: {e}")
        
    return profile

def fetch_devto(username):
    """
    Fetch user details from Dev.to using public API.
    """
    url = f"https://dev.to/{username}"
    api_url = f"https://dev.to/api/users/by_username?url={username}"
    profile = {
        "platform": "Dev.to",
        "username": username,
        "profile_url": url,
        "avatar_url": "",
        "bio": "",
        "links": []
    }
    
    try:
        res = requests.get(api_url, headers=HEADERS, timeout=10)
        if res.status_code == 200:
            data = response = res.json()
            if not data:
                return None
            profile["avatar_url"] = data.get("profile_image", "")
            profile["bio"] = data.get("summary", "") or ""
            links = []
            if data.get("website_url"):
                links.append(clean_url(data["website_url"], url))
            # Dev.to shares user handles
            for platform in ["twitter_username", "github_username"]:
                handle = data.get(platform)
                if handle:
                    if "twitter" in platform:
                        links.append(f"https://twitter.com/{handle}")
                    else:
                        links.append(f"https://github.com/{handle}")
            profile["links"] = sorted(list(set([l for l in links if l])))
            return profile
        elif res.status_code == 404:
            return None
    except Exception as e:
        logger.error(f"Dev.to API failed: {e}")
        
    return profile

def fetch_medium(username):
    """
    Fetch user details from Medium by scraping.
    """
    # Medium handles are prefix '@'
    clean_username = username.lstrip("@")
    url = f"https://medium.com/@{clean_username}"
    profile = {
        "platform": "Medium",
        "username": clean_username,
        "profile_url": url,
        "avatar_url": "",
        "bio": "",
        "links": []
    }
    
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        if res.status_code == 200:
            soup = BeautifulSoup(res.text, "html.parser")
            
            # Avatar
            meta_og_image = soup.find("meta", property="og:image")
            if meta_og_image:
                profile["avatar_url"] = meta_og_image.get("content", "")
            
            # Bio
            meta_og_desc = soup.find("meta", property="og:description")
            if meta_og_desc:
                # Medium bio is in description
                desc = meta_og_desc.get("content", "").strip()
                # Medium descriptions often end with "Read writing from..." clean if necessary
                if "Read writing from" in desc:
                    # Extract bio if we can, or just keep as is
                    profile["bio"] = desc
                else:
                    profile["bio"] = desc
            
            # Links (Medium bios rarely have nested anchor tags directly in og:description, 
            # but we can scan the page body for link structures or social links)
            links = []
            for a in soup.find_all("a", href=True):
                href = a.get("href", "")
                # Ignore medium internal links
                if "medium.com" not in href or f"@{clean_username}" in href:
                    if href.startswith("http") and not href.startswith("https://cdn-images"):
                        links.append(clean_url(href, url))
            
            profile["links"] = sorted(list(set([l for l in links[:10] if l]))) # limit to first 10 external links
            return profile
        elif res.status_code == 404:
            return None
    except Exception as e:
        logger.error(f"Medium scraping failed: {e}")
        
    return profile

def fetch_nitter(username):
    """
    Fetch Twitter details via active Nitter instances.
    """
    profile = {
        "platform": "Twitter (via Nitter)",
        "username": username,
        "profile_url": f"https://twitter.com/{username}",
        "avatar_url": "",
        "bio": "",
        "links": []
    }
    
    # Try different instances until one succeeds
    for instance in NITTER_INSTANCES:
        url = f"https://{instance}/{username}"
        try:
            logger.debug(f"Trying Nitter instance: {instance}")
            res = requests.get(url, headers=HEADERS, timeout=7)
            if res.status_code == 200:
                soup = BeautifulSoup(res.text, "html.parser")
                
                # Avatar
                avatar_img = soup.find("a", class_="profile-card-avatar")
                if avatar_img and avatar_img.find("img"):
                    img_src = avatar_img.find("img").get("src", "")
                    # Resolve to absolute
                    abs_img = clean_url(img_src, url)
                    # Convert Nitter proxy image URL to original Twitter image URL if possible
                    # E.g. https://nitter.privacydev.net/pic/profile_images%2F...
                    # or nitter proxies images directly. We can use it as is or try to unquote.
                    profile["avatar_url"] = abs_img
                
                # Bio
                bio_div = soup.find("div", class_="profile-bio")
                if bio_div:
                    profile["bio"] = bio_div.get_text().strip()
                
                # Links
                links = []
                website_div = soup.find("div", class_="profile-website")
                if website_div and website_div.find("a"):
                    href = website_div.find("a").get("href")
                    if href:
                        # Nitter often wraps external links in a redirect url like https://nitter.net/redirect?url=...
                        if "redirect" in href and "url=" in href:
                            parsed_href = urllib.parse.urlparse(href)
                            params = urllib.parse.parse_qs(parsed_href.query)
                            actual_url = params.get("url", [""])[0]
                            if actual_url:
                                links.append(actual_url)
                        else:
                            links.append(clean_url(href, url))
                
                profile["links"] = sorted(list(set([l for l in links if l])))
                return profile
            elif res.status_code == 404:
                # User doesn't exist
                return None
        except Exception as e:
            logger.debug(f"Nitter instance {instance} failed: {e}")
            continue
            
    logger.warning("All public Nitter instances failed to query Twitter profile.")
    return None

def fetch_generic_url(url):
    """
    Fetch and scrape details from a generic profile URL provided by the user.
    """
    profile = {
        "platform": "Generic Page",
        "username": "unknown",
        "profile_url": url,
        "avatar_url": "",
        "bio": "",
        "links": []
    }
    
    try:
        res = requests.get(url, headers=HEADERS, timeout=10)
        if res.status_code == 200:
            # Parse domain name to set platform name
            parsed_url = urllib.parse.urlparse(url)
            profile["platform"] = parsed_url.netloc.replace("www.", "")
            
            soup = BeautifulSoup(res.text, "html.parser")
            
            # Extracted profile name / user if possible
            # Standard og tags
            meta_title = soup.find("meta", property="og:title")
            if meta_title:
                profile["username"] = meta_title.get("content", "").strip()
            else:
                title = soup.find("title")
                if title:
                    profile["username"] = title.get_text().strip()
            
            # Avatar
            meta_og_image = soup.find("meta", property="og:image")
            if meta_og_image:
                profile["avatar_url"] = clean_url(meta_og_image.get("content", ""), url)
            else:
                # Try generic images that might be avatars
                avatar_candidates = soup.find_all("img", class_=re.compile("avatar|profile|logo", re.IGNORECASE))
                if avatar_candidates:
                    profile["avatar_url"] = clean_url(avatar_candidates[0].get("src", ""), url)
            
            # Bio
            meta_og_desc = soup.find("meta", property="og:description")
            if meta_og_desc:
                profile["bio"] = meta_og_desc.get("content", "").strip()
            else:
                meta_desc = soup.find("meta", attrs={"name": "description"})
                if meta_desc:
                    profile["bio"] = meta_desc.get("content", "").strip()
            
            # Links
            links = []
            for a in soup.find_all("a", href=True):
                href = a.get("href")
                if href and href.startswith("http") and parsed_url.netloc not in href:
                    links.append(clean_url(href, url))
            
            profile["links"] = sorted(list(set([l for l in links[:15] if l])))
            return profile
    except Exception as e:
        logger.error(f"Failed to fetch generic URL {url}: {e}")
        
    return None

def run_all_scrapers(username):
    """
    Search for username across all platforms concurrently/sequentially.
    """
    results = {}
    
    # GitHub
    gh = fetch_github(username)
    if gh:
        results["GitHub"] = gh
        
    # GitLab
    gl = fetch_gitlab(username)
    if gl:
        results["GitLab"] = gl
        
    # Dev.to
    dev = fetch_devto(username)
    if dev:
        results["Dev.to"] = dev
        
    # Medium
    med = fetch_medium(username)
    if med:
        results["Medium"] = med
        
    # Twitter (via Nitter)
    tw = fetch_nitter(username)
    if tw:
        results["Twitter"] = tw
        
    return results
