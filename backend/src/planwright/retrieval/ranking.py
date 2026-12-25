import re

import numpy as np

_WORD = re.compile(r"\w+")
_STOP_WORDS = frozenset(
    """a an and are as at be by can could did do does explain for from give how i if in is it its me my
    of on or say should so tell than that the their them then there these they this to was we were what
    when where which who why will with would you your about please add change make need want""".split()
)
# From the original reciprocal rank fusion paper (Cormack et al., 2009).
_RRF_K = 60


def build_fts_query(question: str) -> str | None:
    """Quoted terms joined with OR. Quoting stops user text from being read as FTS5 syntax."""
    terms = dict.fromkeys(word for word in _WORD.findall(question.lower()) if word not in _STOP_WORDS)
    return " OR ".join(f'"{term}"' for term in terms) or None


def fuse_rankings(*rankings: list[int]) -> list[int]:
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, item_id in enumerate(ranking, 1):
            scores[item_id] = scores.get(item_id, 0.0) + 1 / (_RRF_K + rank)
    return sorted(scores, key=scores.__getitem__, reverse=True)


def rank_by_similarity(query: list[float], stored: list[tuple[int, bytes]], limit: int) -> list[int]:
    if not stored:
        return []
    matrix = np.stack([np.frombuffer(vector, dtype=np.float32) for _, vector in stored])
    query_vector = np.asarray(query, dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1) * np.linalg.norm(query_vector)
    similarity = matrix @ query_vector / np.maximum(norms, 1e-9)
    return [stored[index][0] for index in np.argsort(-similarity)[:limit]]


def pack_vector(vector: list[float]) -> bytes:
    return np.asarray(vector, dtype=np.float32).tobytes()
