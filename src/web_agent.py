import os, re, threading, logging, requests, trafilatura
from groq import Groq

log = logging.getLogger("tacura.web")
HTTP_TIMEOUT = 6
MAX_CHARS = 3500
UA = "Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
_SYSTEM = (
    "You are a Braille reading assistant. Output shown letter-by-letter on a haptic display.\n"
    "STRICT RULES:\n"
    "- Write EXACTLY 3 to 5 sentences. No more.\n"
    "- Each sentence MUST be under 55 characters long.\n"
    "- Plain English only. No markdown, bullets, symbols.\n"
    "- Write numbers as words. No preamble. End with a period."
)

class WebAgent:
    def __init__(self):
        api_key = os.environ.get("GROQ_API_KEY", "").strip()
        if not api_key:
            raise EnvironmentError("GROQ_API_KEY not set")
        self._groq = Groq(api_key=api_key)
        self._session = requests.Session()
        self._session.headers["User-Agent"] = UA

    def search_async(self, query, on_done):
        t = threading.Thread(target=self._run, args=(query, on_done), daemon=True)
        t.start()
        return t

    def _run(self, query, on_done):
        try:
            log.info(f"Searching: {query!r}")
            # Try Wikipedia REST API first — fastest, most reliable on slow connections
            wiki = self._wikipedia_rest(query)
            if wiki:
                on_done(self._summarize(query, wiki))
                return
            # Fall back to DDGS + page fetch
            urls = self._ddgs(query)
            text = self._fetch(urls) if urls else ""
            if text:
                on_done(self._summarize(query, text))
            else:
                on_done(["No results found. Try different words."])
        except Exception as e:
            log.exception(e)
            on_done(["Search failed. Check connection."])

    def _wikipedia_rest(self, query):
        """
        Uses Wikipedia REST summary API — tiny JSON response, very fast.
        Does NOT fetch the full HTML page.
        """
        try:
            # Step 1: search for best matching title
            search_url = "https://en.wikipedia.org/w/api.php"
            r = self._session.get(search_url, timeout=8, params={
                "action": "query", "list": "search",
                "srsearch": query, "srlimit": 1,
                "format": "json", "utf8": 1
            })
            r.raise_for_status()
            hits = r.json().get("query", {}).get("search", [])
            if not hits:
                return None
            title = hits[0]["title"].replace(" ", "_")
            log.info(f"Wikipedia title: {title!r}")

            # Step 2: get plain-text summary via REST API (not full page)
            rest_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
            r2 = self._session.get(rest_url, timeout=8)
            r2.raise_for_status()
            data = r2.json()
            extract = data.get("extract", "")
            if len(extract) > 50:
                log.info(f"Wikipedia REST: {len(extract)} chars")
                return extract[:MAX_CHARS]
        except Exception as e:
            log.warning(f"Wikipedia REST error: {e}")
        return None

    def _ddgs(self, query, n=3):
        try:
            import warnings
            try:
                from ddgs import DDGS
            except ImportError:
                from duckduckgo_search import DDGS
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                with DDGS() as d:
                    results = list(d.text(query, max_results=n))
            urls = [r.get("href") or r.get("url", "") for r in results]
            urls = [u for u in urls if u and "duckduckgo.com" not in u]
            log.info(f"DDGS: {len(urls)} URLs")
            return urls
        except Exception as e:
            log.warning(f"DDGS error: {e}")
            return []

    def _fetch(self, urls):
        parts, per = [], MAX_CHARS // max(len(urls), 1)
        for url in urls[:2]:  # only try first 2 to save time
            try:
                r = self._session.get(url, timeout=HTTP_TIMEOUT, allow_redirects=True)
                r.raise_for_status()
                t = trafilatura.extract(r.text, include_comments=False, include_tables=False)
                if t and len(t.strip()) > 80:
                    parts.append(t.strip()[:per])
                    log.info(f"Fetched {len(t)} chars")
            except Exception as e:
                log.warning(f"Fetch failed: {e}")
        return "\n\n".join(parts)

    def _summarize(self, query, text):
        try:
            resp = self._groq.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[
                    {"role": "system", "content": _SYSTEM},
                    {"role": "user", "content": f"Query: {query}\n\nSource:\n{text[:MAX_CHARS]}"}
                ],
                temperature=0.3, max_tokens=220, timeout=12.0)
            raw = resp.choices[0].message.content.strip()
            log.info(f"Groq output: {raw[:100]}")
        except Exception as e:
            log.error(f"Groq error: {e}")
            return ["AI summary failed. Try again."]
        return _sentences(raw)


def _sentences(raw):
    raw = re.sub(r"[*_`#>-]", "", raw)
    raw = re.sub(r"\s+", " ", raw).strip()
    out = []
    for s in re.split(r"(?<=[.!?])\s+", raw):
        s = s.strip()
        if not s:
            continue
        if len(s) <= 55:
            out.append(s)
        else:
            words, chunk = s.split(), []
            for w in words:
                if len(" ".join(chunk + [w])) > 52 and chunk:
                    line = " ".join(chunk)
                    out.append(line if line.endswith(".") else line + ".")
                    chunk = [w]
                else:
                    chunk.append(w)
            if chunk:
                line = " ".join(chunk)
                out.append(line if line.endswith(".") else line + ".")
    out = [s for s in out if len(s.strip()) > 2]
    return out[:7] if out else ["No summary available."]


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    agent = WebAgent()
    q = " ".join(sys.argv[1:]) or "what is photosynthesis"
    print(f"Searching: {q!r}\n")
    done = threading.Event()
    def cb(s):
        for i, line in enumerate(s or [], 1):
            print(f"  [{i}] ({len(line)}ch) {line}")
        done.set()
    agent.search_async(q, cb)
    done.wait(timeout=35)