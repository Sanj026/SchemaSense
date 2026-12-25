"""Deterministic lexical schema retrieval for offline experiments."""
import re


def tokens(value):
    value = re.sub(r"([a-z])([A-Z])", r"\1 \2", value)
    return {word.rstrip("s") for word in re.findall(r"[a-z0-9]+", value.lower()) if len(word) > 2}


def retrieve_tables(question, schema, limit=3):
    """Rank tables by name and column overlap, retaining stable ties."""
    if limit < 1:
        raise ValueError("limit must be positive")
    terms = tokens(question)
    scored = []
    for name, columns in schema.items():
        score = 2 * len(terms & tokens(name))
        score += len(terms & tokens(" ".join(columns)))
        scored.append((name, score))
    return sorted(scored, key=lambda item: (-item[1], item[0]))[:limit]
