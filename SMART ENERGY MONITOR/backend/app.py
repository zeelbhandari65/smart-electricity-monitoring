from predict import SmartEnergyPredictor
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
import os
import csv
import bcrypt
import json
from datetime import datetime
import traceback

app = Flask(__name__, static_folder='../frontend', static_url_path='')
CORS(app)

# Initialize predictor
predictor = SmartEnergyPredictor()

# ==================== MYSQL DATABASE ====================
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:@localhost/energy_app'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Create exports folder
EXPORTS_FOLDER = 'exports'
os.makedirs(EXPORTS_FOLDER, exist_ok=True)
print(f"📁 CSV exports folder created: {os.path.abspath(EXPORTS_FOLDER)}/")

# ==================== MODELS ====================
class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Prediction(db.Model):
    __tablename__ = 'predictions'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=True)
    mode_used = db.Column(db.String(50))
    input_data = db.Column(db.Text)
    predicted_energy = db.Column(db.Float, nullable=False)
    predicted_cost = db.Column(db.Float, nullable=False)
    carbon = db.Column(db.Float, nullable=False)
    peak_hour = db.Column(db.String(20))
    waste_detected = db.Column(db.Text)
    efficiency_score = db.Column(db.Float)
    alerts = db.Column(db.Text)
    tips = db.Column(db.Text)
    appliance_count = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

with app.app_context():
    db.create_all()
    print("✅ MySQL Database tables created/verified!")

# ==================== CSV FILE PATHS ====================
USERS_CSV = os.path.join(EXPORTS_FOLDER, 'users.csv')
PREDICTIONS_CSV = os.path.join(EXPORTS_FOLDER, 'predictions.csv')

def init_csv_files():
    """Initialize CSV files with headers if they don't exist"""
    try:
        if not os.path.exists(USERS_CSV):
            with open(USERS_CSV, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['ID', 'Name', 'Email', 'Phone', 'Created At'])
            print(f"✅ Created users CSV: {USERS_CSV}")
        
        if not os.path.exists(PREDICTIONS_CSV):
            with open(PREDICTIONS_CSV, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'Prediction ID', 'User ID', 'User Name', 'Mode Used',
                    'Energy (kWh)', 'Cost (Rs)', 'Carbon (kg CO2)',
                    'Peak Hour', 'Waste Detected', 'Efficiency Score',
                    'Appliance Count', 'Created At'
                ])
            print(f"✅ Created predictions CSV: {PREDICTIONS_CSV}")
    except Exception as e:
        print(f"❌ Error creating CSV files: {e}")

init_csv_files()

# ==================== HELPER FUNCTIONS ====================

def check_peak_hour(hour):
    return "Yes (7-10 PM)" if 19 <= hour <= 22 else "No"

def detect_waste(occupancy, energy):
    if occupancy == 'Vacant' and energy > 0.5:
        return "Appliances running while vacant", ["🗑️ Waste detected: Appliances running in vacant room"]
    elif energy > 5:
        return "High consumption detected", ["⚠️ High energy consumption detected"]
    return "No waste", []

def calculate_efficiency_score(energy, count, hours):
    if count == 0 or hours == 0:
        return 70
    expected = count * 0.8 * hours
    if expected == 0:
        return 70
    efficiency = max(0, min(100, (1 - energy/expected) * 100))
    return round(efficiency, 2)

def generate_tips(energy, efficiency_score, waste_detected, peak_hour):
    tips = []
    if energy > 5:
        tips.append("💡 High energy consumption detected. Consider reducing usage.")
    if efficiency_score < 50:
        tips.append("💡 Low efficiency score. Replace old appliances with energy-efficient ones.")
    if waste_detected and waste_detected != "No waste":
        tips.append("💡 Energy waste detected! Turn off appliances when not in use.")
    if peak_hour == "Yes (7-10 PM)":
        tips.append("💡 Using appliances during peak hours increases cost. Shift to off-peak hours.")
    if energy <= 2:
        tips.append("🌟 Excellent! You're using energy efficiently.")
    if not tips:
        tips.append("✅ Good energy usage. Keep it up!")
    return tips

def save_user_to_csv(user):
    """Save a single user to CSV file"""
    try:
        file_exists = os.path.exists(USERS_CSV)
        
        with open(USERS_CSV, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            if not file_exists or os.path.getsize(USERS_CSV) == 0:
                writer.writerow(['ID', 'Name', 'Email', 'Phone', 'Created At'])
            
            writer.writerow([
                user.id, 
                user.name, 
                user.email,
                user.phone or '', 
                user.created_at.strftime('%Y-%m-%d %H:%M:%S')
            ])
        
        print(f"✅ User saved to CSV: {user.email}")
        return True
    except Exception as e:
        print(f"❌ Error saving user to CSV: {e}")
        return False

def save_prediction_to_csv(prediction, user_name):
    """Save a single prediction to CSV file"""
    try:
        file_exists = os.path.exists(PREDICTIONS_CSV)
        
        with open(PREDICTIONS_CSV, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            if not file_exists or os.path.getsize(PREDICTIONS_CSV) == 0:
                writer.writerow([
                    'Prediction ID', 'User ID', 'User Name', 'Mode Used',
                    'Energy (kWh)', 'Cost (Rs)', 'Carbon (kg CO2)',
                    'Peak Hour', 'Waste Detected', 'Efficiency Score',
                    'Appliance Count', 'Created At'
                ])
            
            writer.writerow([
                prediction.id, 
                prediction.user_id or 'Guest', 
                user_name,
                prediction.mode_used, 
                prediction.predicted_energy,
                prediction.predicted_cost, 
                prediction.carbon,
                prediction.peak_hour, 
                prediction.waste_detected,
                prediction.efficiency_score,
                prediction.appliance_count,
                prediction.created_at.strftime('%Y-%m-%d %H:%M:%S')
            ])
        
        print(f"✅ Prediction saved to CSV: {user_name} - {prediction.predicted_energy} kWh")
        return True
    except Exception as e:
        print(f"❌ Error saving prediction to CSV: {e}")
        return False

# ==================== CSV EXPORT ENDPOINTS ====================

@app.route('/api/export/download/users', methods=['GET'])
def download_users_csv():
    """Download users CSV file"""
    try:
        if os.path.exists(USERS_CSV):
            return send_from_directory(EXPORTS_FOLDER, 'users.csv', as_attachment=True)
        else:
            return jsonify({'success': False, 'error': 'Users CSV file not found'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/export/download/predictions', methods=['GET'])
def download_predictions_csv():
    """Download predictions CSV file"""
    try:
        if os.path.exists(PREDICTIONS_CSV):
            return send_from_directory(EXPORTS_FOLDER, 'predictions.csv', as_attachment=True)
        else:
            return jsonify({'success': False, 'error': 'Predictions CSV file not found'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/export/refresh/users', methods=['POST'])
def refresh_users_csv():
    """Refresh users CSV with all current data from database"""
    try:
        users = User.query.all()
        
        with open(USERS_CSV, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['ID', 'Name', 'Email', 'Phone', 'Created At'])
            
            for user in users:
                writer.writerow([
                    user.id, user.name, user.email,
                    user.phone or '', user.created_at.strftime('%Y-%m-%d %H:%M:%S')
                ])
        
        return jsonify({
            'success': True, 
            'message': f'Users CSV refreshed with {len(users)} records'
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/export/refresh/predictions', methods=['POST'])
def refresh_predictions_csv():
    """Refresh predictions CSV with all current data from database"""
    try:
        predictions = Prediction.query.all()
        
        with open(PREDICTIONS_CSV, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                'Prediction ID', 'User ID', 'User Name', 'Mode Used',
                'Energy (kWh)', 'Cost (Rs)', 'Carbon (kg CO2)',
                'Peak Hour', 'Waste Detected', 'Efficiency Score',
                'Appliance Count', 'Created At'
            ])
            
            for pred in predictions:
                user = User.query.get(pred.user_id) if pred.user_id else None
                user_name = user.name if user else 'Guest User'
                
                writer.writerow([
                    pred.id, pred.user_id or 'Guest', user_name,
                    pred.mode_used, pred.predicted_energy,
                    pred.predicted_cost, pred.carbon,
                    pred.peak_hour, pred.waste_detected,
                    pred.efficiency_score, pred.appliance_count,
                    pred.created_at.strftime('%Y-%m-%d %H:%M:%S')
                ])
        
        return jsonify({
            'success': True, 
            'message': f'Predictions CSV refreshed with {len(predictions)} records'
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/export/list', methods=['GET'])
def list_csv_files():
    """List all CSV files in exports folder"""
    try:
        files = []
        for filename in os.listdir(EXPORTS_FOLDER):
            if filename.endswith('.csv'):
                filepath = os.path.join(EXPORTS_FOLDER, filename)
                stat = os.stat(filepath)
                files.append({
                    'filename': filename,
                    'size_kb': round(stat.st_size / 1024, 2),
                    'modified': datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S')
                })
        
        return jsonify({
            'success': True,
            'folder': os.path.abspath(EXPORTS_FOLDER),
            'files': files
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# ==================== FRONTEND ROUTES ====================

@app.route('/')
def index():
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/<path:filename>')
def serve_static(filename):
    return send_from_directory(app.static_folder, filename)

# ==================== API ENDPOINTS ====================

@app.route('/api/register', methods=['POST'])
def api_register():
    try:
        data = request.json
        print(f"📥 Registration data received: {data}")
        
        name = data.get('name')
        email = data.get('email')
        password = data.get('password')
        
        if not name or not email or not password:
            return jsonify({
                'success': False, 
                'error': 'Name, email, and password are required'
            }), 400
        
        phone = data.get('phone', '')
        
        # Check if user exists
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            return jsonify({'success': False, 'message': 'Email already registered!'}), 400
        
        # Hash password
        password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        # Create user
        new_user = User(
            name=name,
            email=email,
            password_hash=password_hash,
            phone=phone
        )
        
        db.session.add(new_user)
        db.session.commit()
        print(f"✅ User saved to MySQL: {email} (ID: {new_user.id})")
        
        # Save to CSV
        save_user_to_csv(new_user)
        
        return jsonify({
            'success': True,
            'message': 'Registration successful! Data saved to MySQL and CSV',
            'user': {
                'id': new_user.id,
                'name': new_user.name,
                'email': new_user.email
            }
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Error in registration: {e}")
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/login', methods=['POST'])
def api_login():
    try:
        data = request.json
        email = data.get('email')
        password = data.get('password')
        
        user = User.query.filter_by(email=email).first()
        
        if user and bcrypt.checkpw(password.encode('utf-8'), user.password_hash.encode('utf-8')):
            return jsonify({
                'success': True,
                'user': {
                    'id': user.id,
                    'name': user.name,
                    'email': user.email
                }
            })
        
        return jsonify({'success': False, 'message': 'Invalid credentials!'}), 401
        
    except Exception as e:
        print(f"❌ Error in login: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/predict', methods=['POST'])
def api_predict():
    try:
        data = request.json

        # ✅ GET FORECAST PERIOD (NOW NUMBER)
        forecast_period = data.get("forecast_period", 1)

        print("🔥 Forecast received:", forecast_period)

        user_id = data.get('user_id')
        mode = data.get('mode', 'manual')

        user = User.query.get(user_id) if user_id else None
        user_name = user.name if user else 'Guest User'

        print(f"\n📊 Prediction from: {user_name} (ID: {user_id})")

        power = float(data.get('power_consumption_W', 0))
        duration = float(data.get('usage_duration_minutes', 60))
        occupancy = data.get('occupancy_status', 'Occupied')

        # ⏰ Time handling
        time_str = data.get("time", "19:00")
        hour = int(time_str.split(":")[0])

        # 📅 Day type
        day_type = data.get("day_type", "Weekday")
        if day_type in ["Weekend", "Holiday"]:
            day_of_week = "Sunday"
        else:
            day_of_week = datetime.now().strftime("%A")

        appliance_count = int(data.get('appliance_count', 1))

        # 🔌 Appliances (ML format)
        appliances = [{
            "power": power,
            "duration": duration,
            "qty": appliance_count
        }]

        # 🌦️ Season detection
        month = datetime.now().month
        if month in [3, 4, 5]:
            season = "Summer"
        elif month in [6, 7, 8]:
            season = "Monsoon"
        elif month in [9, 10]:
            season = "Autumn"
        elif month in [11, 12]:
            season = "Winter"
        else:
            season = "Spring"

        # 🌡️ Temperature
        temperature = float(data.get("temperature", 24))

        # 🤖 ML INPUT
        ml_input = {
            "appliance": data.get("appliance", "AC"),
            "occupancy_status": occupancy,
            "room_location": data.get("room_location", "Living Room"),
            "season": season,
            "day_of_week": day_of_week,
            "holiday": "Yes" if day_type == "Holiday" else "No",
            "hour": hour,
            "temperature": temperature
        }

        # 🤖 ML Prediction
        result = predictor.predict(ml_input, appliances)

        energy = result["energy"]
        cost = result["cost"]
        carbon = result["carbon"]

        # 🔥 ✅ FIXED FORECAST MULTIPLIER
        try:
            multiplier = int(forecast_period)
        except:
            multiplier = 1

        energy *= multiplier
        cost *= multiplier
        carbon *= multiplier

        # ⚡ Other calculations
        peak_hour = check_peak_hour(hour)
        waste_detected, waste_alerts = detect_waste(occupancy, energy)
        efficiency_score = calculate_efficiency_score(energy, appliance_count, duration / 60)
        tips = generate_tips(energy, efficiency_score, waste_detected, peak_hour)

        # 📦 Save input
        input_data = {
            'power_watts': power,
            'duration_minutes': duration,
            'occupancy': occupancy,
            'hour': hour,
            'appliance_count': appliance_count,
            'day_type': day_type,
            'appliance': ml_input['appliance'],
            'temperature': ml_input['temperature']
        }

        # 💾 Save to DB
        new_prediction = Prediction(
            user_id=user_id if user else None,
            mode_used=mode,
            input_data=json.dumps(input_data),
            predicted_energy=energy,
            predicted_cost=cost,
            carbon=carbon,
            peak_hour=peak_hour,
            waste_detected=waste_detected,
            efficiency_score=efficiency_score,
            alerts=json.dumps(waste_alerts) if waste_alerts else '[]',
            tips=json.dumps(tips),
            appliance_count=appliance_count
        )

        db.session.add(new_prediction)
        db.session.commit()

        # 💾 Save to CSV
        save_prediction_to_csv(new_prediction, user_name)

        return jsonify({
            "success": True,
            "energy": energy,
            "cost": cost,
            "carbon": carbon,
            "peak_hour": peak_hour,
            "waste_detected": waste_detected != "No waste",
            "efficiency_score": efficiency_score,
            "alerts": waste_alerts,
            "recommendations": tips,
            "prediction_id": new_prediction.id
        })

    except Exception as e:
        db.session.rollback()
        print(f"❌ Error in prediction: {e}")
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 500
    
@app.route('/api/batch_predict', methods=['POST'])
def batch_predict():
    try:
        data = request.json
        records = data.get("records", [])

        # ✅ TOTALS
        total_energy = 0
        total_cost = 0
        total_carbon = 0

        # ✅ ML-based charts
        appliance_usage = {}
        hourly_usage = {}

        # 🌦️ Auto season detection (once)
        month = datetime.now().month
        if month in [3, 4, 5]:
            season = "Summer"
        elif month in [6, 7, 8]:
            season = "Monsoon"
        elif month in [9, 10]:
            season = "Autumn"
        elif month in [11, 12]:
            season = "Winter"
        else:
            season = "Spring"

        for r in records:
            # 🤖 ML INPUT (FIXED)
            ml_input = {
                "appliance": r.get("appliance", "AC"),
                "occupancy_status": r.get("occupancy_status", "Occupied"),
                "room_location": r.get("room_location", "Living Room"),
                "season": season,  # ✅ FIXED (dynamic)
                "day_of_week": r.get("day_of_week", "Monday"),
                "holiday": r.get("holiday", "No"),
                "hour": int(r.get("hour", 12)),
                "temperature": float(r.get("temperature_setting_C", 24))
            }

            appliances = [{
                "power": float(r.get("power_consumption_W", 0)),
                "duration": float(r.get("usage_duration_minutes", 0)),
                "qty": 1
            }]

            # 🤖 ML PREDICTION
            result = predictor.predict(ml_input, appliances)

            energy = result["energy"]
            cost = result["cost"]
            carbon = result["carbon"]

            # ✅ TOTALS
            total_energy += energy
            total_cost += cost
            total_carbon += carbon

            # ✅ Appliance-wise usage
            app_name = r.get("appliance", "Unknown")
            appliance_usage[app_name] = appliance_usage.get(app_name, 0) + energy

            # ✅ Hourly usage
            hr = int(r.get("hour", 12))
            hourly_usage[hr] = hourly_usage.get(hr, 0) + energy

        # ✅ FINAL RESPONSE
        return jsonify({
            "success": True,
            "total_energy": total_energy,
            "total_cost": total_cost,
            "total_carbon": total_carbon,
            "appliance_usage": appliance_usage,
            "hourly_usage": hourly_usage
        })

    except Exception as e:
        print("❌ Batch prediction error:", e)
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 500
    
@app.route('/api/history', methods=['GET'])
def api_history():
    try:
        user_id = request.args.get('user_id')
        
        if not user_id:
            return jsonify({'success': False, 'error': 'User ID required'}), 400
        
        predictions = Prediction.query.filter_by(user_id=user_id)\
            .order_by(Prediction.created_at.desc()).all()
        
        result = []
        for pred in predictions:
            result.append({
                'id': pred.id,
                'mode': pred.mode_used,
                'timestamp': pred.created_at.isoformat(),
                'energy_kwh': pred.predicted_energy,
                'cost_rs': pred.predicted_cost,
                'carbon_kg': pred.carbon,
                'peak_hour': pred.peak_hour,
                'waste_detected': pred.waste_detected,
                'efficiency_score': pred.efficiency_score
            })
        
        return jsonify({'success': True, 'predictions': result})
        
    except Exception as e:
        print(f"❌ Error fetching history: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/health', methods=['GET'])
def api_health():
    try:
        db.session.execute(text('SELECT 1'))
        db_status = 'connected'
    except Exception as e:
        db_status = f'error: {e}'
    
    return jsonify({
        'status': 'healthy',
        'database': db_status,
        'timestamp': datetime.now().isoformat()
    })

if __name__ == '__main__':
    print("="*60)
    print("🚀 SMART ENERGY MONITOR BACKEND (MySQL + CSV)")
    print("="*60)
    print(f"📁 Database: MySQL (energy_app)")
    print(f"📁 CSV Files Folder: {os.path.abspath(EXPORTS_FOLDER)}/")
    print(f"   - Users CSV: {USERS_CSV}")
    print(f"   - Predictions CSV: {PREDICTIONS_CSV}")
    print("="*60)
    
    # Test MySQL connection
    try:
        with app.app_context():
            db.session.execute(text('SELECT 1'))
            print("✅ MySQL Database connected successfully!")
    except Exception as e:
        print(f"❌ MySQL Connection Error: {e}")
        print("   Make sure XAMPP/MySQL is running")
        print("   Database 'energy_app' must exist")
    
    print(f"\n📂 CSV files will be saved in: {os.path.abspath(EXPORTS_FOLDER)}/")
    print("   You can open this folder to view the CSV files anytime!\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)