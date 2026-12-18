# Idea: KetchupNet

## Problem statement

Ketchup quality screening still depends on trained sensory panels, which are slow to convene for routine batch checks. A model that predicts sensory scores from colour and chemistry measurements could screen batches before panel review.

## Proposed method

KetchupNet predicts sensory scores from colour measurements and chemical measurements of each sample. The baseline is PLSR (partial least squares regression), a standard chemometric method for food quality prediction.

## Contributions

1. A screening model that predicts ketchup sensory scores from colour and chemistry measurements.
2. A direct comparison against a PLSR baseline on the same test samples.

## Expected evidence

Lower MAE than PLSR on held-out samples supports the screening claim. Latency and additional baselines are future measurements, not current claims.
