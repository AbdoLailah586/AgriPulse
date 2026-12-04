from dataclasses import dataclass


@dataclass(frozen=True)
class Prediction:
    label: str                       # a class name, or "uncertain"
    confidence: float
    probabilities: dict[str, float]
    positive_probability: float
