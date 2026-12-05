# M.O.R.T.A.L.

**Mortgage Outcome Risk & Transparency Analysis through Learning**

Can public data tell you whether a mortgage application will be denied? I built a model that predicts denials for Massachusetts home loans using only what the federal HMDA register records at the moment someone applies. Then I measured where it works, where it can't, and who it gets wrong.

**[Try the live app →](https://mortal-mortgage.streamlit.app)** · [Full report (PDF)](report/Mortal-Final-Report.pdf) · [Slides (PDF)](report/Mortal-Presentation.pdf) · [Notebooks](notebooks/)

<p align="center"><a href="https://mortal-mortgage.streamlit.app"><img src="app/preview.png" width="760" alt="The app scoring a cash-out refinance: a debt-to-income ratio above 60% pushes the denial score to 95%"></a></p>

## Results

I trained on **159,998 applications from 2024** and tested once on **175,994 from 2025**, a year the model never saw. That is how a lender would actually use it, and it's a harder test than a random split.

| | 2025 test |
|---|---|
| ROC-AUC | **0.903** |
| PR-AUC | **0.809** (a no-skill model scores 0.199) |
| Precision / recall at the cut-off chosen on 2024 | 0.79 / 0.66 |
| Debt-to-income denials caught | **89%** |
| Credit-history denials caught | **53%** |

The last two rows are the point of the project. HMDA leaves out the credit score, so I used the denial reasons lenders report (never as model inputs) to measure exactly what that missing column costs.

## What made it interesting

**1. A fake 0.9999.** Many HMDA columns are only filled in after the lender decides, such as the interest rate, closing costs and who bought the loan. With them, the same model scores 0.9999 ROC-AUC, and the interest rate alone accounts for 84% of its split gain. I tested every column against the outcome, which also turned up two less obvious leaks: pre-approval requests are 0% denied because of how the data is filtered, and one "not applicable" code is 92% denied. All of them were removed.

<p align="center"><img src="figures/01_leakage_demo.png" width="720" alt="The same LightGBM model with and without post-decision columns"></p>

**2. "Missing" means two opposite things.** `Exempt` comes from small lenders who skip fields for everyone, and those applications are denied only 14% of the time. `NA` often means the lender stopped before ordering an appraisal: an NA property value means 65% denied. That second signal is partly a result of the decision, so my primary model refuses it. Dropping it cost only 0.0025 PR-AUC.

**3. Debt-to-income is published as text bands.** DTI arrives as `"20%-<30%"`, `"36"`, `">60%"` and so on. Decoding it properly was worth more than every hyperparameter search combined (+0.103 PR-AUC versus at most +0.007 from tuning).

**4. Risk is a cliff, not a line.** Denial rates sit around 10–15% for DTI between 36% and 49%, then jump to 86% above 60%. A logistic regression can only draw a slope through that; gradient-boosted trees draw the cliff. That is most of the 0.185 PR-AUC gap between them.

<p align="center"><img src="figures/03_nonlinearity_dti_cltv.png" width="760" alt="Observed denial rate versus model predictions across DTI and combined LTV"></p>

## Models

Six models, all tuned with 5-fold cross-validation on 2024 (PR-AUC), with decision thresholds picked on 2024 out-of-fold predictions and then frozen:

| Model | ROC-AUC | PR-AUC [95% CI] | F1 |
|---|---|---|---|
| **LightGBM (final)** | **0.903** | **0.809** [0.806, 0.812] | **0.718** |
| XGBoost | 0.903 | 0.808 [0.804, 0.811] | 0.717 |
| Random forest | 0.893 | 0.784 [0.780, 0.787] | 0.691 |
| Neural network (MLP) | 0.880 | 0.766 [0.762, 0.770] | 0.679 |
| Logistic regression | 0.829 | 0.624 [0.619, 0.630] | 0.578 |
| Always approve | 0.500 | 0.199 | 0.000 |

Intervals come from 1,000 paired bootstrap resamples of the test year. I chose the final model by its 2024 cross-validation score, before looking at 2025, and 2025 produced the same ranking. SMOTE-NC oversampling was 6.4× slower and slightly worse than simple class weighting.

## What the model can't see

<p align="center"><img src="figures/03_recall_by_denial_reason.png" width="720" alt="Share of 2025 denials caught, by the lender's stated reason"></p>

Denials for debt-to-income are easy, because DTI is in the data. Credit-history-only denials are 13% of all denials but 18% of the ones the model misses; they look like approvals on everything the public file shows. Collateral denials are hard for a related reason: they depend on the appraisal outcome, which HMDA doesn't publish either.

## Fairness

Race, ethnicity, sex and age are never model inputs, so I audited the outputs instead. The model flags Black applicants 1.82× as often as White applicants, while lenders actually denied them 1.88× as often. It mirrors the existing gap rather than widening it, but it doesn't remove it. Approved Black and Hispanic applicants are wrongly flagged about 1.3–1.5 points more often, and applicants over 74 about 6 points more often. Leaving protected attributes out isn't enough on its own: the model's inputs still predict minority status with AUC 0.83. Without credit scores, none of this proves discrimination. It describes how the model behaves.

## Repository

```
MORTAL/
├── notebooks/
│   ├── Mortal-EDA.ipynb          cleaning, leakage checks, EDA, feature engineering
│   ├── Mortal-Modeling.ipynb     pipelines, six models, tuning, thresholds, SMOTE-NC experiment
│   └── Mortal-Evaluation.ipynb   2025 test, bootstrap CIs, calibration, SHAP, fairness audit
├── app/                          Streamlit app, plus the script that rebuilds its model
├── report/                       final report and slides (PDF, Word, PowerPoint)
├── figures/                      every figure the notebooks produce
└── dataset_links.txt             where to download the data
```

## Running it

The data isn't in the repo (about 130 MB). Download the two Massachusetts files listed in [`dataset_links.txt`](dataset_links.txt) into this folder as `2024_state_MA.csv` and `2025_state_MA.csv`. Then:

```bash
pip install -r requirements.txt        # Python 3.11
# run the notebooks in order: Mortal-EDA → Mortal-Modeling → Mortal-Evaluation
```

Mortal-EDA takes about a minute, Mortal-Modeling about 55 minutes on a laptop, and Mortal-Evaluation about 3 minutes. Everything uses `random_state = 42`.

The app is live at **[mortal-mortgage.streamlit.app](https://mortal-mortgage.streamlit.app)**. To run it locally (it ships with its trained model, so this step doesn't need the data):

```bash
pip install -r app/requirements.txt
streamlit run app/app.py
```

`app/build_artifacts.py` rebuilds that model from the processed data and checks that it reproduces the reported 0.903 / 0.809.

## Data

FFIEC / CFPB Home Mortgage Disclosure Act data, Loan/Application Register, Massachusetts, 2024 and 2025, filtered to originated, approved-not-accepted and denied applications (action taken 1–3). [Data dictionary](https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields/).

Python, pandas, scikit-learn, LightGBM, XGBoost, imbalanced-learn, SHAP, Streamlit and Plotly.

Darshan Patil
