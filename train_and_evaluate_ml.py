"""
Reproducible Script: Train and Evaluate Cost Category Suggestion ML Model
========================================================================
Outputs evaluation tables and exports MODEL_CARD.md.
"""

from ml_categorizer import run_full_ml_evaluation, generate_model_card, CategorizerService
import json

if __name__ == "__main__":
    print("Running honest evaluation of ML classifier vs Rule-based baseline...")
    res = run_full_ml_evaluation("IT_Budget_Demo_900_Lines_CLEANED.csv")

    r = res["random_split"]
    g = res["grouped_split"]
    f = res["authored_fixtures"]

    print("\n" + "="*60)
    print("1. SYNTHETIC TEMPLATE EVALUATION (900 Rows)")
    print("="*60)
    print(f"Random 80/20 Split:  ML Acc = {r['ml_accuracy']*100:.2f}%, F1 = {r['ml_macro_f1']:.3f} | Baseline Acc = {r['baseline_accuracy']*100:.2f}%")
    print(f"Location Group Split: ML Acc = {g['ml_accuracy']*100:.2f}%, F1 = {g['ml_macro_f1']:.3f}")

    print("\n" + "="*60)
    print("2. NOVEL AUTHORED TEST FIXTURES (Real-World Phrasings)")
    print("="*60)
    print(f"Novel Fixtures:       ML Acc = {f['ml_accuracy']*100:.2f}% | Baseline Acc = {f['baseline_accuracy']*100:.2f}%")
    print("\nSample Fixture Predictions:")
    for row in f["results"][:6]:
        match_str = "[OK]" if row["ml_match"] else "[MISMATCH]"
        print(f" - {row['supplier']} ({row['description'][:40]}...)")
        print(f"   Expected: {row['expected']} | Predicted: {row['ml_prediction']} {match_str}")

    print("\n" + "="*60)
    print("3. EXPORTING MODEL CARD")
    print("="*60)
    generate_model_card(res, "MODEL_CARD.md")
    print("Generated MODEL_CARD.md successfully.")

    # Initialize / save model file
    svc = CategorizerService()
    print("Trained and serialized categorizer service to categorizer_model.joblib.")
