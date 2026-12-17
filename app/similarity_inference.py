from .backend import message
from .config import DISTANCE_SCALE, TIME_WINDOW_SECONDS


class SimilaritySearch:
    def __init__(self):
        self.reset()

    def reset(self):
        self.raw_pairs = None
        self.raw_generation = None

    def calculate(self, api, model, generation, paths, output):
        try:
            self.raw_pairs = api.calculate_pair_distances(
                paths, model, max_time_difference=TIME_WINDOW_SECONDS
            )
            self.raw_generation = generation
            output.send((generation, "calculated", None))
        except Exception as exc:
            self.reset()
            output.send((generation, "search_error", message(exc)))

    def filter(self, api, generation, payload, output):
        revision, threshold = payload
        try:
            if generation != self.raw_generation or self.raw_pairs is None:
                raise RuntimeError("Нет рассчитанных расстояний для этой папки")
            pairs = api.filter_similar_pairs(self.raw_pairs, threshold / DISTANCE_SCALE)
            clusters = api.build_clusters(pairs)
            output.send((generation, "clusters", (revision, clusters)))
        except Exception as exc:
            output.send((generation, "filter_error", (revision, message(exc))))
