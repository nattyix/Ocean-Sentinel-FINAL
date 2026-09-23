from pathlib import Path
import csv
import statistics
import time

import requests


# ---------------------------------------------------------
# Ocean Sentinel — OOD Evaluation
# Tests external Places365 images through the real API
# ---------------------------------------------------------

ROOT = Path(__file__).resolve().parent
OOD_DIR = ROOT / ".." / "datasets" / "raw" / "ood_source"
OUTPUT_DIR = ROOT / "models" / "artifacts" / "cv" / "ood"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

API_URL = "http://localhost:8000/api/v1/predict/cv"

images = sorted(OOD_DIR.glob("*.jpg"))

if not images:
    raise RuntimeError(f"No OOD images found in: {OOD_DIR.resolve()}")

print("=" * 70)
print("Ocean Sentinel — External OOD Evaluation")
print("=" * 70)
print(f"OOD images found: {len(images)}")
print(f"API endpoint:     {API_URL}")
print()

# Check that the API is reachable before starting.
try:
    requests.get("http://localhost:8000/docs", timeout=5)
except Exception as exc:
    raise RuntimeError(
        "FastAPI is not reachable. Start the backend with "
        "'uvicorn app.main:app --reload' first."
    ) from exc

results = []

print("Running inference...")
print()

for index, image_path in enumerate(images, start=1):

    try:
        start = time.perf_counter()

        with image_path.open("rb") as image_file:
            response = requests.post(
                API_URL,
                files={
                    "file": (
                        image_path.name,
                        image_file,
                        "image/jpeg",
                    )
                },
                timeout=120,
            )

        elapsed_ms = (time.perf_counter() - start) * 1000

        response.raise_for_status()
        data = response.json()

        predicted_class = data.get(
            "predictedClass",
            data.get("predicted_class", "unknown"),
        )

        probability_distribution = data.get(
            "probabilityDistribution",
            data.get("probability_distribution", {}),
        )

        # Use the API confidence when available.
        # Otherwise derive it from the largest class probability.
        confidence = data.get("confidence")

        if confidence is None and probability_distribution:
            confidence = max(probability_distribution.values())

        confidence = float(confidence)

        results.append(
            {
                "image": image_path.name,
                "predicted_class": predicted_class,
                "confidence": confidence,
                "latency_ms": elapsed_ms,
                "beaufort_1": probability_distribution.get(
                    "beaufort_1", 0
                ),
                "beaufort_2": probability_distribution.get(
                    "beaufort_2", 0
                ),
                "beaufort_3": probability_distribution.get(
                    "beaufort_3", 0
                ),
                "beaufort_4": probability_distribution.get(
                    "beaufort_4", 0
                ),
            }
        )

        print(
            f"[{index:03d}/{len(images)}] "
            f"{image_path.name} -> "
            f"{predicted_class} "
            f"({confidence * 100:.2f}%)"
        )

    except Exception as exc:
        print(
            f"[{index:03d}/{len(images)}] "
            f"{image_path.name} -> ERROR: {exc}"
        )


if not results:
    raise RuntimeError("No successful OOD predictions were produced.")


# ---------------------------------------------------------
# Save per-image results
# ---------------------------------------------------------

csv_path = OUTPUT_DIR / "ood_predictions.csv"

fieldnames = list(results[0].keys())

with csv_path.open(
    "w",
    newline="",
    encoding="utf-8",
) as csv_file:

    writer = csv.DictWriter(
        csv_file,
        fieldnames=fieldnames,
    )

    writer.writeheader()
    writer.writerows(results)


# ---------------------------------------------------------
# Aggregate statistics
# ---------------------------------------------------------

confidences = [
    result["confidence"]
    for result in results
]

average_confidence = statistics.mean(confidences)
minimum_confidence = min(confidences)
maximum_confidence = max(confidences)

over_50 = sum(c >= 0.50 for c in confidences)
over_70 = sum(c >= 0.70 for c in confidences)
over_90 = sum(c >= 0.90 for c in confidences)
over_95 = sum(c >= 0.95 for c in confidences)
over_99 = sum(c >= 0.99 for c in confidences)

class_counts = {}

for result in results:
    predicted = result["predicted_class"]
    class_counts[predicted] = class_counts.get(predicted, 0) + 1


# ---------------------------------------------------------
# Print final report
# ---------------------------------------------------------

print()
print("=" * 70)
print("OOD EVALUATION RESULTS")
print("=" * 70)

print(f"Successful predictions: {len(results)}/{len(images)}")

print()
print("Confidence statistics:")
print(f"  Average:  {average_confidence * 100:.2f}%")
print(f"  Minimum:  {minimum_confidence * 100:.2f}%")
print(f"  Maximum:  {maximum_confidence * 100:.2f}%")

print()
print("High-confidence OOD predictions:")
print(
    f"  >= 50%: {over_50}/{len(results)} "
    f"({over_50 / len(results) * 100:.1f}%)"
)
print(
    f"  >= 70%: {over_70}/{len(results)} "
    f"({over_70 / len(results) * 100:.1f}%)"
)
print(
    f"  >= 90%: {over_90}/{len(results)} "
    f"({over_90 / len(results) * 100:.1f}%)"
)
print(
    f"  >= 95%: {over_95}/{len(results)} "
    f"({over_95 / len(results) * 100:.1f}%)"
)
print(
    f"  >= 99%: {over_99}/{len(results)} "
    f"({over_99 / len(results) * 100:.1f}%)"
)

print()
print("Predicted-class distribution:")

for class_name, count in sorted(class_counts.items()):
    print(
        f"  {class_name}: {count} "
        f"({count / len(results) * 100:.1f}%)"
    )

print()
print(f"Results CSV: {csv_path.resolve()}")
print("=" * 70)