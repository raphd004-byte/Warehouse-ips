"""Train and compare ML models on the fingerprint database."""
import os
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, ExtraTreesRegressor
from sklearn.model_selection import GroupShuffleSplit
from sklearn.neighbors import KNeighborsRegressor
from config import *

df = pd.read_csv(DATA_FILE)
X, y = df[AP_IDS].values, df[["x", "y"]].values
groups = df["x"].astype(str) + "_" + df["y"].astype(str)

# Hold out whole locations so the test measures generalisation to NEW places.
tr, te = next(GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42).split(X, y, groups))

models = {
    "kNN (k=5)": KNeighborsRegressor(n_neighbors=5, weights="distance"),
    "Random Forest": RandomForestRegressor(n_estimators=200, random_state=0, n_jobs=1),
    "Extra Trees": ExtraTreesRegressor(n_estimators=200, random_state=0, n_jobs=1),
}

best_name, best_err = None, 1e9
print(f"{'Model':16s} {'mean err (m)':>13s} {'RMSE (m)':>9s} {'90th pct (m)':>13s}")
for name, m in models.items():
    m.fit(X[tr], y[tr])
    e = np.linalg.norm(m.predict(X[te]) - y[te], axis=1)
    print(f"{name:16s} {e.mean():13.2f} {np.sqrt((e**2).mean()):9.2f} {np.percentile(e, 90):13.2f}")
    if e.mean() < best_err:
        best_name, best_err = name, e.mean()

best = models[best_name].fit(X, y)  # refit on ALL data for deployment
os.makedirs(MODEL_DIR, exist_ok=True)
joblib.dump(best, MODEL_FILE)
print(f"\nBest: {best_name}  -> saved to {MODEL_FILE}")
