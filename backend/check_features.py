import torch

from app.services.inference.model_loader import load_cv_bundle


bundle = load_cv_bundle()
model = bundle.model

model.eval()

x = torch.randn(1, 3, 224, 224)

with torch.no_grad():
    feature_map = model.features(x)
    feature_vector = torch.nn.functional.adaptive_avg_pool2d(
        feature_map,
        (1, 1),
    ).flatten(1)

print("Feature map:", tuple(feature_map.shape))
print("Feature vector:", tuple(feature_vector.shape))
print("Classifier input:", model.classifier[1].in_features)