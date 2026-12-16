# Known Limitations & Academic Boundary Conditions

This document highlights known operational and methodological limitations of the **Guided Budget Builder (Beta)**, prepared for university evaluation in *Financial Analysis, Automation and AI*.

---

## 1. Machine Learning & Synthetic Data Limitations

### 1.1 Synthetic Template Leakage
- **Observation**: The 900 demo rows were synthesized by repeating 30 purchase item templates across 30 locations.
- **Limitation**: A random 80/20 train/test split achieves 100% accuracy because the classifier simply memorizes the repeated template phrasing (e.g. *"reserved virtual compute instances"*).
- **Mitigation Taken**: We explicitly identified this limitation in [`MODEL_CARD.md`](file:///c:/Users/Acer/Desktop/GuidedBudgetBuilder/MODEL_CARD.md) and evaluated the model against a separate set of 15 hand-authored real-world procurement cases with novel suppliers (scoring 71.4% vs 50.0% for keyword baseline).

### 1.2 Training Class Balance & Single-Item Categories
- **Observation**: Certain categories, such as *Training and miscellaneous*, contain only 1 synthetic item template (30 lines across 30 locations).
- **Limitation**: In a strict template-based group split, that class cannot be evaluated on an unseen fold if the training fold contains zero examples of the class.

---

## 2. Financial Modeling Limitations

### 2.1 Calendar Month Assumption vs. Mid-Month Proration
- **Observation**: The subscription and recurring service formulas assume full calendar months (1 to 12 months).
- **Limitation**: If a site closes mid-month (e.g. October 18th), commercial software vendors use varying proration policies (day-count fraction, 30/360, or full-month billing).
- **Recommendation**: Finance teams must specify a documented statutory proration convention before automating mid-month pro-rata calculations.

### 2.2 Foreign Exchange (FX) and Currency Translation
- **Observation**: The dataset contains 11 distinct currencies (`EUR`, `GBP`, `PLN`, `USD`, `SEK`, `CHF`, `SGD`, `INR`, `JPY`, `AUD`, `AED`).
- **Limitation**: To maintain financial hygiene and prevent misleading aggregations, the application does not convert or sum cross-currency amounts into an unlabelled total.
- **Next Step**: Corporate FP&A should provide a unified planning FX rate table (e.g. 2027 Group Budget Rates) if consolidated reporting in a single currency (EUR) is required.

---

## 3. Operational & System Scope

### 3.1 Demonstration Filter vs. Enterprise Authentication
- **Observation**: The budget owner selector in the sidebar is a demonstration filter.
- **Limitation**: In a production enterprise deployment, this would be replaced with Single Sign-On (SSO / SAML / OAuth) connected to corporate Active Directory or Okta, restricting each manager to their own cost centers.

### 3.2 Finance Approval Boundary
- **Observation**: The application allows submissions to reach `Saved draft` and `Ready for Finance review`, but strictly disallows budget owners from marking their own submission as `Finance approved`.
- **Reasoning**: Final budget sign-off is a statutory governance function reserved for corporate FP&A and the CFO organization.
