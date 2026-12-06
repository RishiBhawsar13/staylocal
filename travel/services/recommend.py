"""Baseline recommender: cosine similarity between interest vector and listing-tag vector."""
from sklearn.metrics.pairwise import cosine_similarity


def tag_names(listing):
    return [t.name for t in listing.tags.all()]


def rank_activities(interests, listings):
    """Return [(listing, score)] with score > 0, best first.
    Tie-breakers (applied the same way every time): higher score, lower price, lower id."""
    if not interests:
        return []
    vocab = sorted(set(interests) | {t for l in listings for t in tag_names(l)})
    index = {t: i for i, t in enumerate(vocab)}

    def vec(tags):
        v = [0.0] * len(vocab)
        for t in tags:
            v[index[t]] = 1.0
        return v

    user = [vec(interests)]
    ranked = []
    for l in listings:
        tags = tag_names(l)
        if not tags:
            continue
        score = float(cosine_similarity(user, [vec(tags)])[0][0])
        if score > 0:
            ranked.append((l, round(score, 4)))
    ranked.sort(key=lambda p: (-p[1], p[0].price, p[0].pk))
    return ranked
