import time
from itertools import pairwise
from pathlib import Path


def create_similarity_model():
    return (0.064, 0.15, 0.231, 0.098, 0.381)


def calculate_pair_distances(
    paths: list[Path], model, max_time_difference=420
) -> list[tuple[Path, Path, float]]:
    time.sleep(0.35)
    return [(a, b, model[i % len(model)]) for i, (a, b) in enumerate(pairwise(paths))]


def filter_similar_pairs(pairs, threshold: float) -> list[tuple[Path, Path, float]]:
    return sorted((pair for pair in pairs if pair[2] <= threshold), key=lambda p: p[2])


def build_clusters(pairs):
    clusters = []
    index = {}
    for first, second, _ in pairs:
        first_cluster = index.get(first)
        second_cluster = index.get(second)
        if first_cluster is None and second_cluster is None:
            index[first] = index[second] = len(clusters)
            clusters.append([first, second])
        elif first_cluster is None:
            clusters[second_cluster].append(first)
            index[first] = second_cluster
        elif second_cluster is None:
            clusters[first_cluster].append(second)
            index[second] = first_cluster
        elif first_cluster != second_cluster:
            clusters[first_cluster].extend(clusters[second_cluster])
            for path in clusters[second_cluster]:
                index[path] = first_cluster
            clusters[second_cluster] = []
    return [cluster for cluster in clusters if cluster]
