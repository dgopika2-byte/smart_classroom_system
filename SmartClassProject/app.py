import cv2
import time
import threading
import numpy as np
from flask import Flask, render_template, Response, jsonify
from datetime import datetime

app = Flask(__name__)

# --- GLOBAL SYSTEM STATE ---
system_state = {
    "student_count": 0,
    "attentive_count": 0,
    "engagement_score": 0,  # Percentage (0-100)
    "temperature": 24.0,
    "lights": "OFF",
    "ac_status": "OFF",
    "mode": "AUTOMATIC"
}

history_log = []
attendance_log = []

# --- AI SETUP ---
# Load Face AND Eye Detectors
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye.xml')

camera = cv2.VideoCapture(0)

def generate_frames():
    global system_state
    
    while True:
        success, frame = camera.read()
        if not success:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
        
        total_students = len(faces)
        attentive_students = 0

        for (x, y, w, h) in faces:
            # Region of Interest (The Face)
            roi_gray = gray[y:y+h, x:x+w]
            roi_color = frame[y:y+h, x:x+w]
            
            # Detect Eyes within the face
            eyes = eye_cascade.detectMultiScale(roi_gray, 1.1, 10, minSize=(10, 10))
            
            # LOGIC: If eyes detected -> Attentive
            if len(eyes) >= 1:
                attentive_students += 1
                color = (0, 255, 0) # Green (Attentive)
                status_text = "Focus"
                # Draw eyes
                for (ex, ey, ew, eh) in eyes:
                    cv2.rectangle(roi_color, (ex, ey), (ex+ew, ey+eh), (255, 255, 0), 1)
            else:
                color = (0, 0, 255) # Red (Distracted)
                status_text = "Distracted"

            # Draw Face Box
            cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
            cv2.putText(frame, status_text, (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

        # Calculate Engagement Score
        score = 0
        if total_students > 0:
            score = int((attentive_students / total_students) * 100)
        
        system_state["student_count"] = total_students
        system_state["attentive_count"] = attentive_students
        system_state["engagement_score"] = score

        # Hardware Automation Logic
        if system_state["mode"] == "AUTOMATIC":
            if total_students > 0:
                system_state["lights"] = "ON"
                system_state["ac_status"] = "HIGH COOL" if total_students > 3 else "ECO MODE"
            else:
                system_state["lights"] = "OFF"
                system_state["ac_status"] = "OFF"

        # Overlay Global Score
        cv2.putText(frame, f"Engagement: {score}%", (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)

        ret, buffer = cv2.imencode('.jpg', frame)
        frame = buffer.tobytes()
        yield (b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

# --- DATA LOGGING ---
def update_sensors():
    while True:
        # Simulate Temp
        if system_state["ac_status"] != "OFF":
            system_state["temperature"] = round(max(18.0, system_state["temperature"] - 0.1), 1)
        else:
            system_state["temperature"] = round(min(30.0, system_state["temperature"] + 0.1), 1)

        # Log History
        timestamp = datetime.now().strftime("%H:%M:%S")
        history_log.append({
            "time": timestamp,
            "temp": system_state["temperature"],
            "score": system_state["engagement_score"] # Logging Engagement now
        })
        if len(history_log) > 20: history_log.pop(0)

        # Log Attendance
        if system_state["student_count"] > 0:
            if not attendance_log or attendance_log[0]['count'] != system_state["student_count"]:
                attendance_log.insert(0, {
                    "time": timestamp,
                    "event": "Class Update",
                    "count": f"{system_state['student_count']} Present",
                    "status": f"{system_state['engagement_score']}% Engagement"
                })
                if len(attendance_log) > 10: attendance_log.pop()

        time.sleep(2)

t = threading.Thread(target=update_sensors)
t.daemon = True
t.start()

# --- ROUTES ---
@app.route('/')
def index(): return render_template('dashboard.html')

@app.route('/video_feed')
def video_feed(): return Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/status')
def get_status(): return jsonify(system_state)

@app.route('/api/history')
def get_history(): return jsonify({"history": history_log, "attendance": attendance_log})

@app.route('/api/toggle_mode')
def toggle_mode():
    system_state["mode"] = "MANUAL" if system_state["mode"] == "AUTOMATIC" else "AUTOMATIC"
    return jsonify({"status": "success", "mode": system_state["mode"]})

if __name__ == '__main__':
    app.run(debug=True, port=5000)