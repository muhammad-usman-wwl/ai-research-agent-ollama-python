#!/usr/bin/env python3
"""AI research agent: plan -> search the web -> read pages -> cite -> report.
Free tools only: a local Ollama model + plain Python (no API keys)."""
import html, json, re, sys, time, urllib.parse, urllib.request

MODEL = "qwen2.5:1.5b"
OLLAMA = "http://localhost:9431/api/generate"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "Chrome/120 Safari/537.36"}
t0 = time.time()

def log(step, msg):
    print(f"[{time.time() - t0:5.1f}s] {step:<7} {msg}", flush=True)

def ask(prompt, num_predict=220, repeat=1.0):
    body = json.dumps({"model": MODEL, "prompt": prompt, "stream": False,
                       "options": {"temperature": 0.2, "repeat_penalty": repeat,
                                   "num_predict": num_predict}}).encode()
    req = urllib.request.Request(OLLAMA, data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)["response"].strip()

def plan(question):
    log("PLAN", f"asking {MODEL} for search queries")
    raw = ask("You are a research planner. Reply with exactly 3 lines. "
              "Each line is one web search query of 3 to 6 words. "
              "No numbering, no quotes, no extra text.\n"
              "Example question: How do solar panels work?\n"
              "Example reply:\nsolar panels how they work\n"
              "photovoltaic cell explained\nsolar panel efficiency basics\n"
              f"Question: {question}\nReply:", 60)
    queries = []
    for line in raw.splitlines():
        q = line.strip(" -*0123456789.\"")
        if 3 < len(q) < 70 and len(q.split()) <= 9:
            queries.append(q)
    stop = {"what", "is", "are", "the", "a", "an", "and", "why", "does",
            "do", "how", "it", "matter", "matters", "in", "of", "to"}
    topic_words = {w.strip("?.,") for w in question.lower().split()} - stop
    queries = [q for q in queries
               if {w.strip("?.,") for w in q.lower().split()} & topic_words]
    queries = queries[:3]
    if len(queries) < 2:  # small models sometimes ramble; stay honest, fall back
        log("PLAN", "model output unusable, falling back to the question itself")
        words = [w.strip("?.,") for w in question.lower().split()
                 if w.strip("?.,") not in stop]
        topic = " ".join(words[:5]) or question
        queries = [topic, topic + " explained", topic + " examples"]
    for q in queries:
        log("PLAN", f"query: {q}")
    return queries

def resolve_url(href):
    """Search engines wrap links in redirect pages; pull out the real URL."""
    if not href.startswith("https://search.brave.com/go/"):
        return href
    req = urllib.request.Request(href, headers=UA)
    page = urllib.request.urlopen(req, timeout=30).read().decode(
        "utf-8", "ignore")
    for url in re.findall(r'https?://[^"\'\\ ]+', page):
        if "brave.com" not in url and "w3.org" not in url:
            return html.unescape(url)
    return href

def search(query, limit=6):
    url = "https://search.brave.com/search?q=" + urllib.parse.quote(query)
    req = urllib.request.Request(url, headers=UA)
    page = urllib.request.urlopen(req, timeout=30).read().decode(
        "utf-8", "ignore")
    hits = []
    pattern = (r'<a href="(/go/v1/[^"]+)"[^>]*>.*?'
               r'<div class="title search-snippet-title[^"]*" '
               r'title="([^"]+)"')
    for href, title in re.findall(pattern, page, re.S):
        title = html.unescape(title).strip()
        if title:
            hits.append({"title": title,
                         "url": "https://search.brave.com" +
                                html.unescape(href)})
        if len(hits) >= limit:
            break
    return hits

def read_page(url, chars=1200):
    req = urllib.request.Request(url, headers=UA)
    raw = urllib.request.urlopen(req, timeout=30).read(400_000)
    text = raw.decode("utf-8", "ignore")
    text = re.sub(r"(?is)<(script|style|nav|footer|header).*?</\1>", " ", text)
    text = html.unescape(re.sub(r"(?s)<[^>]+>", " ", text))
    return re.sub(r"\s+", " ", text).strip()[:chars]

def main():
    question = " ".join(sys.argv[1:]) or \
        "What is retrieval augmented generation and why does it matter?"
    log("START", f"question: {question}")
    sources, seen = [], set()
    for query in plan(question):
        log("SEARCH", query)
        try:
            hits = search(query)
        except Exception as e:
            log("SEARCH", f"failed: {e}")
            continue
        qwords = {w for w in query.lower().split() if len(w) > 3}
        for hit in hits:
            title_words = {w.strip("?.,|()") for w in
                           (hit["title"] + " " + hit["url"]).lower()
                           .replace("-", " ").replace("/", " ").split()}
            if len(qwords & title_words) < 2:
                log("READ", f"skipped off-topic: {hit['title'][:55]}")
                continue
            domain = urllib.parse.urlparse(hit["url"]).netloc
            if hit["url"] in seen or len(sources) >= 4 or \
                    "dictionary" in domain or \
                    domain in {urllib.parse.urlparse(x["url"]).netloc
                               for x in sources}:
                continue
            seen.add(hit["url"])
            try:
                hit["url"] = resolve_url(hit["url"])
            except Exception:
                pass
            log("READ", hit["url"][:95])
            try:
                hit["text"] = read_page(hit["url"])
            except Exception as e:
                log("READ", f"skipped ({e})")
                continue
            if len(hit["text"]) > 300:
                sources.append(hit)
                log("READ", f"kept {len(hit['text'])} chars: {hit['title'][:60]}")
    if not sources:
        log("ERROR", "no readable sources found; try another question")
        return 1
    notes = "\n\n".join(f"[{i}] {s['title']}\n{s['text']}"
                         for i, s in enumerate(sources, 1))
    log("WRITE", f"asking {MODEL} to write the report from {len(sources)} sources")
    report = ask(
        "Write a short research report answering the question, using ONLY the "
        "numbered sources below. Cite sources like [1] or [2] after "
        "claims, like this example sentence: Solar panels convert "
        "sunlight into electricity [1]. "
        "Copy these three headings exactly, in order, "
        "with two or three sentences under each:\n"
        "## What it is\n## How it works\n## Why it matters\n"
        f"Do not invent facts.\n\nQuestion: {question}\n\n{notes}", 340,
        repeat=1.25)
    out = "# Research report\n\n**Question:** " + question + "\n\n" + report + \
          "\n\n## Sources\n" + "\n".join(
              f"{i}. {s['title']} - {s['url']}"
              for i, s in enumerate(sources, 1)) + "\n"
    with open("report.md", "w") as f:
        f.write(out)
    log("DONE", f"report.md written ({len(out)} chars, {len(sources)} sources)")
    print("\n" + report[:1200])
    return 0

if __name__ == "__main__":
    sys.exit(main())
