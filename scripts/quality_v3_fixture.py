"""
Fixture scripts for the quality-v3 proof renders (spec docs/spec/ai-pulse-quality-v3.md).

The topic is a knowledge explainer: how retrieval-augmented generation (RAG) works. There is
no LLM key on this machine, so the script is written by hand under the v3 knowledge rules
(a concrete number per point, one example, a "why it matters" line, sources). Every number
is from one of the SOURCES below:

  - Lewis et al. 2020, arXiv 2005.11401: RAG paper, Facebook AI Research; the retriever
    searches a Wikipedia index of 21 million passages of 100 words each.
  - OpenAI embeddings guide: text-embedding-3-small returns 1536 dimensions.
  - Liu et al. 2023, arXiv 2307.03172 ("Lost in the Middle", Stanford): models use
    information at the start and end of a long context better than in the middle.

  py -3 scripts/quality_v3_fixture.py voice   -> raw Chatterbox narrations into
                                                 output/quality_v3/cache/ (CPU, slow)
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

SOURCES = [
    {"title": "Lewis et al. (2020), Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
     "url": "https://arxiv.org/abs/2005.11401"},
    {"title": "OpenAI, Vector embeddings guide (text-embedding-3-small: 1536 dimensions)",
     "url": "https://platform.openai.com/docs/guides/embeddings"},
    {"title": "Liu et al. (2023), Lost in the Middle: How Language Models Use Long Contexts",
     "url": "https://arxiv.org/abs/2307.03172"},
]

LONG = {
    "format": "evergreen",
    "title": "How ChatGPT answers from your PDF: RAG in 2 minutes",
    "source_url": "https://arxiv.org/abs/2005.11401",
    "signal_title": "Retrieval-Augmented Generation (Lewis et al., 2020)",
    "sources": SOURCES,
    # what the writer was given (the real pipeline fetches it); the description lists a
    # source only when its URL is in here (knowledge.trusted_sources)
    "grounding": " | ".join(f"{s['title']} {s['url']}" for s in SOURCES),
    "explainer": {
        "scene_num": 3, "kind": "architecture", "title": "How RAG answers a question",
        "nodes": [
            {"id": "docs", "row": 0, "col": 0, "label": "Your documents", "sub": "split into chunks", "cue": "your documents"},
            {"id": "embed", "row": 0, "col": 1, "label": "Embeddings", "sub": "1536 numbers per chunk", "cue": "an embedding"},
            {"id": "db", "row": 0, "col": 2, "label": "Vector database", "sub": "stores every chunk", "cue": "vector database"},
            {"id": "q", "row": 1, "col": 0, "label": "Your question", "sub": "embedded the same way", "cue": "your question"},
            {"id": "top", "row": 1, "col": 2, "label": "Top 5 chunks", "sub": "closest in meaning", "cue": "closest matches"},
            {"id": "prompt", "row": 1, "col": 3, "label": "Prompt", "sub": "question plus chunks", "cue": "into the prompt"},
            {"id": "llm", "row": 0, "col": 3, "label": "LLM answer", "sub": "with its sources", "cue": "writes an answer"},
        ],
        "edges": [["docs", "embed"], ["embed", "db"], ["db", "top"], ["q", "top"],
                  ["top", "prompt"], ["prompt", "llm"]],
    },
    "scenes": [
        {"scene_num": 1, "narration": "When you ask ChatGPT about your own PDF, it was never trained on that "
         "file. So how does it answer? The trick is called retrieval augmented generation, or RAG. Once you "
         "see the pipeline, you will also see exactly where it goes wrong."},
        {"scene_num": 2, "narration": "The idea comes from a 2020 paper by Patrick Lewis and colleagues at "
         "Facebook AI Research. Before writing a single word, their model searched 21 million Wikipedia "
         "passages, each 100 words long. The paper was accepted at NeurIPS 2020. That matters because a model's memory stops at its training date, "
         "but a search index can be updated every day."},
        {"scene_num": 3, "narration": "Here is the whole pipeline. It starts with your documents, before you "
         "ask anything. They are split into small chunks, and each chunk is turned into an embedding, a list "
         "of numbers that captures its meaning. OpenAI's small embedding model, for example, turns any text "
         "into 1536 numbers. Those go into a vector database. Now your question is embedded the same way. The "
         "database returns the closest matches, often the top 5. Closest means the smallest angle "
         "between two lists of numbers, a measure called cosine similarity. They are pasted into the prompt next to your "
         "question, and the model writes an answer grounded in that text, with sources."},
        {"scene_num": 4, "narration": "Picture a shop's support bot built on RAG, asked about refunds. It pulls the 3 "
         "paragraphs of the policy that mention refunds, so the answer quotes the policy instead of guessing. "
         "That is why a good RAG answer can show you its source."},
        {"scene_num": 5, "narration": "It is also where RAG fails. If the right chunk is never retrieved, the "
         "model never sees it, and it may fill the gap with a confident guess. A 2023 Stanford study called "
         "Lost in the Middle found that models use facts at the start and end of a long prompt far better "
         "than facts buried in the middle. So the most useful chunk belongs at the start or the end of the "
         "prompt."},
        {"scene_num": 6, "narration": "So builders tune 3 things: how big each chunk is, how many chunks "
         "come back, and where the best ones sit in the prompt. Many add a re-ranking step that scores the "
         "results again before the model sees them."},
        {"scene_num": 7, "narration": "Why it matters to you: when an AI tool cites a source, open it. If the "
         "quote is not there, the retrieval failed, not your question. The sources for every number are in "
         "the description."},
    ],
}

SHORT = {
    "title": "How ChatGPT reads your PDF", "kicker": "HOW IT WORKS",
    "narration": ("Chatbots answer questions about your PDF with a trick called RAG, from a 2020 paper by "
                  "Facebook AI Research. Here is the whole pipeline. First, your document is cut into small "
                  "chunks. Second, every chunk becomes an embedding, a list of numbers, so meaning can be "
                  "searched. Third, your question becomes numbers too, and the closest chunks are pulled out. "
                  "Fourth, those chunks are pasted into the prompt, and the model answers from them. That is "
                  "why a good RAG answer can show its source. And it is why it fails: if the right chunk is "
                  "never retrieved, the model guesses. So when an AI cites a source, open it and check the "
                  "quote. Follow for one AI idea a day."),
    "board": {
        "kind": "flow", "title": "How RAG reads your PDF",
        "nodes": [
            {"id": "doc", "label": "Your PDF", "sub": "cut into chunks", "cue": "first"},
            {"id": "emb", "label": "Embeddings", "sub": "meaning as numbers", "cue": "second"},
            {"id": "search", "label": "Closest chunks", "sub": "matched to your question", "cue": "third"},
            {"id": "llm", "label": "Answer", "sub": "from those chunks", "cue": "fourth"},
        ],
        "edges": [["doc", "emb"], ["emb", "search"], ["search", "llm"]],
    },
}


def narration_of(script: dict) -> str:
    """The pipeline's narration join (make_maic_samples.long_sample)."""
    return " . . . ".join(s["narration"] for s in script["scenes"])


CACHE = Path(__file__).resolve().parent.parent / "output" / "quality_v3" / "cache"


def make_voices() -> int:
    from factverse import tts_chatterbox
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, text in (("short", SHORT["narration"]), ("long", narration_of(LONG))):
        out = CACHE / f"voice_{name}_raw.wav"
        if out.exists():
            print("exists:", out)
            continue
        t0 = time.monotonic()
        res = tts_chatterbox.synth(text, str(out))
        print(name, "->", res, f"{time.monotonic() - t0:.0f}s", flush=True)
        if not res:
            return 1
    return 0


if __name__ == "__main__":
    if (sys.argv[1:] or [""])[0] == "voice":
        os.environ.setdefault("CHATTERBOX_PYTHON", r"E:\House\E\YOUTUBE\voice-lab\venv\Scripts\python.exe")
        os.environ.setdefault("HF_HOME", r"E:\House\E\YOUTUBE\voice-lab\hf")
        raise SystemExit(make_voices())
    print(__doc__)
