
import os
import pandas as pd
import joblib

from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)

# ==========================================
# FLOOD RISK EARLY WARNING SYSTEM
# RANDOM FOREST MODEL TRAINING
# ==========================================

# 1. Define paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

PROCESSED_DIR = os.path.join(
    BASE_DIR, "dataset", "processed"
)

MODEL_DIR = os.path.join(BASE_DIR, "models")

os.makedirs(MODEL_DIR, exist_ok=True)

# 2. Load training and testing data
print("\nLoading processed datasets...")

X_train = pd.read_csv(
    os.path.join(PROCESSED_DIR, "X_train.csv")
)

X_test = pd.read_csv(
    os.path.join(PROCESSED_DIR, "X_test.csv")
)

y_train = pd.read_csv(
    os.path.join(PROCESSED_DIR, "y_train.csv")
)["flood_risk"]

y_test = pd.read_csv(
    os.path.join(PROCESSED_DIR, "y_test.csv")
)["flood_risk"]

print("Datasets loaded successfully!")

# 3. Create the Random Forest model
print("\nInitialising Random Forest Classifier...")

model = RandomForestClassifier(
    n_estimators=150,
    max_depth=12,
    random_state=42,
    class_weight="balanced"
)

# 4. Train the model
print("\nTraining the model...")

model.fit(X_train, y_train)

print("Model training completed!")

# 5. Make predictions
print("\nTesting the model...")

y_pred = model.predict(X_test)

# 6. Evaluate model performance
accuracy = accuracy_score(y_test, y_pred)

print("\n====================================")
print("MODEL EVALUATION RESULTS")
print("====================================")

print(f"\nAccuracy: {accuracy * 100:.2f}%")

print("\nClassification Report:")


# Load the original label encoder
label_encoder = joblib.load(
    os.path.join(PROCESSED_DIR, "label_encoder.pkl")
)

# Correct classification report
print("\nClassification Report:")

print(
    classification_report(
        y_test,
        y_pred,
        labels=range(len(label_encoder.classes_)),
        target_names=label_encoder.classes_,
        zero_division=0
    )
)

# Correct confusion matrix
print("\nConfusion Matrix:")
print(
    confusion_matrix(
        y_test,
        y_pred,
        labels=range(len(label_encoder.classes_))
    )
)

# 7. Display feature importance
print("\nFeature Importance:")

importance = pd.DataFrame({
    "Feature": X_train.columns,
    "Importance": model.feature_importances_
})

importance = importance.sort_values(
    by="Importance",
    ascending=False
)

print(importance.to_string(index=False))

# 8. Save trained model
model_path = os.path.join(
    MODEL_DIR,
    "flood_risk_model.pkl"
)

joblib.dump(model, model_path)

print("\n====================================")
print("MODEL TRAINING COMPLETED")
print("====================================")

print("Trained model saved at:")
print(model_path)
