import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, RobustScaler
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
import joblib
import os

os.makedirs('models', exist_ok=True)

print("🚀 Training Models...")

# ================= LOAD =================
df = pd.read_csv("data/final_smart_energy_dataset.csv")
df = df.dropna().drop_duplicates()

# ================= TIME FEATURES =================
df['timestamp'] = pd.to_datetime(df['timestamp'])
df['hour'] = df['timestamp'].dt.hour
df['month'] = df['timestamp'].dt.month
df['day_of_year'] = df['timestamp'].dt.dayofyear

# ================= ❌ REMOVE LEAKAGE =================
# DO NOT USE calculated_energy as feature

# ================= ENCODING =================
label_encoders = {}
categorical_cols = [
    'occupancy_status','appliance','device_status','room_location',
    'season','day_of_week','holiday','appliance_category',
    'appliance_type','weather_condition'
]

for col in categorical_cols:
    le = LabelEncoder()
    df[col+'_encoded'] = le.fit_transform(df[col].astype(str))
    label_encoders[col] = le

# ================= FEATURES =================
feature_cols = [
    'power_consumption_W',
    'usage_duration_minutes',
    'hour','month','day_of_year',
    'outside_temperature_C','humidity_percent',
    'occupancy_status_encoded','appliance_encoded','device_status_encoded',
    'room_location_encoded','season_encoded','day_of_week_encoded',
    'holiday_encoded','appliance_category_encoded','appliance_type_encoded',
    'weather_condition_encoded'
]

X = df[feature_cols]

# ================= TARGET =================
y_energy = df['energy_consumption_kWh']
y_cost = df['energy_cost_rs']
y_carbon = df['carbon_emission_kg']
y_peak = df['peak_hour_flag']
y_waste = df['waste_flag']

# ================= SPLIT =================
X_train, X_test = train_test_split(X, test_size=0.2, random_state=42)

y_energy_train = y_energy.loc[X_train.index]
y_cost_train = y_cost.loc[X_train.index]
y_carbon_train = y_carbon.loc[X_train.index]
y_peak_train = y_peak.loc[X_train.index]
y_waste_train = y_waste.loc[X_train.index]

# ================= SCALE =================
scaler = RobustScaler()
X_train_scaled = scaler.fit_transform(X_train)

# ================= MODELS =================
energy_model = RandomForestRegressor(n_estimators=200)
energy_model.fit(X_train_scaled, y_energy_train)

cost_model = RandomForestRegressor(n_estimators=150)
cost_model.fit(X_train_scaled, y_cost_train)

carbon_model = RandomForestRegressor(n_estimators=150)
carbon_model.fit(X_train_scaled, y_carbon_train)

peak_model = RandomForestClassifier()
peak_model.fit(X_train_scaled, y_peak_train)

waste_model = RandomForestClassifier()
waste_model.fit(X_train_scaled, y_waste_train)

# ================= SAVE =================
joblib.dump(energy_model, 'models/energy_model.pkl')
joblib.dump(cost_model, 'models/cost_model.pkl')
joblib.dump(carbon_model, 'models/carbon_model.pkl')
joblib.dump(peak_model, 'models/peak_model.pkl')
joblib.dump(waste_model, 'models/waste_model.pkl')
joblib.dump(scaler, 'models/scaler.pkl')
joblib.dump(label_encoders, 'models/label_encoders.pkl')
joblib.dump(feature_cols, 'models/features.pkl')

print("✅ Training Complete!")