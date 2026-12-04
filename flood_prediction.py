
import os
import joblib
import pandas as pd

# ==========================================
# FLOOD RISK EARLY WARNING SYSTEM
# FLOOD PREDICTION MODULE
# ==========================================

# 1. Locate the trained model
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MODEL_PATH = os.path.join(
    BASE_DIR,
    "models",
    "flood_risk_model.pkl"
)

# 2. Load the trained model
if not os.path.exists(MODEL_PATH):
    raise FileNotFoundError(
        "Trained flood risk model was not found. "
        "Run train_model.py first."
    )

model = joblib.load(MODEL_PATH)

# 3. Define the expected input columns
FEATURE_COLUMNS = [
    "rainfall_3h_mm",
    "rainfall_24h_mm",
    "river_level_m",
    "soil_moisture_pct",
    "temperature_c",
    "humidity_pct"
]

# 4. Predict flood risk
def predict_flood_risk(
    rainfall_3h_mm,
    rainfall_24h_mm,
    river_level_m,
    soil_moisture_pct,
    temperature_c,
    humidity_pct
):
    """
    Predict the flood-risk category from environmental readings.

    Returns:
        A dictionary containing the predicted risk
        and the model's estimated confidence.
    """

    # Prepare environmental measurements
    input_data = pd.DataFrame([{
        "rainfall_3h_mm": float(rainfall_3h_mm),
        "rainfall_24h_mm": float(rainfall_24h_mm),
        "river_level_m": float(river_level_m),
        "soil_moisture_pct": float(soil_moisture_pct),
        "temperature_c": float(temperature_c),
        "humidity_pct": float(humidity_pct)
    }], columns=FEATURE_COLUMNS)

    # Generate prediction
    prediction = model.predict(input_data)[0]

    # Convert numerical prediction into risk category
    risk_level = {
        0: "Critical",
        1: "High",
        2: "Low",
        3: "Moderate"
    }.get(int(prediction))

    if risk_level is None:
        raise ValueError("The model returned an unknown risk category.")

    # Calculate model confidence
    probabilities = model.predict_proba(input_data)[0]

    confidence = round(float(max(probabilities)) * 100, 2)

    return {
        "risk_level": risk_level,
        "confidence": confidence
    }


# 5. Test the prediction module
if __name__ == "__main__":

    print("\nFLOOD RISK PREDICTION TEST")
    print("==========================")

    result = predict_flood_risk(
        rainfall_3h_mm=45,
        rainfall_24h_mm=110,
        river_level_m=4.5,
        soil_moisture_pct=75,
        temperature_c=25,
        humidity_pct=85
    )

    print("\nPredicted flood risk:", result["risk_level"])
    print("Model confidence:", result["confidence"], "%")
