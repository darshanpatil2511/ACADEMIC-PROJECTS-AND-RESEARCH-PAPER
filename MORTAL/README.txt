INFO 6105 Data Science Engineering Methods — Final Project
M.O.R.T.A.L. — Mortgage Outcome Risk & Transparency Analysis through Learning
Author: Darshan Patil

CONTENTS
  report/Mortal-Final-Report.docx     Final report (MS Word)
  report/Mortal-Presentation.pptx     Presentation slides
  notebooks/Mortal-EDA.ipynb          Data cleaning, leakage, EDA, feature engineering
  notebooks/Mortal-Modeling.ipynb     Pipelines, 6 models, tuning, thresholds, SMOTE extra experiment
  notebooks/Mortal-Evaluation.ipynb   2025 test evaluation, SHAP, recall by denial reason, fairness
  figures/                            All figures produced by the notebooks
  dataset_links.txt                   Dataset download links (data not included)

HOW TO RUN
  1. Download the two CSV files (see dataset_links.txt) into the project root as
     2024_state_MA.csv and 2025_state_MA.csv.
  2. Python 3.11 with: pandas, numpy, scikit-learn 1.9, lightgbm, xgboost, imbalanced-learn,
     shap, matplotlib, seaborn, pyarrow, joblib, scipy (versions are printed in each notebook).
  3. Run the notebooks IN ORDER from the notebooks/ folder (Kernel > Restart & Run All):
       Mortal-EDA (~1 min) -> Mortal-Modeling (~50-55 min on an 8-core laptop) -> Mortal-Evaluation (~3 min)
     Notebook 1 writes data/processed/; Notebook 2 writes models/ and predictions; Notebook 3 reads both.
  All paths are relative; random_state = 42 throughout.
