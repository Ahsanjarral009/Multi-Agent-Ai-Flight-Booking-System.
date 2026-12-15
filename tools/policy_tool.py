import os
import re

import numpy as np
import psycopg
from langchain_core.tools import tool
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

# Sample policy corpus — replace with your real visa / baggage / cancellation docs in production.
# Stored in Postgres (reusing the existing DATABASE_URL, no new infra) rather than an in-memory
# list so the corpus can be updated without redeploying code.
_SEED_DOCS = [
    ("visa", "Most travelers from Pakistan need a visa to enter Japan, the UAE, or Schengen "
             "countries. Apply at least 4 weeks before departure. A passport with at least "
             "6 months of remaining validity is required at check-in."),
    ("baggage", "Standard economy baggage allowance is 20kg checked and 7kg carry-on. Extra "
                "baggage costs vary by airline, typically PKR 3,000-6,000 per additional 5kg "
                "on international routes."),
    ("flight_cancellation", "Flight cancellations made more than 24 hours before departure are "
                             "refundable minus a processing fee. Cancellations within 24 hours "
                             "of departure are usually non-refundable."),
    ("hotel_cancellation", "Most budget hotels allow free cancellation up to 24 hours before "
                            "check-in. Non-refundable hotel bookings cannot be cancelled for a "
                            "refund — only date changes may be permitted, subject to availability "
                            "and a rebooking fee."),
]


# Ensures the policy_chunks table exists and is seeded, then loads every row.
# This is the "no new infra" RAG store — a plain Postgres table today, and a straight
# swap-in for pgvector (ALTER TABLE ... ADD COLUMN embedding vector(N)) once the extension
# is installed on the server, without changing the tool's interface.
def _ensure_table_and_seed() -> list[tuple[str, str]]:
    conn = psycopg.connect(DATABASE_URL, autocommit=True)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS policy_chunks (
            id SERIAL PRIMARY KEY,
            topic TEXT,
            content TEXT
        )
    """)
    cur.execute("SELECT count(*) FROM policy_chunks")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO policy_chunks (topic, content) VALUES (%s, %s)",
            _SEED_DOCS,
        )
    cur.execute("SELECT topic, content FROM policy_chunks")
    rows = cur.fetchall()
    conn.close()
    return rows


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


# Pure-numpy TF-IDF index — no embedding API/model needed for a corpus this small.
# For a larger real-world FAQ set, swap this for real embeddings (e.g. HuggingFace
# sentence-transformers or an embedding API) + pgvector similarity search.
def _build_tfidf_index(docs: list[str]):
    vocab: dict[str, int] = {}
    doc_tokens = [_tokenize(d) for d in docs]
    for tokens in doc_tokens:
        for t in set(tokens):
            vocab.setdefault(t, len(vocab))

    n_docs = len(docs)
    doc_freq = np.zeros(len(vocab))
    for tokens in doc_tokens:
        for t in set(tokens):
            doc_freq[vocab[t]] += 1
    idf = np.log((n_docs + 1) / (doc_freq + 1)) + 1

    matrix = np.zeros((n_docs, len(vocab)))
    for i, tokens in enumerate(doc_tokens):
        for t in tokens:
            matrix[i, vocab[t]] += 1
        if tokens:
            matrix[i] = matrix[i] / len(tokens)
    matrix = matrix * idf

    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1
    matrix = matrix / norms

    return vocab, idf, matrix


_ROWS = _ensure_table_and_seed()
_TOPICS = [r[0] for r in _ROWS]
_DOCS = [r[1] for r in _ROWS]
_VOCAB, _IDF, _MATRIX = _build_tfidf_index(_DOCS)


def _embed_query(question: str) -> np.ndarray:
    tokens = _tokenize(question)
    vec = np.zeros(len(_VOCAB))
    for t in tokens:
        if t in _VOCAB:
            vec[_VOCAB[t]] += 1
    if tokens:
        vec = vec / len(tokens)
    vec = vec * _IDF
    norm = np.linalg.norm(vec)
    return vec / norm if norm else vec


@tool
def search_policies(question: str) -> str:
    """Answer questions about visa requirements, baggage allowance, or cancellation policy
    by retrieving the most relevant stored policy documents (RAG over policy_chunks).

    Args:
        question: The user's policy-related question, e.g. "do I need a visa for Japan?".
    """
    query_vec = _embed_query(question)
    scores = _MATRIX @ query_vec
    top_idx = np.argsort(scores)[::-1][:2]

    if scores[top_idx[0]] <= 0:
        return "No matching policy information found for this question."

    chunks = [f"[{_TOPICS[i]}] {_DOCS[i]}" for i in top_idx if scores[i] > 0]
    return "\n\n".join(chunks)
