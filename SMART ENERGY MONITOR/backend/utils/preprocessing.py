import pandas as pd
import numpy as np
from datetime import datetime

def extract_time_features(df):
    """Extract time-based features from timestamp"""
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df['hour'] = df['timestamp'].dt.hour
    df['month'] = df['timestamp'].dt.month
    df['day_of_month'] = df['timestamp'].dt.day
    df['day_of_year'] = df['timestamp'].dt.dayofyear
    df['week_of_year'] = df['timestamp'].dt.isocalendar().week
    df['is_weekend'] = df['day_of_week'].apply(lambda x: 1 if x in ['Saturday', 'Sunday'] else 0)
    df['is_morning'] = ((df['hour'] >= 6) & (df['hour'] <= 10)).astype(int)
    df['is_afternoon'] = ((df['hour'] >= 12) & (df['hour'] <= 16)).astype(int)
    df['is_evening_peak'] = ((df['hour'] >= 18) & (df['hour'] <= 22)).astype(int)
    df['is_night'] = ((df['hour'] >= 23) | (df['hour'] <= 5)).astype(int)
    return df

def calculate_energy(power_watts, duration_minutes):
    """Calculate energy consumption in kWh"""
    return round((power_watts * (duration_minutes / 60)) / 1000, 3)

def calculate_cost(energy_kwh, rate_per_kwh=7):
    """Calculate cost from energy consumption"""
    return round(energy_kwh * rate_per_kwh, 2)

def calculate_carbon(energy_kwh, carbon_factor=0.82):
    """Calculate carbon emission in kg CO2"""
    return round(energy_kwh * carbon_factor, 3)

def get_appliance_category(appliance):
    """Get appliance category based on power consumption"""
    categories = {
        'AC': 'High',
        'Water Heater': 'High',
        'Washing Machine': 'Medium',
        'Fridge': 'Medium',
        'Microwave': 'Medium',
        'Iron': 'Medium',
        'Fan': 'Low',
        'Light': 'Low',
        'TV': 'Low',
        'Computer': 'Low'
    }
    return categories.get(appliance, 'Medium')

def detect_peak_hour(hour):
    """Detect if given hour is peak hour (7PM-10PM)"""
    return 1 if 19 <= hour <= 22 else 0

def detect_waste(device_status, occupancy, usage_minutes, appliance, hour):
    """Detect energy waste based on multiple factors"""
    waste = 0
    if device_status == "ON" and occupancy == "Vacant":
        waste = 1
    elif device_status == "ON" and usage_minutes > 180 and appliance in ["AC", "Water Heater"]:
        waste = 1
    elif device_status == "ON" and hour >= 23 and appliance in ["TV", "Light", "Fan"]:
        waste = 1
    return waste