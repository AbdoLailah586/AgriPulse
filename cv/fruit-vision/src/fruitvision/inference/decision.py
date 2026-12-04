import math

from ..core.types import Prediction


def sigmoid(z: float) -> float:
    return 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))


def interpret(logit: float, classes: list[str], threshold: float, min_confidence: float) -> Prediction:
    p = sigmoid(logit)
    positive = p >= threshold
    confidence = p if positive else 1 - p
    label = classes[int(positive)] if confidence >= min_confidence else "uncertain"
    return Prediction(label, confidence, {classes[0]: 1 - p, classes[1]: p}, p)
