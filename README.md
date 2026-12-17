# AI Research Agent — Free, Local, No API Key

A research agent that plans its own searches, browses real web pages, reads
them, and writes a cited report. The brain is a free local model in
[Ollama](https://ollama.com); the tools are plain Python standard library.

## The loop

1. **Plan** — the model turns your question into 3 search queries
2. **Search** — Python fetches real search results
3. **Read** — pages are stripped down to clean text
4. **Write** — the model answers from those sources only, with citations

## Run it

```bash
# 1. Install Ollama from ollama.com, then pull the model
ollama pull qwen2.5:1.5b
ollama serve

# 2. Run the agent (Python 3.10+, no packages to install)
python3 agent.py "What is retrieval augmented generation and why does it matter?"
```

The agent logs every step with timestamps and writes `report.md` with a
source list you can verify.

> Note: in the video, Ollama listens on port 9431
> (`OLLAMA_HOST=127.0.0.1:9431 ollama serve`) and `agent.py` points there.
> For the default Ollama port, change `OLLAMA` in `agent.py` to
> `http://localhost:11434/api/generate`.

## Honest limits

- A 1.5B model can misread a source. Verify citations before trusting it.
- Scraping search HTML is fragile; use a proper search API for reliability.
- Four short extracts are a sketch, not deep research.
- Browse politely: public pages only, respect sites that forbid scraping.

## Upgrades

Bigger model (code unchanged), a search API, and a verification pass that
checks every citation against its source before saving.
