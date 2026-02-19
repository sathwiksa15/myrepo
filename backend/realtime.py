import serial
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation
import time
import collections
import joblib
from scipy.signal import welch
from scipy.stats import skew, kurtosis, entropy
import serial.serialutil # For disconnection error

# ==============================
# 1️⃣ LOAD "MUSE" MODEL ARTIFACTS
# ==============================
try:
    # Load the original 23-feature model files
    model = joblib.load("model_23features.pkl")
    scaler = joblib.load("scaler_23features.pkl") 
    label_encoder = joblib.load("labelencoder_23features.pkl")
except FileNotFoundError as e:
    print(f"❌ Error loading model files: {e}")
    print("Please make sure 'model_23features.pkl', 'scaler_23features.pkl',")
    print("and 'labelencoder_23features.pkl' are in the same directory.")
    exit()

# ==============================
# 2️⃣ CONFIGURATION
# ==============================
PORT = "COM6"          # Change this to your Arduino port
BAUD_RATE = 115200
WINDOW_SIZE = 256      # Samples per window (must be 256)
SAMPLING_RATE = 256    # Must match Arduino sampling rate

# ==============================
# 3️⃣ SERIAL CONNECTION
# ==============================
try:
    ser = serial.Serial(PORT, BAUD_RATE, timeout=1)
    time.sleep(2)  # Wait for Arduino reset
    print(f"✅ Connected to {PORT} at {BAUD_RATE} baud.")
except Exception as e:
    print(f"❌ Error opening serial port: {e}")
    exit()

# ==============================
# 4️⃣ DATA BUFFER & GLOBAL FLAG
# ==============================
data_buffer = collections.deque(maxlen=WINDOW_SIZE)
is_running = True  # Global flag to manage running state
ani = None # Initialize ani to None

# ==============================
# 5️⃣ MATPLOTLIB SETUP
# ==============================
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6))
line1, = ax1.plot(range(WINDOW_SIZE), np.zeros(WINDOW_SIZE))
ax1.set_ylim(-200, 200)  # Adjust Y-lim as needed
ax1.set_title("Real-time EEG Signal")
ax1.set_xlabel("Samples")
ax1.set_ylabel("Amplitude")

freqs_plot = np.fft.rfftfreq(WINDOW_SIZE, 1/SAMPLING_RATE)
line2, = ax2.plot(freqs_plot, np.zeros(len(freqs_plot)))
ax2.set_xlim(0, 40)  # Show 0–40 Hz
ax2.set_ylim(0, 100) # Adjust Y-lim as needed
ax2.set_title("EEG Power Spectrum")
ax2.set_xlabel("Frequency (Hz)")
ax2.set_ylabel("Power")

text_box_state = ax2.text(0.5, 0.9, "State: ---\nPeak: --- Hz", 
                    transform=ax2.transAxes,
                    fontsize=14, ha="center", va="top",
                    bbox=dict(facecolor="white", alpha=0.7))

# ==============================
# 6️⃣ FEATURE EXTRACTION FUNCTION
# ==============================
def extract_features(signal):
    signal = np.array(signal)
    
    # --- Statistical Features ---
    mean_val = np.mean(signal)
    std_val = np.std(signal)
    var_val = np.var(signal)
    min_val = np.min(signal)
    max_val = np.max(signal)
    skew_val = skew(signal)
    kurt_val = kurtosis(signal)
    rms_val = np.sqrt(np.mean(signal**2))

    # --- Hjorth Parameters ---
    diff0 = signal
    diff1 = np.diff(signal)
    diff2 = np.diff(diff1)

    var0 = np.var(diff0)
    var1 = np.var(diff1)
    var2 = np.var(diff2)

    activity = var0
    mobility = np.sqrt(var1 / (var0 + 1e-6))
    complexity = np.sqrt(var2 / (var1 + 1e-6)) / (mobility + 1e-6)

    # --- Sample Entropy (Placeholder) ---
    ent_val = entropy(np.abs(signal) + 1e-6) 
    
    # --- Frequency-Domain Features ---
    freqs, psd = welch(signal, fs=SAMPLING_RATE, nperseg=WINDOW_SIZE)
    
    def bandpower(fmin, fmax):
        mask = (freqs >= fmin) & (freqs <= fmax)
        return np.trapezoid(psd[mask], freqs[mask])

    delta_power = bandpower(0.5, 4)
    theta_power = bandpower(4, 8)
    alpha_power = bandpower(8, 12)
    beta_power = bandpower(13, 30)
    
    total_power = delta_power + theta_power + alpha_power + beta_power
    if total_power == 0:
        total_power = 1e-6

    # --- Ratios and Relative Powers ---
    theta_alpha = theta_power / (alpha_power + 1e-6)
    beta_alpha = beta_power / (alpha_power + 1e-6)
    beta_theta = beta_power / (theta_power + 1e-6)
    
    delta_rel = delta_power / total_power
    theta_rel = theta_power / total_power
    alpha_rel = alpha_power / total_power
    beta_rel = beta_power / total_power

    # --- Assemble Feature Vector ---
    feature_vector = [
        mean_val, std_val, var_val, min_val, max_val, skew_val, kurt_val,
        rms_val, activity, mobility, complexity, ent_val,
        delta_power, theta_power, alpha_power, beta_power,
        theta_alpha, beta_alpha, beta_theta,
        delta_rel, theta_rel, alpha_rel, beta_rel
    ]
    
    return np.array(feature_vector)


# ==============================
# 7️⃣ UPDATE FUNCTION (FIXED)
# ==============================
def update(frame):
    global is_running
    
    if not is_running:
        return line1, line2, text_box_state

    try:
        line_bytes = ser.readline().decode("utf-8").strip()
        
        if line_bytes:
            try:
                value = float(line_bytes.split()[0])
            except (ValueError, IndexError):
                return line1, line2, text_box_state
                
            data_buffer.append(value)
                
            if len(data_buffer) == WINDOW_SIZE:
                signal = np.array(data_buffer)

                # --- Update Plots ---
                line1.set_ydata(signal)
                freqs_psd, psd = welch(signal, fs=SAMPLING_RATE, nperseg=WINDOW_SIZE)
                line2.set_ydata(psd)
                ax2.set_ylim(0, np.max(psd[freqs_psd <= 40]) * 1.1 + 1e-6) 

                # --- Find Peak Frequency ---
                peak_display = "Peak: --- Hz"
                try:
                    mask = (freqs_psd <= 40)
                    peak_index = np.argmax(psd[mask])
                    peak_hz = freqs_psd[mask][peak_index]
                    
                    if 0.5 <= peak_hz <= 4: dominant_band = "Delta"
                    elif 4 < peak_hz <= 8: dominant_band = "Theta"
                    elif 8 < peak_hz <= 12: dominant_band = "Alpha"
                    elif 12 < peak_hz <= 30: dominant_band = "Beta"
                    else: dominant_band = "Other"
                    
                    peak_display = f"Peak: {peak_hz:.1f} Hz ({dominant_band})"
                except Exception as e:
                    print(f"Peak freq error: {e}")

                # --- Extract and Scale Features ---
                features = extract_features(signal).reshape(1, -1)
                
                if not np.all(np.isfinite(features)):
                    print("⚠️ Skipping prediction due to NaN/Inf in features.")
                    return line1, line2, text_box_state

                features_scaled = scaler.transform(features)

                # --- Predict Mental State ---
                pred = model.predict(features_scaled)
                state = label_encoder.inverse_transform(pred)[0]
                
                if state == 'relaxed':
                    state_display = 'Relaxed'
                    color = 'blue'
                elif state == 'neutral':
                    state_display = 'Neutral'
                    color = 'gray'
                elif state == 'concentrated':
                    state_display = 'Concentrated'
                    color = 'red'
                else:
                    state_display = state.capitalize()
                    color = 'black'

                # --- Update text box ---
                final_display_text = f"State: {state_display}\n{peak_display}"
                text_box_state.set_text(final_display_text)
                text_box_state.set_color(color)

    except serial.serialutil.SerialException as e:
        is_running = False
        print(f"\n❌ DEVICE DISCONNECTED: {e}")
        text_box_state.set_text("State: DISCONNECTED")
        text_box_state.set_color("black")
        
        # --- THIS IS THE FIX ---
        # The 'if' statement is now 'if ani is not None:'
        # and the line after it is correctly indented.
        if ani is not None: 
            ani.event_source.stop() 
        # --- END FIX ---
        
    except Exception as e:
        print(f"⚠️ Error in update loop: {e}")
        
    return line1, line2, text_box_state

# ==============================
# 8️⃣ START ANIMATION
# ==============================
print("🚀 Starting real-time analysis...")
ani = animation.FuncAnimation(fig, update, interval=50, blit=True)
plt.tight_layout()
plt.show()

# --- Cleanly close port on exit ---
is_running = False
if ser.is_open:
    ser.close()
print("Serial port closed. Exiting.")
