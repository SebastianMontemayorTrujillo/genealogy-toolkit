"""Search the volunteer Guadalajara indexes locally, one public volume at a time."""
import html
import json
import re
from functools import cache, lru_cache

from public_http import read_public
from research import search, tokens

SITE = "guadalajaradispensas.wordpress.com"
API = f"https://public-api.wordpress.com/rest/v1.1/sites/{SITE}/posts/"
POST = re.compile(r"https://" + re.escape(SITE) + r"/\d{4}/\d\d/\d\d/([a-z0-9-]+)/")


@cache
def volumes():
    index = {}
    for page in range(1, 21):
        data = json.loads(read_public(API + f"?number=100&page={page}&fields=URL,title", limit=500_000))
        if not isinstance(data, dict) or not isinstance(data.get("posts"), list) or type(data.get("found")) is not int:
            raise ValueError("Unexpected Guadalajara catalog.")
        for post in data["posts"]:
            if not isinstance(post, dict) or not all(isinstance(post.get(k), str) for k in ("URL", "title")):
                raise ValueError("Missing Guadalajara volume details.")
            match = POST.fullmatch(post["URL"])
            if not match or match[1] in index:
                raise ValueError("Unexpected or duplicate Guadalajara volume.")
            title = html.unescape(post["title"])
            words = tokens(title)
            # Use title punctuation. The URL turns gaps between years into hyphens.
            for start, end in re.findall(r"\b(1[5-9]\d\d)\s*[-–—]\s*(1[5-9]\d\d)\b", title):
                words.update(map(str, range(int(start), int(end) + 1)))
            index[match[1]] = (dict(volume=match[1], url=post["URL"], title=title), words)
        if index and len(index) == data["found"]:
            return index
        if len(data["posts"]) != 100:
            break
    raise ValueError("Incomplete Guadalajara catalog. Check the volume list.")


@lru_cache(maxsize=8)
def lines(volume, url):
    post = json.loads(read_public(API + f"slug:{volume}?fields=URL,content"))
    if not isinstance(post, dict) or post.get("URL") != url or not isinstance(post.get("content"), str):
        raise ValueError("Check the Guadalajara index page and volume.")
    content = re.sub(r"<(?:br|/p|/div|/li|/tr)\b[^>]*>", "\n", post["content"], flags=re.I)
    plain = html.unescape(re.sub(r"<[^>]*>", "", content))
    entries = [({"text": line}, tokens(line)) for raw in plain.splitlines() if (line := " ".join(raw.split()))]
    if not entries:
        raise ValueError("Empty Guadalajara index. Check the original page.")
    return entries


def search_guadalajara(query: str, volume: str = "", offset: int = 0) -> dict[str, object]:
    """Find volume titles by year or keyword, then pass a returned volume to search its lines locally."""
    if not 2 <= len(query.strip()) <= 100 or not tokens(query) or offset < 0:
        raise ValueError("Use 2–100 characters with words or numbers and a nonnegative offset.")
    index = volumes()
    if not volume:
        return search(index.values(), query, offset)
    if volume not in index:
        raise ValueError("Use an exact volume returned by search_guadalajara.")
    row, _ = index[volume]
    return dict(search(lines(volume, row["url"]), query, offset), **row)
