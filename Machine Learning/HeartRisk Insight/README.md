# HeartRisk Insight

## 1. Project Overview

HeartRisk Insight is a machine learning project that predicts whether a patient has heart disease from 13 routine clinical measurements, so that higher-risk patients can be flagged for further tests earlier. It follows a structured data science process, from business understanding and data cleaning through model comparison, tuning, evaluation and interpretation, and compares training performance on a laptop, Google Colab and AWS SageMaker. The project is presented as a narrated slide walkthrough.

* **Use case:** Screening support that flags likely heart disease for follow-up
* **Intended audience:** Clinicians and healthcare analysts, as a tool to support doctors rather than replace them
* **Main technologies:** Python and scikit-learn (Pipeline, ColumnTransformer, RandomizedSearchCV, nine classifiers), pandas, Jupyter notebooks, Google Colab, AWS SageMaker notebook instance and Amazon S3

## 2. Business Problem & Objectives

### Problem

Heart disease needs to be found early, but not every patient can be sent for full tests. A screening model can help prioritise patients, but its most dangerous mistake is a missed sick patient (a false negative), who goes home without treatment. A false alarm only costs an extra check-up.

### Objectives

* Predict heart disease (1) or no heart disease (0) from routine measurements, as a binary classification task
* Use **recall for the disease class** as the main metric, so as few sick patients as possible are missed
* Also check precision and accuracy, so the model cannot score well simply by flagging everyone
* Compare several scikit-learn classifiers, tune the best one and select it on evidence
* Measure how training time differs between a laptop and two cloud platforms

## 3. Solution

The project uses the Kaggle Heart Disease dataset (Lapp, 2019), based on the UCI Heart Disease data.

### End-to-End Workflow

1. **Business understanding:** Define the problem, the task type and recall as the main metric.
2. **Data understanding:** The file has 1,025 rows, but 723 are exact duplicates, leaving **302 unique patients**. Duplicates are removed before splitting, so the same patient cannot appear in both the training and test sets. There are no missing values, and cholesterol outliers (up to 564) are kept as realistic.
3. **Exploratory data analysis:** The classes are fairly balanced (164 with disease, 138 without, 54% / 46%). The disease group shows higher maximum heart rate and lower ST depression, and features such as chest pain type, exang, ca and thal separate the groups. Their category codes do not rise in step with disease rate, so they are treated as categories.
4. **Data preparation:** A stratified 70/30 split gives 211 training and 91 test patients. A ColumnTransformer inside a Pipeline scales the numeric features, one-hot encodes the categorical features and keeps the binary ones, fitted on training data only. Feature engineering raised 5-fold CV accuracy for most models (for example, KNN from 0.58 to 0.82 and SVM from 0.60 to 0.80). Dropping the three weakest features lowered Logistic Regression CV recall (0.878 to 0.861), so all 13 features were kept.
5. **Modelling:** A baseline and eight classifiers were compared with 5-fold cross-validation. The baseline reaches recall 1.00 but accuracy only 0.54, because it calls everyone sick. **Logistic Regression** was chosen for the best CV accuracy (0.835) and CV F1 (0.854), and a tied best CV recall (0.878).
6. **Hyperparameter tuning:** RandomizedSearchCV, scored by recall, tested C (0.1, 1, 10) and class weight (None, balanced). The best setting was the default, C = 1 with no class weighting.
7. **Evaluation:** On the 91 test patients, the final model caught **45 of 49 sick patients (92% recall)**, with 85% precision (8 false alarms among 53 flagged) and 87% accuracy. Unnecessary referrals fell from 42 with the baseline to 8.
8. **Interpretation:** The largest feature weights are for chest pain type, ca, sex, exang and slope, which matches the EDA. Some directions are opposite to clinical expectations (for example, ca = 0 pushes towards disease), so the labels should be checked with a domain expert.
9. **Deployment readiness:** The final model is saved as a `.pkl` file and can be reloaded to predict unseen patients.
10. **Cloud comparison:** The same notebook, split and seed were run on a laptop, Google Colab and an AWS SageMaker notebook instance reading data from Amazon S3, with identical model scores.

## 4. Solution Architecture & Technologies

| Component | Role |
|---|---|
| **Python and pandas** | Data loading, cleaning and results tables |
| **scikit-learn** | Pipeline and ColumnTransformer preprocessing, nine classifiers, cross-validation, RandomizedSearchCV and evaluation metrics |
| **Classifiers compared** | Baseline (Dummy), Logistic Regression, Linear Discriminant Analysis, K-Nearest Neighbours, Gaussian Naive Bayes, Support Vector Machine, Decision Tree, Gradient Boosted Tree and Random Forest |
| **Jupyter notebook** | The development environment for the full workflow |
| **Laptop (i7-12700H, 20 threads, 16 GB)** | Local run, used as the speed reference |
| **Google Colab (Xeon 2.20 GHz, 2 threads, 13 GB)** | Cloud notebook run |
| **AWS SageMaker notebook instance (Xeon 2.50 GHz, 2 threads, 4 GB)** | Cloud notebook run, with the dataset read from an Amazon S3 bucket |
| **Saved model (`.pkl`)** | The trained final model, reloaded to predict new patients |

### Training time comparison

| Measured | Laptop | Google Colab | AWS (SageMaker) |
|---|---|---|---|
| Training (Section 6.1) | 16.07 s | 8.63 s | 7.37 s |
| Tuning (Section 7) | 2.10 s | 0.95 s | 0.98 s |
| Setup | One-time install (about 15 to 20 min) | Upload each session (about 5 min) | Lab, S3 and instance (about 10 to 15 min) |

Both cloud platforms trained about twice as fast as the laptop, even with only 2 threads. Each model trains on one CPU core at a time, so single-core speed matters more than the number of threads.

```mermaid
flowchart LR
    A[Kaggle heart.csv<br/>1,025 rows] --> B[Remove 723 duplicates<br/>302 patients]
    B --> C[Stratified 70/30 split]
    C --> D[Pipeline: scale, one-hot,<br/>keep binary]
    D --> E[Compare 9 models<br/>5-fold CV]
    E --> F[Tune Logistic Regression<br/>RandomizedSearchCV, recall]
    F --> G[Evaluate on 91 test patients<br/>recall 92%]
    G --> H[Save .pkl model]
```

## 5. Controls & Validation

* **Leakage prevention:** Exact duplicates are removed before splitting, and the preprocessing is fitted inside a Pipeline on training data only
* **Stratified split:** Training and test sets keep the same disease rate (about 54%)
* **Baseline comparison:** A Dummy model shows why recall cannot be used alone
* **Model selection by cross-validation:** The model is chosen on 5-fold CV results, not on the small test set. KNN scored slightly higher on the test set, but that difference is only 2 to 3 patients.
* **Recall-focused tuning:** RandomizedSearchCV is scored by recall, matching the business priority
* **Multiple metrics:** Recall, precision, accuracy and the confusion matrix are reported together
* **Reproducibility:** The same notebook, split and seed give identical scores on all three platforms
* **Human-in-the-loop:** The model is positioned to support doctors, and unexpected feature directions are flagged for review by a domain expert

## 6. Business Value

* **Patient safety:** The model catches 92% of sick patients in the test set, keeping missed cases low
* **Fewer unnecessary referrals:** Referrals drop from 42 with the baseline to 8, saving clinical time
* **Trustworthy results:** Clean data, leakage prevention and cross-validation give honest, defensible scores
* **Explainability:** A linear model with clear feature weights is easy to explain to clinicians and quick to deploy
* **Informed infrastructure choices:** The cloud comparison shows the speed, setup and cost trade-offs of each platform, including the need for PDPA approval before using real patient data

## 7. Skills Demonstrated

* Business understanding and metric selection for a healthcare use case
* Data quality checks, including duplicate detection and leakage prevention
* Exploratory data analysis and feature type decisions
* Feature engineering with scikit-learn Pipeline and ColumnTransformer
* Model comparison with cross-validation across nine classifiers
* Hyperparameter tuning with RandomizedSearchCV
* Model evaluation with recall, precision, accuracy and confusion matrices
* Model interpretation using feature weights
* Cloud computing with Google Colab, AWS SageMaker and Amazon S3
* Presenting technical results as a clear, evidence-based story

## 8. Future Enhancements

The following are **potential future enhancements**, not existing functionality:

* **Prediction app:** Build a simple app on top of the saved model so a user can enter a patient's measurements and get a risk prediction
* **Threshold tuning:** Adjust the decision threshold to trade a little precision for even higher recall
* **Validate the labels:** Confirm the feature encodings with a domain expert, since some directions (such as ca = 0) oppose clinical expectations
* **More data:** Test the model on a larger or external dataset, since 302 patients and a 91-patient test set are small
* **Pin library versions:** Record the scikit-learn version with the saved model, so it reloads reliably on any machine
* **Tidy the slides:** Slides 11 and 12 are both numbered as section 10

---

## Final Summary

HeartRisk Insight is a Python and scikit-learn project that predicts heart disease from 13 routine clinical measurements to flag higher-risk patients earlier. After removing 723 duplicate rows, nine models were compared with cross-validation, and a tuned Logistic Regression caught 45 of 49 sick test patients (92% recall) with 85% precision. The same notebook ran on a laptop, Google Colab and AWS SageMaker, where the cloud trained about twice as fast.
