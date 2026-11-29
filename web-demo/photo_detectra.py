"""Use the same Detectra inference as the published local benchmark."""

from pathlib import Path
from threading import Lock
import os

from run_detector import detectra_predictor


_lock = Lock()
_predict = None


def classify_photo(path):
    global _predict
    with _lock:
        if _predict is None:
            weights = Path(os.environ["PHOTO_DETECTRA_ROOT"])
            threads = int(os.getenv("PHOTO_CPU_THREADS", "3"))
            _predict = detectra_predictor(weights, threads)
        return _predict(path)
