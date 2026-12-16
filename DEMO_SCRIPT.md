# Guided Budget Builder — 3-Minute University Presentation Script

**Course**: Financial Analysis, Automation and AI  
**Time Limit**: 3 minutes (180 seconds)  
**Presenters**: Finance Students (pair programming with AI assistant)  
**Key Props**: Browser showing `http://localhost:8501`, Excel showing exported handoff file.

---

### [0:00 - 0:35] Slide 1 / Context: The Problem with Traditional Budgeting
> *"Good morning professor and fellow students. Every autumn, multinational companies kick off their annual budgeting cycle. In practice, operational managers—like IT, marketing, or facility leads—are handed massive spreadsheets with hundreds of rows.*  
> *They spend weeks manually copying and pasting last year's figures, making row-by-row updates, and accidentally breaking formulas. Worse, company-wide contracts like Microsoft 365 get duplicated or misallocated across dozens of cost centers.*  
> *Our project, the **Guided Budget Builder**, tests whether a structured, AI-assisted review workflow can cut budget-owner review time without introducing financial calculation errors."*

---

### [0:35 - 1:15] Demo Part 1: Strategic Decisions Instead of Row-by-Row Editing
*(Switch screen to Streamlit App: `http://localhost:8501`)*

> *"Here is our application, loaded with our multinational dataset of 900 budget lines across 30 locations and 11 currencies. We log in as Emma Laurent, IT Operations Manager.*  
> *Instead of confronting 900 rows, Emma is guided through high-level business decisions:*
> 1. *First, **Locations**: We confirm which sites operate next year. When a site like Lyon is closed, our system doesn't naively zero out all costs. It retains existing multi-year contracts and flags them as commitments for Finance.*
> 2. *Second, **Legal Entities**: We verify contracting entities. If Emma moves a site to another legal entity, the app automatically invalidates dependent subscription totals to prevent duplicate licence purchasing.*
> 3. *Third, **Enterprise Subscriptions**: Look at Microsoft 365 E3. It spans Paris Headquarters, Paris Regional, and Toulouse. Emma decides **once** for the whole company: 500 licences at 29.87 EUR. The system calculates exactly **EUR 179,220.00** and uses the Largest Remainder Method to allocate it among sites to the exact penny with zero cent leakage."*

---

### [1:15 - 2:05] Demo Part 2: Honest AI & Supervised Learning
*(Click to Step 5: Add New Needs, then Tab 3: ML Model Evaluation)*

> *"Now, what happens when Emma needs a brand-new purchase?*  
> *Under 'Add New Needs', she types: `CrowdStrike: Falcon Complete endpoint protection annual subscription`.*  
> *Our scikit-learn TF-IDF and Logistic Regression model immediately suggests **Cybersecurity** with high confidence. Emma confirms it, and the app assigns a clean ID: `B27-NEW-00001`.*  
> *Under Tab 3, we show our academic ML evaluation:*
> - *On our synthetic demo data, random train-test splits scored an artificial 100% because descriptions repeated across sites.*
> - *To provide honest research evidence, we tested the model against 15 hand-authored real-world purchases with unseen suppliers. The ML classifier achieved **71.4% accuracy**, outperforming the keyword baseline of **50.0%**.*
> - *Ambiguous purchases are flagged as 'Uncertain'—ensuring that AI assists, but never overrides human accounting governance."*

---

### [2:05 - 2:45] Demo Part 3: The Finance Excel Handoff
*(Click Tab 4: Review & Excel Handoff, then click 'Download Excel Workbook' and open in Excel)*

> *"When Emma finishes, she changes her status to 'Ready for Finance review'—our application strictly forbids labeling owner submissions as 'Finance approved' before statutory sign-off.*  
> *With one click, she exports the official 4-tab Excel workbook:*
> 1. *`Reviewed Budget`: All 900 original rows preserved with their 85 columns, updated 2027 numbers, and audit notes. No double-counting.*
> 2. *`Subscription Decisions`: Exactly one summary row per company subscription group with confirmed licence quantities.*
> 3. *`Change Log`: A complete chronological audit trail of who changed what, when, and why.*
> 4. *`Open Questions`: A dedicated punch list of unresolved commitments and expiring contracts for the FP&A team.*
> *Finance can immediately add statutory tax mappings and formulas without cleaning dirty inputs."*

---

### [2:45 - 3:00] Conclusion & Takeaway
> *"To conclude: All 34 automated financial and acceptance tests pass. Local persistence in SQLite ensures progress is saved across sessions. Our beta proves that pairing domain-specific financial rules with lightweight supervised learning turns an error-prone spreadsheet chore into a fast, auditable operational review.*  
> *Thank you, and we welcome your questions!"*
