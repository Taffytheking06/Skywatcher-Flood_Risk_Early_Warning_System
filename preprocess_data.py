
import os
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder

# ==========================================
# FLOOD RISK EARLY WARNING SYSTEM
# DATA PREPROCESSING
# ==========================================

# 1. Define dataset paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATASET_PATH = os.path.join(
    BASE_DIR,
    "dataset",
    "flood_environmental_dataset.csv"
)

OUTPUT_DIR = os.path.join(BASE_DIR, "dataset", "processed")

os.makedirs(OUTPUT_DIR, exist_ok=True)

# 2. Load the environmental dataset
print("\nLoading environmental dataset...")

df = pd.read_csv(DATASET_PATH)

print("Dataset loaded successfully!")

# 3. Display dataset information
print("\nFirst five records:")
print(df.head())

print("\nDataset dimensions:")
print(df.shape)

print("\nColumn information:")
print(df.info())

# 4. Check for missing values
print("\nMissing values before cleaning:")
print(df.isnull().sum())

# 5. Remove duplicate records
duplicates = df.duplicated().sum()

print("\nDuplicate records found:", duplicates)

df = df.drop_duplicates()

# 6. Handle missing values
numeric_columns = df.select_dtypes(
    include=["number"]
).columns

for column in numeric_columns:
    df[column] = df[column].fillna(df[column].median())

# Remove records with missing target labels
df = df.dropna(subset=["flood_risk"])

# 7. Separate input features and target
X = df.drop(columns=["flood_risk"])

y = df["flood_risk"]

# 8. Encode flood-risk categories
label_encoder = LabelEncoder()

y_encoded = label_encoder.fit_transform(y)

print("\nFlood risk encoding:")

for category, number in zip(
    label_encoder.classes_,
    label_encoder.transform(label_encoder.classes_)
):
    print(f"{category}: {number}")

# 9. Split dataset into training and testing sets
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y_encoded,
    test_size=0.20,
    random_state=42,
    stratify=y_encoded
)

# 10. Save processed datasets
X_train.to_csv(
    os.path.join(OUTPUT_DIR, "X_train.csv"),
    index=False
)

X_test.to_csv(
    os.path.join(OUTPUT_DIR, "X_test.csv"),
    index=False
)

pd.DataFrame({"flood_risk": y_train}).to_csv(
    os.path.join(OUTPUT_DIR, "y_train.csv"),
    index=False
)

pd.DataFrame({"flood_risk": y_test}).to_csv(
    os.path.join(OUTPUT_DIR, "y_test.csv"),
    index=False
)

# 11. Save the label encoder
import joblib

joblib.dump(
    label_encoder,
    os.path.join(OUTPUT_DIR, "label_encoder.pkl")
)

# 12. Display final results
print("\n====================================")
print("DATA PREPROCESSING COMPLETED")
print("====================================")

print("Total records after cleaning:", len(df))
print("Training records:", len(X_train))
print("Testing records:", len(X_test))

print("\nTraining and testing datasets saved in:")
print(OUTPUT_DIR)

print("\nProcessed dataset is ready for machine learning!")
