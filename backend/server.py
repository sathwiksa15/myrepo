from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager, create_access_token, get_jwt_identity
from flask_pymongo import PyMongo
import serial
import numpy as np
import collections
import joblib
from scipy.signal import welch
from scipy.stats import skew, kurtosis, entropy
import threading
import time
import serial.serialutil
from bson.objectid import ObjectId
from bson.errors import InvalidId

# ==================================
# 1️⃣ LOAD MODEL ARTIFACTS
# ==================================
try:
    model = joblib.load("model_3class.pkl")
    scaler = joblib.load("scaler_3class.pkl")
    label_encoder = joblib.load("labelencoder_3class.pkl")
    print("✅ Model artifacts loaded successfully.")
except FileNotFoundError as e:
    print(f"❌ Error loading model files: {e}")
    print("Ensure model_3class.pkl, scaler_3class.pkl, and labelencoder_3class.pkl are in the same directory.")
    exit()
except Exception as e:
    print(f"❌ An unexpected error occurred loading model files: {e}")
    exit()

# ==================================
# 2️⃣ FLASK & DB CONFIGURATION
# ==================================
app = Flask(__name__)

# --- App Config ---
# !!! IMPORTANT: Change this to a strong, random secret key in production !!!
app.config["JWT_SECRET_KEY"] = "your-super-secret-jwt-key-please-change"  
# !!! IMPORTANT: Replace with your actual MongoDB connection string !!!
app.config["MONGO_URI"] = "mongodb://localhost:27017/eeg_app" 

# --- Extensions ---
# Enable CORS for your frontend
allowed_origins = [
    "http://localhost:5173", # Vite default
    "http://localhost:5174", # Vite fallback
    "http://localhost:3000"  # Create React App default
]
CORS(app, resources={r"/api/*": {"origins": allowed_origins}}, supports_credentials=True)
bcrypt = Bcrypt(app)
jwt = JWTManager(app)
try:
    mongo = PyMongo(app)
    # Test connection
    mongo.db.client.server_info()
    print("✅ MongoDB connection successful.")
except Exception as e:
    print(f"❌ Could not connect to MongoDB: {e}")
    print("Please ensure MongoDB is running and the MONGO_URI is correct.")
    # We don't exit() here, as the EEG part might still be desired
    # But auth routes will fail.

# ==================================
# 3️⃣ EEG CONFIGURATION
# ==================================
PORT = "COM6"
BAUD_RATE = 115200
WINDOW_SIZE = 256
SAMPLING_RATE = 256

# ==================================
# 4️⃣ GLOBALS
# ==================================
latest_state = "Disconnected"
latest_peak = "--- Hz"
latest_dominant_band = "---"

# Store relative band powers
latest_waves_rel = {
    "Delta": 0,
    "Theta": 0,
    "Alpha": 0,
    "Beta": 0,
}

# --- NEW: Globals for storing chart data ---
# Pre-calculate default X-axis for spectrum (0-40 Hz)
default_freqs = np.fft.rfftfreq(WINDOW_SIZE, 1/SAMPLING_RATE)
default_freqs_mask = (default_freqs <= 40)
latest_spectrum_freqs = list(default_freqs[default_freqs_mask])

# Initialize waveform and spectrum Y-axis data
latest_waveform = list(np.zeros(WINDOW_SIZE))
latest_spectrum_powers = list(np.zeros(len(latest_spectrum_freqs)))
# --- END NEW ---

is_running = False  # Start as false, let frontend trigger start
data_buffer = collections.deque(maxlen=WINDOW_SIZE)
ser = None # Serial object
thread = None # EEG Reader thread

# ==================================
# 5️⃣ CONNECT SERIAL
# ==================================
def connect_serial():
    global ser, latest_state
    try:
        if ser and ser.is_open:
            ser.close()
        ser = serial.Serial(PORT, BAUD_RATE, timeout=1)
        time.sleep(2) # Wait for connection to establish
        print(f"✅ Connected to {PORT}")
        return True
    except Exception as e:
        print(f"❌ Serial port error: {e}")
        latest_state = "Disconnected"
        ser = None
        return False

# ==================================
# 6️⃣ FEATURE EXTRACTION
# ==================================
def extract_features(signal):
    # This is the robust feature extraction function from your previous server
    signal = np.array(signal)
    mean_val = np.mean(signal)
    std_val = np.std(signal)
    var_val = np.var(signal)
    min_val = np.min(signal)
    max_val = np.max(signal)
    skew_val = skew(signal)
    kurt_val = kurtosis(signal)
    rms_val = np.sqrt(np.mean(signal**2))

    diff0 = signal
    diff1 = np.diff(signal)
    diff2 = np.diff(diff1)

    var0 = np.var(diff0)
    var1 = np.var(diff1)
    var2 = np.var(diff2)

    activity = var0
    # Add epsilon to prevent division by zero
    epsilon = 1e-10
    mobility = np.sqrt(var1 / (var0 + epsilon))
    complexity = np.sqrt(var2 / (var1 + epsilon)) / (mobility + epsilon)

    ent_val = entropy(np.abs(signal) + epsilon)

    freqs, psd = welch(signal, fs=SAMPLING_RATE, nperseg=WINDOW_SIZE)

    def bandpower(fmin, fmax):
        mask = (freqs >= fmin) & (freqs <= fmax)
        if not np.any(mask):
            return 0
        return np.trapezoid(psd[mask], freqs[mask])

    delta_power = bandpower(0.5, 4)
    theta_power = bandpower(4, 8)
    alpha_power = bandpower(8, 12)
    beta_power = bandpower(13, 30)

    total_power = delta_power + theta_power + alpha_power + beta_power
    if total_power == 0:
        total_power = epsilon

    theta_alpha = theta_power / (alpha_power + epsilon)
    beta_alpha = beta_power / (alpha_power + epsilon)
    beta_theta = beta_power / (theta_power + epsilon)

    delta_rel = delta_power / total_power
    theta_rel = theta_power / total_power
    alpha_rel = alpha_power / total_power
    beta_rel = beta_power / total_power

    features = [
        mean_val, std_val, var_val, min_val, max_val, skew_val, kurt_val,
        rms_val, activity, mobility, complexity, ent_val,
        delta_power, theta_power, alpha_power, beta_power,
        theta_alpha, beta_alpha, beta_theta,
        delta_rel, theta_rel, alpha_rel, beta_rel
    ]
    
    # Return both the feature vector and the relative powers
    relative_powers = {
        "Delta": delta_rel * 100, # As percentage
        "Theta": theta_rel * 100,
        "Alpha": alpha_rel * 100,
        "Beta": beta_rel * 100
    }
    
    # --- NEW: Return spectrum data as well ---
    spectrum_data = (freqs, psd)
    
    return np.array(features), relative_powers, spectrum_data


# ==================================
# 7️⃣ BACKGROUND READER THREAD
# ==================================
def serial_reader():
    global latest_state, latest_peak, is_running, ser, latest_waves_rel, latest_dominant_band
    # --- NEW: Add chart globals ---
    global latest_waveform, latest_spectrum_freqs, latest_spectrum_powers

    if ser is None or not ser.is_open:
        print("Serial reader: No serial connection.")
        latest_state = "Disconnected"
        is_running = False
        return

    print("Serial reader thread started...")
    while is_running:
        try:
            line = ser.readline().decode("utf-8").strip()
            if not line:
                continue

            try:
                # Assuming first value is the EEG data
                value = float(line.split()[0]) 
            except (ValueError, IndexError):
                # Skip lines that don't have valid data
                continue

            data_buffer.append(value)

            # --- Once buffer is full, predict (Logic from your matplotlib script) ---
            if len(data_buffer) == WINDOW_SIZE:
                signal = np.array(data_buffer)
                
                # --- NEW: Update raw waveform global ---
                latest_waveform = list(signal)

                # --- Extract and Scale Features ---
                # --- MODIFIED: Now also gets spectrum_data ---
                features, relative_powers, spectrum_data = extract_features(signal)
                
                if not np.all(np.isfinite(features)):
                    print("⚠️ Skipping prediction due to NaN/Inf in features.")
                    continue # Skip this loop iteration

                features_scaled = scaler.transform(features.reshape(1, -1))
                
                # --- Get PSD data from feature extraction ---
                freqs_psd, psd = spectrum_data

                # --- NEW: Update spectrum globals (0-40 Hz) ---
                mask = (freqs_psd <= 40)
                latest_spectrum_freqs = list(freqs_psd[mask])
                latest_spectrum_powers = list(psd[mask])
                
                # --- Find Peak Frequency (using the same 0-40Hz data) ---
                try:
                    peak_index = np.argmax(psd[mask])
                    peak_hz = freqs_psd[mask][peak_index]
                    
                    if 0.5 <= peak_hz <= 4: dominant_band = "Delta"
                    elif 4 < peak_hz <= 8: dominant_band = "Theta"
                    elif 8 < peak_hz <= 12: dominant_band = "Alpha"
                    elif 12 < peak_hz <= 30: dominant_band = "Beta"
                    else: dominant_band = "Other"
                    
                    latest_peak = f"{peak_hz:.1f} Hz"
                    latest_dominant_band = dominant_band
                except Exception as e:
                    print(f"Peak freq error: {e}")
                    latest_peak = "--- Hz"
                    latest_dominant_band = "---"

                # --- Predict Mental State ---
                pred = model.predict(features_scaled)
                state = label_encoder.inverse_transform(pred)[0]
                
                # --- Update Global State Variables ---
                latest_state = state.capitalize()
                latest_waves_rel = relative_powers

        except serial.serialutil.SerialException:
            print("⚠️ Device disconnected.")
            latest_state = "Disconnected"
            latest_peak = "--- Hz"
            latest_dominant_band = "---"
            latest_waves_rel = {"Delta": 0, "Theta": 0, "Alpha": 0, "Beta": 0}
            
            # --- NEW: Reset chart data on disconnect ---
            latest_waveform = list(np.zeros(WINDOW_SIZE))
            latest_spectrum_powers = list(np.zeros(len(latest_spectrum_freqs))) # Freqs list remains
            
            is_running = False
            if ser:
                ser.close()
            ser = None
            break # Exit loop
        except Exception as e:
            print(f"Error in serial_reader: {e}")
            # Don't break on general errors, just log and continue
            time.sleep(0.1)
    
    print("Serial reader thread stopped.")
    latest_state = "Disconnected"
    latest_peak = "--- Hz"


# ==================================
# 8️⃣ AUTHENTICATION ROUTES
# ==================================
@app.route("/api/auth/signup", methods=["POST"])
def signup():
    try:
        users = mongo.db.users
        data = request.get_json()

        if not data:
            return jsonify({"error": "Request must be JSON"}), 400
        
        # Be flexible with key names
        email = data.get("email") or data.get("Email")
        password = data.get("password") or data.get("Password")
        confirmPassword = data.get("confirmPassword") or data.get("ConfirmPassword")
        fullName = data.get("fullName") or data.get("FullName")

        if not email or not password or not confirmPassword or not fullName:
            return jsonify({"error": "All fields (fullName, email, password, confirmPassword) are required"}), 400
        
        if password != confirmPassword:
            return jsonify({"error": "Passwords do not match"}), 400

        # Check if user already exists
        existing_user = users.find_one({"email": email}) # CHANGED
        if existing_user:
            return jsonify({"error": "Email already exists"}), 409 # 409 Conflict

        # Hash password
        hashed_password = bcrypt.generate_password_hash(password).decode("utf-8")
        
        # Insert new user
        users.insert_one({
            "fullName": fullName,
            "email": email, # CHANGED
            "password": hashed_password
        })
        
        return jsonify({"message": "User created successfully"}), 201
    
    except Exception as e:
        print(f"Signup error: {e}")
        return jsonify({"error": "An internal server error occurred"}), 500


@app.route("/api/auth/login", methods=["POST"])
def login():
    try:
        users = mongo.db.users
        data = request.get_json()

        if not data:
            return jsonify({"error": "Request must be JSON"}), 400

        # Be flexible with key names
        email = data.get("email") or data.get("Email")
        password = data.get("password") or data.get("Password")

        if not email or not password:
            return jsonify({"error": "Email and password are required"}), 400 # CHANGED

        # Find user
        user = users.find_one({"email": email}) # CHANGED

        if not user:
            return jsonify({"error": "Invalid email or password"}), 401 # CHANGED

        # Check password
        if bcrypt.check_password_hash(user["password"], password):
            # Create access token
            access_token = create_access_token(identity=str(user["_id"]))
            return jsonify({
                "message": "Login successful",
                "access_token": access_token,
                "email": user["email"],
                "fullName": user.get("fullName", "") # Return fullName
            }), 200
        else:
            return jsonify({"error": "Invalid email or password"}), 401 # CHANGED

    except Exception as e:
        print(f"Login error: {e}")
        return jsonify({"error": "An internal server error occurred"}), 500

@app.route("/api/auth/profile", methods=["GET"])
def get_profile():
    # Access the identity of the current user with get_jwt_identity
    current_user_id = get_jwt_identity()
    try:
        user = mongo.db.users.find_one({"_id": ObjectId(current_user_id)}, {"password": 0}) # Exclude password
        if not user:
            return jsonify({"error": "User not found"}), 404
        
        # Convert ObjectId to string for JSON serialization
        user["_id"] = str(user["_id"]) 
        return jsonify(user), 200
    except InvalidId:
        return jsonify({"error": "Invalid user ID format"}), 400
    except Exception as e:
        print(f"Profile error: {e}")
        return jsonify({"error": "An internal server error occurred"}), 500


# ==================================
# 9️⃣ EEG API ROUTES
# ==================================
@app.route("/api/eeg/start", methods=["POST"])
def start_eeg():
    global is_running, thread, ser
    
    if is_running:
        return jsonify({"message": "EEG detection is already running"}), 200

    if not ser or not ser.is_open:
        if not connect_serial():
            return jsonify({"error": "Failed to connect to serial port"}), 500
    
    is_running = True
    thread = threading.Thread(target=serial_reader, daemon=True)
    thread.start()
    return jsonify({"message": "EEG detection started"}), 200


@app.route("/api/eeg/stop", methods=["POST"])
def stop_eeg():
    global is_running, ser, latest_state, latest_peak, latest_waves_rel
    # ... (rest of the function is the same) ...
    global latest_waveform, latest_spectrum_powers, latest_spectrum_freqs
    
    is_running = False 
    
    if thread and thread.is_alive():
        thread.join(timeout=1.0) 

    if ser and ser.is_open:
        try:
            ser.close()
            print("Serial port closed.")
            ser = None
        except Exception as e:
            print(f"Error closing serial port: {e}")
            
    latest_state = "Disconnected"
    latest_peak = "--- Hz"
    latest_waves_rel = {"Delta": 0, "Theta": 0, "Alpha": 0, "Beta": 0}
    latest_waveform = list(np.zeros(WINDOW_SIZE))
    latest_spectrum_powers = list(np.zeros(len(latest_spectrum_freqs)))

    return jsonify({"message": "EEG detection stopped"}), 200


@app.route("/api/eeg/data", methods=["GET"])
def get_eeg_data():
    # ... (rest of the function is the same) ...
    global latest_state, latest_peak, latest_waves_rel, latest_dominant_band
    global latest_waveform, latest_spectrum_freqs, latest_spectrum_powers

    interpretation = f"Current brain state is {latest_state} with peak frequency {latest_peak} ({latest_dominant_band})."
    
    return jsonify({
        "brainState": latest_state,
        "dominantFrequency": latest_peak, 
        "waves": latest_waves_rel,
        "interpretation": interpretation,
        "waveform": latest_waveform,
        "spectrum": {
            "frequencies": latest_spectrum_freqs,
            "powers": latest_spectrum_powers
        }
    }), 200

@app.route("/api/status", methods=["GET"])
def get_status():
    """General status check, does not require auth."""
    return jsonify({
        "state": latest_state,
        "peak_frequency": latest_peak,
        "running": is_running,
        "serial_connected": ser.is_open if ser else False
    })

# ==================================
# 1️⃣0️⃣ RUN FLASK APP
# ==================================
if __name__ == "__main__":
    # Don't auto-start the thread here, let the /start endpoint do it
    print("🚀 Flask EEG server with Auth started on http://127.0.0.1:5000")
    print("   Auth routes: /api/auth/signup, /api/auth/login, /api/auth/profile")
    print("   EEG routes: /api/eeg/start, /api/eeg/stop, /api/eeg/data")
    print("Label classes:", label_encoder.classes_)
    

    app.run(host="0.0.0.0", port=5000)