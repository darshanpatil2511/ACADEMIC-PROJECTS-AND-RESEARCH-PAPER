"""Rebuild the final LightGBM model and the small summary files the app reads.

Run once after Mortal-EDA.ipynb has written data/processed/:

    python app/build_artifacts.py

It refits the exact model selected in Mortal-Modeling.ipynb (STRICT features,
tuned hyperparameters, seed 42) on all 2024 applications, checks that it
reproduces the 2025 test scores reported in Mortal-Evaluation.ipynb, and writes:

    app/assets/lgbm_final.joblib    fitted preprocessing + LightGBM pipeline
    app/assets/app_meta.json        thresholds, form presets, lender profiles, labels
    app/assets/test_summary.json    2025 operating points, fairness and denial-reason counts

No application-level data is written, only the model and aggregate counts.
"""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap
from lightgbm import LGBMClassifier
from scipy.stats import loguniform, randint, uniform
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score, roc_curve
from sklearn.model_selection import ParameterSampler, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder, TargetEncoder

from labels import CODE_LABELS, COUNTY_NAMES, FEATURE_LABELS, REASONS

SEED = 42
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
OUT = Path(__file__).resolve().parent / "assets"
OUT.mkdir(exist_ok=True)

# ---------------------------------------------------------------- data (as in Mortal-Modeling §2)
spec = json.loads((DATA / "feature_spec.json").read_text())
NUM, CAT, HI, FLAGS = spec["numeric"], spec["categorical_low_card"], spec["categorical_high_card"], spec["binary_flags"]
NA_NUM = ["log_property_value", "loan_to_value_ratio", "loan_term", "dti_num"]
NA_FLAGS = ["miss_property_value", "miss_loan_term", "miss_loan_to_value_ratio", "miss_dti_num"]
STRICT = [f for f in NUM + CAT + HI + FLAGS if f not in NA_FLAGS]


def prep(df):
    df = df.copy()
    for c in CAT + HI:
        df[c] = df[c].astype(object).where(df[c].notna(), "missing").astype(str)
    return df


train = prep(pd.read_parquet(DATA / "train_2024.parquet"))
test = prep(pd.read_parquet(DATA / "test_2025.parquet"))
X_tr, y_tr = train[STRICT], train["y"].astype(int)
X_te, y_te = test[STRICT], test["y"].to_numpy()

# ---------------------------------------------------------------- model (as in Mortal-Modeling §3 and §7)
def preprocessor():
    na = [f for f in NUM if f in NA_NUM]
    rest = [f for f in NUM if f not in NA_NUM]
    return ColumnTransformer([
        ("na_num", SimpleImputer(strategy="most_frequent"), na),
        ("num", SimpleImputer(strategy="median"), rest),
        ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1), CAT),
        ("lei", TargetEncoder(target_type="binary", cv=StratifiedKFold(5, shuffle=True, random_state=SEED)), HI),
        ("flags", "passthrough", [f for f in FLAGS if f in STRICT]),
    ], remainder="drop", verbose_feature_names_out=False)


# Regenerate the randomized-search candidates exactly; candidate 8 was the best (CV PR-AUC 0.8388).
spw = float((y_tr == 0).sum() / (y_tr == 1).sum())
space = {"model__n_estimators": randint(300, 901), "model__learning_rate": loguniform(0.03, 0.1),
         "model__num_leaves": randint(15, 128), "model__min_child_samples": randint(20, 201),
         "model__subsample": uniform(0.6, 0.4), "model__colsample_bytree": uniform(0.5, 0.5),
         "model__reg_lambda": loguniform(1e-3, 10), "model__scale_pos_weight": [1.0, float(np.sqrt(spw)), spw]}
best = list(ParameterSampler(space, n_iter=10, random_state=SEED))[8]
params = {k.replace("model__", ""): v for k, v in best.items()}
assert params["n_estimators"] == 637 and params["num_leaves"] == 125 and round(params["learning_rate"], 4) == 0.0596, params

pipe = Pipeline([("pre", preprocessor()),
                 ("model", LGBMClassifier(**params, subsample_freq=1, n_jobs=4, random_state=SEED, verbose=-1))])

# Threshold: max-F1 on 2024 out-of-fold predictions (Mortal-Modeling §10)
oof = np.zeros(len(y_tr))
for a, b in StratifiedKFold(5, shuffle=True, random_state=SEED).split(X_tr, y_tr):
    oof[b] = clone(pipe).fit(X_tr.iloc[a], y_tr.iloc[a]).predict_proba(X_tr.iloc[b])[:, 1]
prec, rec, thr = precision_recall_curve(y_tr, oof)
f1 = 2 * prec[:-1] * rec[:-1] / np.clip(prec[:-1] + rec[:-1], 1e-12, None)
threshold = float(thr[int(np.nanargmax(f1))])
threshold_r80 = float(thr[np.where(rec[:-1] >= 0.80)[0][-1]])

pipe.fit(X_tr, y_tr)
p = pipe.predict_proba(X_te)[:, 1]
roc, ap = roc_auc_score(y_te, p), average_precision_score(y_te, p)
print(f"2025 test: ROC-AUC {roc:.4f}  PR-AUC {ap:.4f}  threshold {threshold:.4f}  recall-80 threshold {threshold_r80:.4f}")
assert abs(roc - 0.9032) < 5e-4 and abs(ap - 0.8089) < 5e-4, "does not reproduce the reported model"
joblib.dump(pipe, OUT / "lgbm_final.joblib", compress=3)

# ---------------------------------------------------------------- what-if form: presets and lender profiles
PRESETS = {
    "Conventional home purchase": (test.loan_purpose == "1") & (test.loan_type == "1") & (test.lien_status == "1"),
    "FHA home purchase": (test.loan_purpose == "1") & (test.loan_type == "2") & (test.lien_status == "1"),
    "Rate-and-term refinance": (test.loan_purpose == "31") & (test.lien_status == "1"),
    "Cash-out refinance": (test.loan_purpose == "32") & (test.lien_status == "1"),
    "Home-equity line of credit": (test.open_end_line_of_credit == "1"),
    "Home-improvement loan": (test.loan_purpose == "2") & (test.open_end_line_of_credit == "2"),
}
presets = {}
for name, mask in PRESETS.items():
    seg = test[mask]
    row = {c: (float(seg[c].median()) if c in NUM else str(seg[c].mode().iloc[0])) for c in STRICT if c not in FLAGS}
    row.update({c: int(seg[c].mode().iloc[0]) for c in FLAGS if c in STRICT})
    presets[name] = {
        "n_2025": int(len(seg)), "denial_rate_2025": float(seg.y.mean()),
        "background": row,
        "income_k": float(seg.income.median()), "loan_amount": float(seg.loan_amount.median()),
        "property_value": float(seg.property_value.median()),
    }

# Lenders with >= 1,000 applications in 2024, picked at the 15th / 50th / 85th percentile of their denial rate
vol = train.groupby("lei").agg(n=("y", "size"), rate=("y", "mean")).query("n >= 1000").sort_values("rate")
lenders = {}
for label, q in [("Low-denial lender", 0.15), ("Typical lender", 0.50), ("High-denial lender", 0.85)]:
    lei = vol.index[int(round(q * (len(vol) - 1)))]
    lenders[label] = {"lei": lei, "denial_rate_2024": float(vol.loc[lei, "rate"]), "applications_2024": int(vol.loc[lei, "n"]),
                      "log_lender_volume": float(np.log1p(vol.loc[lei, "n"]))}

# Observed 2025 denial rate at each reported DTI value (DTI is published in bands and single values)
dti_obs = test.groupby("dti_num").y.agg(["mean", "size"]).query("size >= 200")

# Global SHAP importance on the same stratified 10,000-application sample as Mortal-Evaluation §9
samp = test.groupby("y", group_keys=False).sample(frac=10000 / len(test), random_state=SEED).index
Xt = pipe[:-1].transform(X_te.loc[samp])
sv = shap.TreeExplainer(pipe[-1]).shap_values(Xt)
sv = sv[1] if isinstance(sv, list) else sv
names = pipe[:-1].get_feature_names_out()
imp = pd.Series(np.abs(sv).mean(axis=0), index=names).sort_values(ascending=False)
print("Top SHAP:", imp.head(4).round(3).to_dict())

meta = {
    "threshold": threshold, "threshold_recall80": threshold_r80,
    "base_rate_2024": float(y_tr.mean()), "base_rate_2025": float(y_te.mean()),
    "mean_score_2025": float(p.mean()),
    "loan_to_income_cap": float(spec["train_stats"]["cap_lti_train_p99_5"]),
    "presets": presets, "lenders": lenders,
    "counties": {c: COUNTY_NAMES[c] for c in sorted(test.county_code.unique()) if c in COUNTY_NAMES},
    "county_tracts": {c: {k: float(test.loc[test.county_code == c, k].median()) for k in NUM if k.startswith(("tract", "ffiec"))}
                      for c in COUNTY_NAMES},
    "dti_observed": {"dti": dti_obs.index.tolist(), "rate": dti_obs["mean"].round(4).tolist(), "n": dti_obs["size"].tolist()},
    "global_shap": {FEATURE_LABELS.get(k, k): round(float(v), 4) for k, v in imp.head(12).items()},
    "test_metrics": {"roc_auc": roc, "pr_auc": ap},
}
(OUT / "app_meta.json").write_text(json.dumps(meta, indent=1))

# ---------------------------------------------------------------- 2025 test summaries for the threshold explorer
GRID = np.unique(np.r_[np.round(np.arange(0.05, 0.951, 0.005), 3), round(threshold, 4), round(threshold_r80, 4)])


def caught(scores, grid=GRID):
    """Number of scores >= each threshold."""
    s = np.sort(scores)
    return (len(s) - np.searchsorted(s, grid, side="left")).tolist()


pos, neg = p[y_te == 1], p[y_te == 0]
fpr, tpr, _ = roc_curve(y_te, p)
pr_p, pr_r, _ = precision_recall_curve(y_te, p)
keep_roc = np.unique(np.linspace(0, len(fpr) - 1, 300).astype(int))
keep_pr = np.unique(np.linspace(0, len(pr_p) - 1, 300).astype(int))

# Fairness groups, pooled exactly as in Mortal-Evaluation §11 (groups under 500 applications omitted)
groups = {
    "Race": test.audit_derived_race.astype(object).replace({
        "Black or African American": "Black", "Race Not Available": "Not provided",
        "American Indian or Alaska Native": "Other minority", "Native Hawaiian or Other Pacific Islander": "Other minority",
        "2 or more minority races": "Other minority", "Free Form Text Only": np.nan}),
    "Ethnicity": test.audit_derived_ethnicity.astype(object).replace({
        "Not Hispanic or Latino": "Not Hispanic", "Hispanic or Latino": "Hispanic",
        "Ethnicity Not Available": "Not provided", "Free Form Text Only": np.nan}),
    "Sex": test.audit_derived_sex.astype(object).replace({"Sex Not Available": "Not provided"}),
    "Age": test.audit_applicant_age.astype(object).replace({"8888": "Not applicable"}),
}
fair = {}
for attr, g in groups.items():
    fair[attr] = {}
    for name, idx in g.groupby(g).groups.items():
        if len(idx) < 500:
            continue
        m = test.index.isin(idx)
        fair[attr][name] = {"n_pos": int(((y_te == 1) & m).sum()), "n_neg": int(((y_te == 0) & m).sum()),
                            "tp": caught(p[(y_te == 1) & m]), "fp": caught(p[(y_te == 0) & m])}

# Recall by denial reason, single-reason denials only (Mortal-Evaluation §10)
den = test[y_te == 1]
codes = den[[f"audit_denial_reason_{i}" for i in range(1, 5)]].astype(object)
single = codes.isin(list(REASONS)).sum(axis=1) == 1
reasons = {}
for code, label in REASONS.items():
    m = (single & (codes.iloc[:, 0] == code)).to_numpy()
    if m.sum() >= 100:
        reasons[label] = {"n": int(m.sum()), "caught": caught(p[y_te == 1][m])}

summary = {
    "grid": GRID.tolist(), "n_pos": int(len(pos)), "n_neg": int(len(neg)),
    "tp": caught(pos), "fp": caught(neg),
    "roc": {"fpr": fpr[keep_roc].round(4).tolist(), "tpr": tpr[keep_roc].round(4).tolist()},
    "pr": {"recall": pr_r[keep_pr].round(4).tolist(), "precision": pr_p[keep_pr].round(4).tolist()},
    "fairness": fair, "reasons": reasons,
}
(OUT / "test_summary.json").write_text(json.dumps(summary))
print("Wrote", sorted(f.name for f in OUT.iterdir()))
