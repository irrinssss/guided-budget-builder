# Model Card: New Purchase Cost Category Suggestion

## Course & Project Context
- **Course**: Financial Analysis, Automation and AI
- **Application**: Guided Budget Builder (Beta)
- **Primary Task**: Suggest the correct accounting Cost Category for newly added budget lines based solely on `Description` and `Supplier`.
- **Target Audience**: Non-specialist Budget Owners (IT operations, marketing, site leads).

---

## Model Details
- **Architecture**: scikit-learn `Pipeline([TfidfVectorizer, LogisticRegression])`
- **Features**: N-grams (1, 2) on combined string `Supplier + " " + Description`.
- **Target**: 10 accounting categories (e.g. Software licences, Cybersecurity, External contractors, etc.).
- **Strict Target Leakage Safeguard**: Category codes, subcategories, rule IDs, and template identifiers are excluded.

---

## Evaluation Results & Synthetic Data Limitations

### 1. The Synthetic Repetition Effect (Random Split vs. Grouped Split)
Our synthetic dataset contains 900 rows across 30 locations, repeating 30 purchase item templates.
- **Random 80/20 Split**:
  - ML Accuracy: **100.0%** (Macro F1: **1.000**)
  - Keyword Baseline: **74.4%**
  - *Academic Note*: A random split overstates performance because nearly identical descriptions appear in both train and test sets. It measures template recognition rather than true real-world generalisation.
- **Location-Grouped Split (Unseen Locations)**:
  - ML Accuracy: **100.0%** (Macro F1: **1.000**)

---

### 2. Novel Authored Real-World Test Fixtures
To evaluate out-of-distribution performance, we authored 15 realistic purchasing lines with brand-new suppliers and phrasings:
- **ML Accuracy on Novel Cases**: **71.4%**
- **Keyword Baseline Accuracy**: **50.0%**

### Notable Real-World Errors & Edge Cases
- **Hardware vs. Support**: Maintenance contracts with hardware vendors (e.g. HP 3-year repair warranty) are often predicted as *IT hardware* rather than *Maintenance and support* due to vendor name dominance.
- **Uncertain / Unsupported**: General office purchases (e.g. WeWork desk passes) have low confidence (< 35%) and are flagged as *Uncertain / Unsupported* for mandatory human confirmation.

---

## Ethical & Financial Safeguards
1. **Human-in-the-Loop**: The model only *suggests* a category. The budget owner must explicitly review and confirm the choice.
2. **No Automated Accounting Entries**: The suggestion never posts to general ledgers without human review.
3. **No Phantom Confidence**: Probabilities reflect softmax classifier output, not certified legal or financial certainty.
