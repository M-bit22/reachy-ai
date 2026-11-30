"""RAG-lite retrieval (Phase 2).

Honest label: this is KEYWORD retrieval (TF-IDF style scoring over
the user's real projects), not vector embeddings. If a Gemini API key
is present, the caller may use Gemini embeddings instead -- but this
module never claims embeddings it did not compute.

It answers: "which of my real projects is most relevant to this trend?"
so the writer can ground the draft in real work instead of inventing
examples.
"""
import math
import re
from collections import Counter

STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with",
    "is", "are", "my", "i", "it", "this", "that", "by", "from", "as",
}


def _tokens(text):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return [w for w in words if w not in STOPWORDS and len(w) > 2]


def _tfidf_scores(query, documents):
    """Simple TF-IDF cosine-ish score. documents: list of text strings."""
    query_tokens = Counter(_tokens(query))
    doc_tokens = [Counter(_tokens(doc)) for doc in documents]
    # document frequency
    df = Counter()
    for tokens in doc_tokens:
        for token in set(tokens):
            df[token] += 1
    n = max(1, len(documents))
    scores = []
    for tokens in doc_tokens:
        score = 0.0
        for token, q_count in query_tokens.items():
            if token in tokens:
                idf = math.log(n / df[token]) + 1.0
                score += q_count * tokens[token] * idf
        scores.append(score)
    return scores


def retrieve_projects(query, projects, top_k=2):
    """Return the top_k most relevant projects for a trend/query.

    Each result: {"project": <project dict>, "score": float, "method": "keyword-tfidf"}.
    Returns [] when nothing matches (score 0) -- the writer then uses
    the first projects in profile order instead of inventing one.
    """
    if not projects or not query:
        return []
    documents = [f"{p.get('name', '')} {p.get('summary', '')}" for p in projects]
    scores = _tfidf_scores(query, documents)
    ranked = sorted(
        (
            {"project": p, "score": round(s, 2), "method": "keyword-tfidf"}
            for p, s in zip(projects, scores)
        ),
        key=lambda r: r["score"],
        reverse=True,
    )
    return [r for r in ranked[:top_k] if r["score"] > 0]
