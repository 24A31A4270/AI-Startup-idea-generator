"""
models/train_model.py
Trains a Random Forest classifier on a dummy startup dataset.
Run this once to generate startup_model.pkl used by the Flask backend.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score
import pickle
import os

# ── Reproducibility ──────────────────────────────────────────────────────────
np.random.seed(42)
N = 2000  # Number of synthetic startup records

# ── Feature generation ───────────────────────────────────────────────────────
# Each feature is scored 1–10; higher = better (except competition = higher is worse)
problem_clarity   = np.random.randint(1, 11, N)   # How well-defined the problem is
product_uniqueness= np.random.randint(1, 11, N)   # Differentiation from competitors
market_size       = np.random.randint(1, 11, N)   # TAM/SAM size
team_experience   = np.random.randint(1, 11, N)   # Founding team experience
funding_access    = np.random.randint(1, 11, N)   # Access to capital
competition_level = np.random.randint(1, 11, N)   # Competition intensity (inverse)
execution_speed   = np.random.randint(1, 11, N)   # Ability to ship fast
customer_traction = np.random.randint(1, 11, N)   # Early traction / validation

# ── Label generation (realistic weighted formula) ────────────────────────────
# Success = weighted combination of features with some noise
raw_score = (
    problem_clarity    * 0.18 +
    product_uniqueness * 0.15 +
    market_size        * 0.17 +
    team_experience    * 0.20 +
    funding_access     * 0.08 +
    (11 - competition_level) * 0.08 +  # inverse: lower competition = better
    execution_speed    * 0.07 +
    customer_traction  * 0.12 +
    np.random.normal(0, 0.5, N)        # noise
)

# Normalise to 0–1 and threshold at 0.5 for binary success label
raw_norm = (raw_score - raw_score.min()) / (raw_score.max() - raw_score.min())
success = (raw_norm >= 0.50).astype(int)

# ── Assemble DataFrame ───────────────────────────────────────────────────────
df = pd.DataFrame({
    "problem_clarity":    problem_clarity,
    "product_uniqueness": product_uniqueness,
    "market_size":        market_size,
    "team_experience":    team_experience,
    "funding_access":     funding_access,
    "competition_level":  competition_level,
    "execution_speed":    execution_speed,
    "customer_traction":  customer_traction,
    "success":            success
})

print(f"Dataset shape  : {df.shape}")
print(f"Success rate   : {df['success'].mean():.1%}")
print(df.describe().round(2))

# ── Train / test split ───────────────────────────────────────────────────────
X = df.drop("success", axis=1)
y = df["success"]
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# ── Model pipeline ───────────────────────────────────────────────────────────
pipeline = Pipeline([
    ("scaler", StandardScaler()),
    ("model",  RandomForestClassifier(
        n_estimators=150,
        max_depth=8,
        min_samples_leaf=5,
        random_state=42,
        n_jobs=-1
    ))
])

pipeline.fit(X_train, y_train)
y_pred = pipeline.predict(X_test)
acc = accuracy_score(y_test, y_pred)
print(f"\nModel accuracy : {acc:.1%}")

# Feature importance
feat_names = X.columns.tolist()
importances = pipeline.named_steps["model"].feature_importances_
sorted_idx  = np.argsort(importances)[::-1]
print("\nFeature importances:")
for i in sorted_idx:
    print(f"  {feat_names[i]:<22} {importances[i]:.3f}")

# ── Save artefacts ───────────────────────────────────────────────────────────
output_dir  = os.path.dirname(__file__)
model_path  = os.path.join(output_dir, "startup_model.pkl")
dataset_path= os.path.join(output_dir, "startup_data.csv")

with open(model_path, "wb") as f:
    pickle.dump(pipeline, f)

df.to_csv(dataset_path, index=False)

print(f"\n✅  Model saved  → {model_path}")
print(f"✅  Dataset saved→ {dataset_path}")
