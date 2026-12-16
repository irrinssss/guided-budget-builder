# Guided Budget Builder (2027 Planning Beta)

> **Course Project**: Financial Analysis, Automation and AI  
> **Target Users**: Operational Budget Owners (IT Managers, Field Support, Marketing leads)  
> **Output Deliverable**: Functioning web application with audited local persistence, tested financial engine, evaluated ML component, and 4-sheet Finance Excel handoff.

---

## 1. Quick Start & Setup Instructions

### Prerequisites
- Python 3.10, 3.11, or 3.12 installed on your system.

### Installation
From the project folder, install the required dependencies:
```bash
pip install -r requirements.txt
```

### Launch the Application
Double-click [`launch_app.bat`](file:///c:/Users/Acer/Desktop/GuidedBudgetBuilder/launch_app.bat) on Windows, or start the interactive Streamlit portal from PowerShell:
```powershell
& "C:\Users\Acer\AppData\Local\Programs\Python\Python312\python.exe" -m streamlit run app.py
```
Open your browser to `http://localhost:8501`.

### Run Automated Test Suite
Run all 38 automated unit and acceptance tests covering financial math, FP&A risk diagnostics, data validation, persistence, ML, and Excel exports:
```powershell
& "C:\Users\Acer\AppData\Local\Programs\Python\Python312\python.exe" -m pytest
```

### Reproduce ML Evaluation Benchmark
Run the machine learning evaluation comparing TF-IDF + Logistic Regression against the keyword baseline:
```bash
python train_and_evaluate_ml.py
```

---

## 2. Research Questions Addressed

1. **Main Research Question**:
   *Can an AI-assisted guided budgeting workflow reduce budget-owner review time without increasing material errors, compared with the current Excel-based budget update process?*
   - **Answer & Evidence**: Instead of asking non-specialist budget owners to manually edit 900 individual spreadsheet rows, this application groups decisions hierarchically (by location, legal entity, and company subscription group). A single company-level licence decision propagates to linked sites automatically. Invalidation cascades prevent duplicate licenses or orphan commitments when sites close or change entities.

2. **Supporting ML Question**:
   *Can a text-classification model suggest cost categories for new purchases more accurately than simple keyword-based rules?*
   - **Answer & Evidence**: On synthetic template data, both models score high due to repeated phrasing across locations. However, on **novel, differently-worded real-world procurement cases**, the supervised TF-IDF + Logistic Regression model achieves **71.4% accuracy** compared to **50.0%** for the keyword baseline. Low-confidence predictions (< 35% probability) are flagged as *Uncertain* for mandatory human confirmation.

---

## 3. Architecture & File Overview (Plain English)

| File | Purpose in Plain English |
|---|---|
| [`app.py`](file:///c:/Users/Acer/Desktop/GuidedBudgetBuilder/app.py) | **User Interface**: Bright, modern 5-tab Streamlit portal with guided stage navigation, Back/Save Draft/Next controls, FP&A Risk Radar, ML benchmark, and Excel/JSON exports. |
| [`budget_intelligence.py`](file:///c:/Users/Acer/Desktop/GuidedBudgetBuilder/budget_intelligence.py) | **FP&A Intelligence Engine**: Detects auto-renewal notice traps, 2026 forecast overruns, partial-year annualization jumps, one-off zombie spend, site-closure stranded costs, and computes the currency-separated 2026 → 2027 budget bridge. |
| [`calc_engine.py`](file:///c:/Users/Acer/Desktop/GuidedBudgetBuilder/calc_engine.py) | **Financial Calculations**: Pure Python engine using `decimal.Decimal` with 2-decimal half-up rounding. Implements all 5 budget rules, group consistency checks, and the Largest Remainder Method for penny-perfect allocation. |
| [`data_loader.py`](file:///c:/Users/Acer/Desktop/GuidedBudgetBuilder/data_loader.py) | **Data Ingestion**: Reads and validates the 85-column CSV, computes SHA-256 fingerprint, checks mandatory fields, and preserves blanks vs zeroes. |
| [`db_store.py`](file:///c:/Users/Acer/Desktop/GuidedBudgetBuilder/db_store.py) | **Local Persistence**: SQLite database (`guided_budget.db`) that saves decisions, drafts, entity updates, and audit trails. Scoped to the dataset fingerprint. |
| [`ml_categorizer.py`](file:///c:/Users/Acer/Desktop/GuidedBudgetBuilder/ml_categorizer.py) | **Machine Learning**: Supervised classifier (TF-IDF + Logistic Regression) suggesting cost categories for new items, plus rule-based baseline and evaluation fixtures. |
| [`export_excel.py`](file:///c:/Users/Acer/Desktop/GuidedBudgetBuilder/export_excel.py) | **Finance Excel Handoff**: Formats and exports the 4-sheet `.xlsx` workbook (Reviewed Budget, Subscription Decisions, Change Log, Open Questions). |
| [`train_and_evaluate_ml.py`](file:///c:/Users/Acer/Desktop/GuidedBudgetBuilder/train_and_evaluate_ml.py) | **Model Evaluation Script**: Generates performance benchmarks and exports `MODEL_CARD.md`. |
| [`MODEL_CARD.md`](file:///c:/Users/Acer/Desktop/GuidedBudgetBuilder/MODEL_CARD.md) | **Model Card**: Transparent documentation of model architecture, split strategies, error cases, and synthetic data limitations. |

---

## 4. Key Financial Rules & Policies

1. **Exact Penny Conservation (Largest Remainder Method)**:
   When allocating an enterprise subscription total (e.g. EUR 179,220.00) across offices, fractional cents are distributed deterministically so the sum of row allocations equals the company group total to the exact cent. Zero penny loss.
2. **Multi-Currency Isolation**:
   The dataset contains 11 currencies (`EUR`, `GBP`, `PLN`, `USD`, etc.). Currencies are never summed together into an unlabelled grand total.
3. **Contractor Working Days**:
   Contractor daily rates are multiplied strictly by confirmed **working billable days** (typically ~165-210 days/year), never by 365 calendar days.
4. **Site Closure Commitments**:
   Closing a location does not quietly erase rows or zero out commitments. Multi-year contracts, shared cloud services, and notice liabilities are retained and flagged for Finance review.
5. **No Double Counting in Handoff**:
   The *Reviewed Budget* sheet contains only the allocated row amounts. The *Subscription Decisions* sheet contains the company group totals. They are kept in separate tabs to prevent Finance from accidentally double-counting.
