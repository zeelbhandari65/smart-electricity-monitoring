import pandas as pd
import joblib
from datetime import datetime

class SmartEnergyPredictor:

    def __init__(self):
        self.energy_model = joblib.load('models/energy_model.pkl')
        self.cost_model = joblib.load('models/cost_model.pkl')
        self.carbon_model = joblib.load('models/carbon_model.pkl')
        self.peak_model = joblib.load('models/peak_model.pkl')
        self.waste_model = joblib.load('models/waste_model.pkl')
        self.scaler = joblib.load('models/scaler.pkl')
        self.label_encoders = joblib.load('models/label_encoders.pkl')
        self.features = joblib.load('models/features.pkl')

    # ✅ MULTI-APPLIANCE SUPPORT
    def combine_appliances(self, appliances):
        total_power = 0
        total_energy = 0
        total_duration = 0

        for a in appliances:
            power = a['power']
            duration = a['duration']
            qty = a['qty']

            total_power += power * qty
            total_energy += (power * duration * qty) / 60000
            total_duration += duration

        return total_power, total_energy, total_duration

    def predict(self, input_data, appliances):

        # Combine appliances
        power, calc_energy, duration = self.combine_appliances(appliances)

        # Base input
        data = {
            'power_consumption_W': power,
            'usage_duration_minutes': duration,
            'calculated_energy': calc_energy,
            'hour': input_data.get('hour', datetime.now().hour),
            'month': datetime.now().month,
            'day_of_year': datetime.now().timetuple().tm_yday,
            'outside_temperature_C': input_data.get('temperature', 25),
            'humidity_percent': 60
        }

        # Encode categorical
        for col, encoder in self.label_encoders.items():
            val = input_data.get(col, '')
            try:
                data[col+'_encoded'] = encoder.transform([val])[0]
            except:
                data[col+'_encoded'] = 0

        df = pd.DataFrame([data])

        for f in self.features:
            if f not in df.columns:
                df[f] = 0

        X = df[self.features]
        X_scaled = self.scaler.transform(X)

        # ML prediction
        ml_energy = self.energy_model.predict(X_scaled)[0]

        # ✅ HYBRID FINAL OUTPUT
        final_energy = calc_energy

        # ✅ Correct calculation
        cost = final_energy * 7
        carbon = final_energy * 0.82
        peak = self.peak_model.predict(X_scaled)[0]
        waste = self.waste_model.predict(X_scaled)[0]

        return {
            "energy": round(final_energy, 3),
            "cost": round(cost, 2),
            "carbon": round(carbon, 3),
            "peak": bool(peak),
            "waste": bool(waste)
        }
# -----------------------------------
# TESTING BLOCK (ADD HERE)
# -----------------------------------
if __name__ == "__main__":
    predictor = SmartEnergyPredictor()

    appliances = [
        {"power":1500,"duration":60,"qty":1},
        {"power":500,"duration":30,"qty":1}
    ]

    input_data = {
        "appliance":"AC",
        "occupancy_status":"Occupied",
        "room_location":"Living Room",
        "season":"Summer",
        "day_of_week":"Monday",
        "holiday":"No"
    }

    result = predictor.predict(input_data, appliances)
    print(result)
    
