#!/usr/bin/env python3
"""
Offline Vector Cosine Similarity Engine for Waybar News Daemon.
Provides 0-cost, 0-latency offline semantic deduplication and prior incident matching.
"""
import re
import math
from collections import Counter

def extract_semantic_features(text):
    if not text:
        return []
    words = [w.lower() for w in re.findall(r'\w+', text)]
    features = list(words)
    # Add word bigrams
    for i in range(len(words) - 1):
        features.append(f"{words[i]} {words[i+1]}")
    # Domain entity tokens (numbers, incident keywords)
    key_tokens = [
        w for w in words 
        if w.isdigit() or w in [
            "bus", "gorge", "killed", "injured", "accident", "overturns", "dead", "police", 
            "school", "martyr", "landslide", "census", "snowfall", "flood", "fire"
        ]
    ]
    for k in key_tokens:
        features.extend([k, k, k])
    return features

def compute_tf_vector(features):
    counts = Counter(features)
    total = sum(counts.values()) or 1.0
    return {k: v / total for k, v in counts.items()}

def cosine_similarity(v1, v2):
    if not v1 or not v2:
        return 0.0
    intersection = set(v1.keys()) & set(v2.keys())
    numerator = sum([v1[x] * v2[x] for x in intersection])
    sum1 = sum([v1[x] ** 2 for x in v1.keys()])
    sum2 = sum([v2[x] ** 2 for x in v2.keys()])
    denominator = math.sqrt(sum1) * math.sqrt(sum2)
    if not denominator:
        return 0.0
    return numerator / denominator

def semantic_similarity(text1, text2):
    v1 = compute_tf_vector(extract_semantic_features(text1))
    v2 = compute_tf_vector(extract_semantic_features(text2))
    return cosine_similarity(v1, v2)

def vector_deduplicate(items, threshold=0.35):
    """Clusters candidate items offline using vector cosine similarity."""
    if not items:
        return []

    vectors = [
        compute_tf_vector(extract_semantic_features(f"{item.get('title', '')} {item.get('raw_text', '')[:300]}"))
        for item in items
    ]

    surviving = []
    used_indices = set()

    for idx, item in enumerate(items):
        if idx in used_indices:
            continue
        
        cluster_indices = [idx]
        for other_idx in range(idx + 1, len(items)):
            if other_idx not in used_indices:
                sim = cosine_similarity(vectors[idx], vectors[other_idx])
                if sim >= threshold:
                    cluster_indices.append(other_idx)

        best_idx = idx
        for c_idx in cluster_indices:
            if items[c_idx].get("source_type") == "official":
                best_idx = c_idx
                break

        used_indices.update(cluster_indices)
        surviving.append({"item": items[best_idx], "cluster_size": len(cluster_indices)})

    return surviving

def find_vector_prior_incident(target_item, cached_items, threshold=0.30):
    """Finds matching prior incident in database cache using vector similarity."""
    target_text = f"{target_item.get('title', '')} {target_item.get('raw_text', '')} {target_item.get('narrative_text', '')}"
    target_v = compute_tf_vector(extract_semantic_features(target_text))

    best_match = None
    best_sim = 0.0

    for item in cached_items:
        if item.get("id") == target_item.get("id"):
            continue
        item_text = f"{item.get('title', '')} {item.get('short_text', '')} {item.get('raw_text', '')}"
        item_v = compute_tf_vector(extract_semantic_features(item_text))
        sim = cosine_similarity(target_v, item_v)
        if sim > best_sim and sim >= threshold:
            best_sim = sim
            best_match = item

    if best_match:
        print(f"[VectorDedupe] Vector match found (similarity={best_sim:.3f}): {best_match.get('short_text')}")
        return best_match

    return None
