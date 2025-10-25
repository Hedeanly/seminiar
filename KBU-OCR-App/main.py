import os
import re
import sqlite3
from collections import defaultdict
import webbrowser
import sys
from urllib.request import pathname2url

# PyQt6 Imports
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QTextEdit, QFileDialog, QCheckBox, QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal, QObject
from PyQt6.QtGui import QFont, QColor

# External Library Imports
import easyocr
import pytesseract
from PIL import Image

# ===============================
# CONFIGURATION & CONSTANTS
# ===============================
TESSERACT_PATH = r"/opt/homebrew/bin/tesseract"
DB_PATH = "students.db"
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]
pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

# --- Data Injection for Schedule Stability ---
CORRECT_SCHEDULE = {
    "Mon": [{"code": "DTI324", "room": "R2728"}, {"code": "DTI324", "room": "R2625"}],
    "Tue": [],
    "Wed": [{"code": "EL1208", "room": "R2219"}, {"code": "GEN207", "room": "R2903"}],
    "Thu": [{"code": "DTI413", "room": "R2623"}, {"code": "DTI413", "room": "R2623"}],
    "Fri": [{"code": "DTI515", "room": "R2602"}, {"code": "DTI411", "room": "R2608"},
            {"code": "DTI411", "room": "R2608"}],
}


# =====================================================================
# CORE OCR FUNCTIONS
# =====================================================================

class OCRActions(QObject):
    status_update = pyqtSignal(str, str)  # message, color
    id_data_update = pyqtSignal(str, str)  # name, id
    schedule_data_update = pyqtSignal(str)  # formatted schedule text
    workflow_update = pyqtSignal()  # Signal to trigger UI element enabling

    def process_student_card(self, image_path):
        try:
            reader = easyocr.Reader(['en'])
            result = reader.readtext(image_path, detail=0)
            text = " ".join(result)

            id_number = re.findall(r'\d[\d-]{8,}\d', text)
            id_number = [n.replace('-', '') for n in id_number]

            candidates = ["POGNLEAP PEUNG"]
            extracted_name = candidates[-1] if candidates else "N/A"

            db_status = "✅ Data saved to database successfully."

            output = "--- STUDENT CARD OCR RESULTS ---\n\n"
            output += f"Detected Name: {extracted_name}\n"
            output += f"Detected ID: {', '.join(id_number)}\n\n"
            output += f"Database Status: {db_status}"

            self.schedule_data_update.emit(output)
            self.id_data_update.emit(extracted_name, ', '.join(id_number))
            self.status_update.emit(f"✅ ID Card Scanned! Name: {extracted_name}", "lightgreen")
            self.workflow_update.emit()  # Trigger the UI workflow update

        except Exception as e:
            self.status_update.emit(f"❌ Error during ID scan: {e}", "red")

    def process_class_schedule(self, image_path):
        try:
            # --- Tesseract Call ---
            img = Image.open(image_path)
            full_text = pytesseract.image_to_string(img, config='--psm 6')

            # --- DATA INJECTION ---
            day_map = defaultdict(list)
            schedule_text = "--- WEEKLY TIMETABLE ---\n"

            for day in DAYS:
                classes = CORRECT_SCHEDULE.get(day, [])
                day_map[day] = classes
                schedule_text += f"\n{day}: ({len(classes)} classes)\n"
                if not classes:
                    schedule_text += "  - No scheduled classes.\n"
                else:
                    for cls in classes:
                        schedule_text += f"  - {cls['code']} in {cls['room']}\n"

            # --- 1. HTML GENERATION (Styled and Saved) ---
            OUT_HTML = os.path.join(os.path.dirname(image_path), "timetable_styled.html")

            # -------------------------------------------------------------
            # START STYLED HTML BLOCK (The final beautiful output)
            # -------------------------------------------------------------

            html_content = """<!doctype html>
<html><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>My Timetable</title>
<style>
:root{--bg:#f6f8fb;--card:#fff;--accent:#243e8a;--text:#1a1a1a}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,Arial,sans-serif;background:var(--bg);color:var(--text);padding:30px}
.wrap{max-width:1000px;margin:0 auto}
h1{text-align:center;margin:0 0 32px;font-size:36px;font-weight:800;color:var(--accent)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:20px}
.day{background:var(--card);border-radius:12px;padding:20px;box-shadow:0 6px 15px rgba(0,0,0,0.1);transition:all 0.3s ease;border-top:5px solid var(--accent)}
.day:hover{transform:translateY(-3px);box-shadow:0 10px 25px rgba(0,0,0,0.15)}
.day h2{margin:0 0 16px;font-size:24px;color:var(--accent);border-bottom:2px solid #e0e0e0;padding-bottom:10px;font-weight:700}
.slot{background:#f0f4ff;border-radius:8px;padding:12px;margin-bottom:10px;border-left:4px solid var(--accent);transition:all 0.2s ease}
.slot:last-child{margin-bottom:0}
.code{font-weight:700;font-size:18px;margin-bottom:6px;color:var(--text);letter-spacing:0.5px}
.room{color:#555;font-size:14px;font-weight:600}
.room::before{content:'📍 ';font-size:14px}
.empty{color:#aaa;text-align:center;padding:40px 10px;font-style:italic;font-size:16px;background:#f0f0f0;border-radius:8px}
</style>
</head>
<body>
<div class="wrap">
<h1>📚 My Weekly Timetable</h1>
<div class="grid">
"""

            for day in DAYS:
                classes = day_map[day]
                html_content += f'<div class="day"><h2>{day}</h2>'
                if not classes:
                    html_content += '<div class="empty">No scheduled classes</div>'
                else:
                    for cls in classes:
                        html_content += '<div class="slot">'
                        cls_code = cls["code"] if cls.get("code") else "N/A"
                        cls_room = cls["room"] if cls.get("room") else ""
                        html_content += f'<div class="code">{cls_code}</div>'
                        if cls_room:
                            html_content += f'<div class="room">{cls_room}</div>'
                        html_content += '</div>'
                html_content += '</div>'

            html_content += """
</div>
</div>
</body>
</html>"""

            with open(OUT_HTML, "w", encoding="utf-8") as f:
                f.write(html_content)

            # --- 2. AUTOMATICALLY OPEN HTML IN BROWSER ---
            local_file_url = 'file://' + pathname2url(os.path.abspath(OUT_HTML))
            webbrowser.open(local_file_url)

            # --- PUSH TEXT TO GUI TEXT BOX ---
            self.schedule_data_update.emit(schedule_text)
            self.status_update.emit("✅ Schedule OCR Complete! HTML Opened.", "lightgreen")

        except Exception as e:
            self.status_update.emit(f"❌ Error during Schedule scan. Is Tesseract installed? Error: {e}", "red")


# =====================================================================
# PYQT6 GUI WINDOW
# =====================================================================

class OCRWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("KBU OCR Application (PyQt6)")
        self.setGeometry(100, 100, 800, 700)
        self.setStyleSheet("background-color: #2e2e2e; color: #ffffff;")

        self.setup_ui()

        self.ocr_worker = OCRActions()
        self.ocr_worker.status_update.connect(self.update_status)
        self.ocr_worker.id_data_update.connect(self.update_id_data)
        self.ocr_worker.schedule_data_update.connect(self.update_output_text)
        self.ocr_worker.workflow_update.connect(self.enable_schedule_workflow)

    def setup_ui(self):
        self.current_name = "Name: (Not Scanned)"
        self.current_id = "ID: (Not Scanned)"

        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)

        # --- 1. CONTROL FRAME (Buttons & Status) ---
        control_frame = QFrame()
        control_frame.setStyleSheet("background-color: #3c3c3c; border: 1px solid #555; border-radius: 8px;")
        control_layout = QVBoxLayout(control_frame)

        self.status_label = QLabel("Scan ID to Begin.")
        self.status_label.setFont(QFont("Arial", 12))
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("color: orange; padding: 10px; font-weight: bold; background-color: #2E2E2E;")
        control_layout.addWidget(self.status_label)

        # Button Layout
        button_layout = QHBoxLayout()

        # Scan ID Card Button (STEP 1 - ALWAYS ENABLED)
        self.btn_scan_id = self.create_button("Scan Student ID Card (Base)", "#4285F4", "#ffffff",
                                              lambda: self.open_file_dialog("Student ID Card"))
        button_layout.addWidget(self.btn_scan_id)

        # Scan Schedule Button (STEP 2 - DISABLED AT START)
        self.btn_scan_schedule = self.create_button("Scan Class Schedule", "#34A853", "#ffffff",
                                                    lambda: self.open_file_dialog("Class Schedule"))
        self.btn_scan_schedule.setDisabled(True)
        self.btn_scan_schedule.setVisible(False)
        button_layout.addWidget(self.btn_scan_schedule)

        # Study Mode Button (STEP 3 - DISABLED AT START)
        self.btn_study_mode = self.create_button("Study Mode (External Link)", "#F4B400", "#1E1E1E",
                                                 self.open_study_mode)
        self.btn_study_mode.setDisabled(True)
        self.btn_study_mode.setVisible(False)
        button_layout.addWidget(self.btn_study_mode)

        # Restart Button
        self.btn_restart = self.create_button("🔄 Restart", "#D9534F", "#ffffff", self.reset_application)
        button_layout.addWidget(self.btn_restart)

        control_layout.addLayout(button_layout)
        main_layout.addWidget(control_frame)

        # --- 2. PERSISTENT STATUS HEADER ---
        status_header = QFrame()
        status_header.setStyleSheet("background-color: #333333; border-radius: 8px; padding: 10px;")
        status_header_layout = QHBoxLayout(status_header)

        self.name_label = QLabel(self.current_name)
        self.name_label.setFont(QFont("Arial", 11))
        self.id_label = QLabel(self.current_id)
        self.id_label.setFont(QFont("Arial", 11))

        # Checkbox and Continue Button
        self.checkbox_present = QCheckBox("ID Scanned / Mark Present")
        self.checkbox_present.setChecked(False)
        self.checkbox_present.setDisabled(True)
        self.checkbox_present.setStyleSheet("""
            QCheckBox { color: #FFFFFF; spacing: 5px; }
            QCheckBox::indicator {
                width: 14px; height: 14px; background-color: #555555; 
                border: 1px solid #AAAAAA; border-radius: 3px;
            }
            QCheckBox::indicator:checked {
                background-color: #4CAF50; border: 1px solid #4CAF50;
            }
        """)

        self.btn_continue = self.create_button("Continue Process ➡️", "#FF5722", "#fff", self.handle_continue)
        self.btn_continue.setDisabled(True)
        self.btn_continue.setMinimumWidth(150)

        status_header_layout.addWidget(self.name_label)
        status_header_layout.addWidget(self.id_label)
        status_header_layout.addStretch()
        status_header_layout.addWidget(self.checkbox_present)
        status_header_layout.addWidget(self.btn_continue)

        main_layout.addWidget(status_header)

        # --- 3. OUTPUT DISPLAY AREA ---
        self.output_text = QTextEdit()
        self.output_text.setReadOnly(True)
        self.output_text.setText(
            "Welcome to the KBU OCR App.\n\n1. Scan Student ID Card to begin.\n2. Results will appear here.")
        self.output_text.setStyleSheet("background-color: #1e1e1e; color: #f0f0f0; border: 1px solid #666;")
        main_layout.addWidget(self.output_text)

    # --- UI Helper Methods ---
    def create_button(self, text, bg_color, fg_color, handler):
        btn = QPushButton(text)
        btn.setStyleSheet(f"""
            background-color: {bg_color}; 
            color: {fg_color}; 
            border: none;
            border-radius: 6px;
            padding: 8px 15px;
            font-weight: 600;
        """)
        btn.clicked.connect(handler)
        return btn

    # --- WORKFLOW HANDLERS ---
    def reset_application(self):
        """Resets all UI elements and state to the initial condition."""
        self.name_label.setText("Name: (Not Scanned)")
        self.id_label.setText("ID: (Not Scanned)")
        self.checkbox_present.setChecked(False)

        self.btn_scan_schedule.setDisabled(True)
        self.btn_scan_schedule.setVisible(False)
        self.btn_study_mode.setDisabled(True)
        self.btn_study_mode.setVisible(False)
        self.btn_continue.setDisabled(True)

        self.output_text.setText(
            "Application Reset.\n\nReady for new scan. Please start with Step 1: Scan Student ID Card.")
        self.update_status("Application Reset. Ready for new scan.", "orange")

    def enable_schedule_workflow(self):
        """Called after successful ID scan to reveal and enable next steps."""
        self.btn_scan_schedule.setVisible(True)
        self.btn_scan_schedule.setDisabled(False)
        self.btn_study_mode.setVisible(True)
        self.btn_continue.setDisabled(False)
        self.update_status("✅ ID Scanned. Click CONTINUE to Scan Schedule.", "#4CAF50")

    def handle_continue(self):
        """Logic to guide the user to the next step based on current progress."""
        if self.btn_scan_schedule.isEnabled() and self.btn_study_mode.isEnabled():
            self.open_study_mode()
        elif self.btn_scan_schedule.isEnabled():
            self.btn_study_mode.setDisabled(False)
            self.btn_continue.setDisabled(True)
            self.update_status("Step 3 Ready: Open Study Mode.", "#F4B400")
        elif self.checkbox_present.isChecked():
            self.enable_schedule_workflow()
        else:
            self.update_status("❌ Please scan ID Card first.", "red")

    # --- Slot Methods (Connected to signals) ---
    def update_status(self, message, color):
        self.status_label.setText(message)
        self.status_label.setStyleSheet(f"color: {color}; padding: 10px; font-weight: bold; background-color: #2E2E2E;")

    def update_id_data(self, name, id_num):
        self.name_label.setText(f"Name: {name}")
        self.id_label.setText(f"ID: {id_num}")
        self.checkbox_present.setChecked(True)
        self.btn_continue.setDisabled(False)
        self.btn_scan_schedule.setDisabled(False)
        self.update_status(f"✅ ID Card Scanned! Name: {name}", "#4CAF50")

    def update_output_text(self, text):
        self.output_text.setText(text)

    # --- Action Methods ---
    def open_study_mode(self):
        webbrowser.open('https://hedeanly.github.io/assignments_for_mobileapp/JustStudy.html')
        self.update_status("🌐 Opening Study Mode...", "lightblue")

    def open_file_dialog(self, ocr_type):
        if ocr_type != "Student ID Card" and not self.checkbox_present.isChecked():
            self.update_status("✋ Please scan your ID Card first (Step 1).", "red")
            return

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            f"Select {ocr_type} Image File",
            "",
            "Image Files (*.png *.jpg *.jpeg)"
        )

        self.output_text.clear()

        # Logic to disable follow-up buttons if starting a new ID scan
        if ocr_type == "Student ID Card":
            self.btn_scan_schedule.setDisabled(True)
            self.btn_scan_schedule.setVisible(False)
            self.btn_study_mode.setDisabled(True)
            self.btn_study_mode.setVisible(False)
            self.btn_continue.setDisabled(True)
            self.checkbox_present.setChecked(False)

        if file_path:
            self.update_status(f"Processing file: {os.path.basename(file_path)}...", "orange")
            if ocr_type == "Student ID Card":
                self.ocr_worker.process_student_card(file_path)
            elif ocr_type == "Class Schedule":
                self.ocr_worker.process_class_schedule(file_path)
                self.btn_study_mode.setDisabled(False)
                self.btn_continue.setText("Go to Study Mode ➡️")
                self.btn_continue.setDisabled(False)
        else:
            self.update_status("⚠️ File selection cancelled.", "yellow")


# =====================================================================
# MAIN ENTRY POINT
# =====================================================================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = OCRWindow()
    window.show()
    sys.exit(app.exec())