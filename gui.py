
import customtkinter as ctk
import tkinter as tk
import cv2
import mediapipe as mp
import numpy as np
import threading
import queue
import time
import csv
import winsound
import os

from PIL import Image, ImageTk
from pathlib import Path
from datetime import datetime
from collections import deque, Counter
from tkinter import messagebox

from phone_detector import PhoneDetector
from eye_detector import EyeDetector

from database import (
    initialize_database,
    start_session,
    save_warning,
    finish_session,
    get_all_sessions,
    get_session_warnings
)

from pdf_report import generate_pdf_report


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

BASE_DIR = Path(__file__).resolve().parent
REPORT_DIR = BASE_DIR / "reports"
PDF_DIR = REPORT_DIR / "pdf"

REPORT_DIR.mkdir(parents=True, exist_ok=True)
PDF_DIR.mkdir(parents=True, exist_ok=True)

WARNING_DELAY = 1.0
CALIBRATION_SECONDS = 5.0

BG = "#0F172A"
PANEL = "#1E293B"
BLUE = "#60A5FA"
GREEN = "#4ADE80"
RED = "#F87171"
WHITE = "#F8FAFC"
GRAY = "#94A3B8"
YELLOW = "#FACC15"

HEAD_EVENTS = [
    "Looking Left",
    "Looking Right",
    "Looking Up",
    "Looking Down"
]

EYE_EVENTS = [
    "Eyes Looking Left",
    "Eyes Looking Right",
    "Eyes Looking Up",
    "Eyes Looking Down"
]


def timer_text(seconds):

    hours, remainder = divmod(
        max(0, int(seconds or 0)), 3600
    )

    minutes, seconds = divmod(remainder, 60)

    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


class ExamMonitor(ctk.CTk):

    def __init__(self):

        super().__init__()

        initialize_database()

        self.title("AI Cheating Detection System")
        self.geometry("1280x720")
        self.minsize(950, 600)
        self.configure(fg_color=BG)

        self.running = False
        self.closing = False
        self.fullscreen = False

        self.stop_event = threading.Event()
        self.recalibrate_event = threading.Event()

        self.frames = queue.Queue(maxsize=1)
        self.messages = queue.Queue()

        self.alarm_lock = threading.Lock()
        self.pdf_lock = threading.Lock()

        self.camera_image = None
        self.worker = None
        self.update_job = None

        self.build_interface()

        self.after(
            100,
            lambda: self.state("zoomed")
        )

        self.protocol(
            "WM_DELETE_WINDOW",
            self.close_application
        )

        self.bind(
            "<F11>",
            lambda event: self.toggle_fullscreen()
        )

        self.bind(
            "<Escape>",
            lambda event: self.exit_fullscreen()
        )

        self.update_job = self.after(
            30, self.update_interface
        )

    # ==========================================
    # GUI DESIGN
    # ==========================================

    def build_interface(self):

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        header = ctk.CTkFrame(
            self, fg_color=PANEL
        )

        header.grid(
            row=0, column=0,
            padx=10, pady=4,
            sticky="ew"
        )

        ctk.CTkLabel(
            header,
            text="AI EXAM MONITOR",
            font=("Segoe UI", 24, "bold"),
            text_color=BLUE
        ).pack(
            side="left",
            padx=15, pady=4
        )

        ctk.CTkLabel(
            header,
            text="AI Monitoring | SQLite | PDF Reports",
            text_color=GRAY
        ).pack(
            side="right",
            padx=15
        )

        # STUDENT DETAILS

        student = ctk.CTkFrame(
            self, fg_color=PANEL
        )

        student.grid(
            row=1, column=0,
            padx=10, pady=3,
            sticky="ew"
        )

        self.entries = []

        for i, title in enumerate([
            "Student Name",
            "Registration Number",
            "Examination Name"
        ]):

            student.grid_columnconfigure(
                i, weight=1
            )

            ctk.CTkLabel(
                student,
                text=title,
                height=20,
                text_color=GRAY
            ).grid(
                row=0, column=i,
                padx=8,
                sticky="w"
            )

            entry = ctk.CTkEntry(
                student,
                placeholder_text=title,
                height=30
            )

            entry.grid(
                row=1, column=i,
                padx=8,
                pady=(0, 6),
                sticky="ew"
            )

            self.entries.append(entry)

        # MAIN AREA

        main = ctk.CTkFrame(
            self,
            fg_color="transparent"
        )

        main.grid(
            row=2, column=0,
            padx=10, pady=4,
            sticky="nsew"
        )

        main.grid_columnconfigure(
            0, weight=3, uniform="main"
        )

        main.grid_columnconfigure(
            1, weight=2, uniform="main"
        )

        main.grid_rowconfigure(
            0, weight=1
        )

        main.grid_propagate(False)

        # WEBCAM AREA

        camera = ctk.CTkFrame(
            main,
            fg_color="#020617",
            width=1,
            height=1
        )

        camera.grid(
            row=0, column=0,
            padx=(0, 5),
            sticky="nsew"
        )

        camera.grid_columnconfigure(
            0, weight=1
        )

        camera.grid_rowconfigure(
            1, weight=1
        )

        camera.grid_propagate(False)

        ctk.CTkLabel(
            camera,
            text="LIVE WEBCAM",
            text_color=GREEN,
            font=("Segoe UI", 15, "bold"),
            height=24
        ).grid(
            row=0, column=0,
            pady=3
        )

        # FIXED: STANDARD TKINTER CAMERA LABEL

        self.camera_label = tk.Label(
            camera,
            text="Click Start Exam",
            bg="#020617",
            fg=WHITE,
            font=("Segoe UI", 18),
            borderwidth=0,
            highlightthickness=0,
            anchor="center"
        )

        self.camera_label.grid(
            row=1, column=0,
            padx=4, pady=4,
            sticky="nsew"
        )

        # LIVE DASHBOARD

        dashboard = ctk.CTkFrame(
            main, fg_color=PANEL
        )

        dashboard.grid(
            row=0, column=1,
            padx=(5, 0),
            sticky="nsew"
        )

        for column in range(2):

            dashboard.grid_columnconfigure(
                column, weight=1
            )

        ctk.CTkLabel(
            dashboard,
            text="LIVE MONITORING",
            font=("Segoe UI", 17, "bold"),
            text_color=BLUE,
            height=25
        ).grid(
            row=0, column=0,
            columnspan=2,
            pady=3
        )

        self.labels = {}

        self.initial = {
            "status": "Ready",
            "head": "Not Active",
            "eyes": "Not Active",
            "faces": "0",
            "phones": "0",
            "fps": "0 FPS",
            "timer": "00:00:00"
        }

        fields = [
            ("status", "System Status"),
            ("head", "Head Direction"),
            ("eyes", "Eye Direction"),
            ("faces", "Faces Detected"),
            ("phones", "Phones Detected"),
            ("fps", "Performance"),
            ("timer", "Exam Duration")
        ]

        for i, (key, title) in enumerate(
            fields, start=1
        ):

            ctk.CTkLabel(
                dashboard,
                text=title,
                text_color=GRAY,
                height=20,
                font=("Segoe UI", 12)
            ).grid(
                row=i, column=0,
                padx=8,
                sticky="w"
            )

            label = ctk.CTkLabel(
                dashboard,
                text=self.initial[key],
                font=("Segoe UI", 12, "bold"),
                height=20,
                wraplength=190
            )

            label.grid(
                row=i, column=1,
                padx=8,
                sticky="e"
            )

            self.labels[key] = label

        # WARNING STATISTICS

        stats = ctk.CTkFrame(
            dashboard,
            fg_color="transparent"
        )

        stats.grid(
            row=8, column=0,
            columnspan=2,
            padx=4, pady=3,
            sticky="nsew"
        )

        dashboard.grid_rowconfigure(
            8, weight=1
        )

        for column in range(3):

            stats.grid_columnconfigure(
                column,
                weight=1,
                uniform="cards"
            )

        for row in range(2):

            stats.grid_rowconfigure(
                row, weight=1
            )

        counters = [
            ("total", "Total Warnings"),
            ("head_count", "Head Warnings"),
            ("eye_count", "Eye Warnings"),
            ("phone_count", "Phone Warnings"),
            ("missing", "Missing Face"),
            ("multiple", "Multiple Faces")
        ]

        self.counter_keys = {
            key for key, title in counters
        }

        for i, (key, title) in enumerate(counters):

            card = ctk.CTkFrame(
                stats, fg_color=BG
            )

            card.grid(
                row=i // 3,
                column=i % 3,
                padx=2, pady=2,
                sticky="nsew"
            )

            ctk.CTkLabel(
                card,
                text=title,
                font=("Segoe UI", 10),
                text_color=GRAY,
                height=17
            ).pack()

            label = ctk.CTkLabel(
                card,
                text="0",
                font=("Segoe UI", 22, "bold"),
                text_color=GREEN,
                height=27
            )

            label.pack()

            self.labels[key] = label

        # CONTROL BUTTONS

        controls = ctk.CTkFrame(
            self, fg_color=PANEL
        )

        controls.grid(
            row=3, column=0,
            padx=10, pady=3,
            sticky="ew"
        )

        buttons = [
            (
                "Start Exam",
                "#15803D",
                self.start_exam,
                "normal"
            ),
            (
                "Stop Exam",
                "#B91C1C",
                self.stop_exam,
                "disabled"
            ),
            (
                "Recalibrate",
                "#1D4ED8",
                self.recalibrate,
                "disabled"
            ),
            (
                "Test Alarm",
                "#334155",
                self.trigger_alarm,
                "normal"
            ),
            (
                "CSV Reports",
                "#334155",
                self.open_reports,
                "normal"
            ),
            (
                "Exam History",
                "#7C3AED",
                self.open_exam_history,
                "normal"
            ),
            (
                "PDF Reports",
                "#0E7490",
                self.open_pdf_reports,
                "normal"
            ),
            (
                "Full Screen",
                "#334155",
                self.toggle_fullscreen,
                "normal"
            )
        ]

        created = []

        for i, (
            title, color, command, state
        ) in enumerate(buttons):

            controls.grid_columnconfigure(
                i, weight=1
            )

            button = ctk.CTkButton(
                controls,
                text=title,
                fg_color=color,
                command=command,
                state=state,
                width=70,
                height=32,
                font=("Segoe UI", 11, "bold")
            )

            button.grid(
                row=0, column=i,
                padx=3, pady=5,
                sticky="ew"
            )

            created.append(button)

        self.start_button = created[0]
        self.stop_button = created[1]
        self.calibrate_button = created[2]

        # WARNING HISTORY

        history = ctk.CTkFrame(
            self, fg_color=PANEL
        )

        history.grid(
            row=4, column=0,
            padx=10, pady=4,
            sticky="ew"
        )

        ctk.CTkLabel(
            history,
            text="WARNING AND REPORT HISTORY",
            text_color=BLUE,
            font=("Segoe UI", 13, "bold"),
            height=20
        ).pack(
            anchor="w",
            padx=8
        )

        self.history = ctk.CTkTextbox(
            history,
            height=65,
            fg_color="#020617",
            font=("Consolas", 12)
        )

        self.history.pack(
            fill="x",
            padx=6, pady=4
        )

        self.history.configure(
            state="disabled"
        )

    # ==========================================
    # SAFE CAMERA IMAGE RESET
    # ==========================================

    def clear_camera(self, text="Webcam Stopped"):

        self.camera_label.configure(
            image="",
            text=text
        )

        self.camera_image = None

    def clear_frame_queue(self):

        while True:

            try:

                self.frames.get_nowait()

            except queue.Empty:

                break

    # ==========================================
    # FULL SCREEN
    # ==========================================

    def toggle_fullscreen(self):

        self.fullscreen = not self.fullscreen

        self.attributes(
            "-fullscreen",
            self.fullscreen
        )

    def exit_fullscreen(self):

        self.fullscreen = False

        self.attributes(
            "-fullscreen",
            False
        )

    # ==========================================
    # START EXAM
    # ==========================================

    def start_exam(self):

        if self.running or self.closing:

            return

        if (
            self.worker is not None
            and self.worker.is_alive()
        ):

            return

        name, registration, exam = [
            entry.get().strip()
            for entry in self.entries
        ]

        if not all((name, registration, exam)):

            self.labels["status"].configure(
                text="Enter all student details",
                text_color=RED
            )

            return

        self.clear_frame_queue()

        self.clear_camera(
            "Starting Webcam..."
        )

        self.running = True

        self.stop_event.clear()
        self.recalibrate_event.clear()

        self.start_button.configure(
            state="disabled"
        )

        self.stop_button.configure(
            state="normal"
        )

        self.calibrate_button.configure(
            state="normal"
        )

        for entry in self.entries:

            entry.configure(
                state="disabled"
            )

        for key, value in self.initial.items():

            self.labels[key].configure(
                text=value,
                text_color=WHITE
            )

        for key in self.counter_keys:

            self.labels[key].configure(
                text="0",
                text_color=GREEN
            )

        self.labels["status"].configure(
            text="Loading AI Models...",
            text_color=YELLOW
        )

        self.history.configure(state="normal")
        self.history.delete("1.0", "end")
        self.history.configure(state="disabled")

        session_id = datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        self.worker = threading.Thread(
            target=self.monitor_exam,
            args=(
                name,
                registration,
                exam,
                session_id
            ),
            daemon=True
        )

        self.worker.start()

    # ==========================================
    # STOP EXAM
    # ==========================================

    def stop_exam(self):

        if not self.running:

            return

        self.stop_event.set()

        self.stop_button.configure(
            state="disabled"
        )

        self.calibrate_button.configure(
            state="disabled"
        )

        self.labels["status"].configure(
            text="Saving Exam and PDF...",
            text_color=YELLOW
        )

        self.clear_frame_queue()

        self.clear_camera(
            "Saving Examination..."
        )

    def recalibrate(self):

        if (
            self.running
            and not self.stop_event.is_set()
        ):

            self.recalibrate_event.set()

    # ==========================================
    # AUDIO ALARM
    # ==========================================

    def trigger_alarm(self):

        def play():

            if not self.alarm_lock.acquire(
                blocking=False
            ):

                return

            try:

                for _ in range(3):

                    winsound.Beep(1500, 400)
                    time.sleep(0.1)

            except RuntimeError:

                pass

            finally:

                self.alarm_lock.release()

        threading.Thread(
            target=play,
            daemon=True
        ).start()

    # ==========================================
    # HEAD DETECTION
    # ==========================================

    @staticmethod
    def get_face_ratios(face):

        landmarks = face.landmark

        left, right = sorted((
            landmarks[234].x,
            landmarks[454].x
        ))

        width = right - left

        height = (
            landmarks[152].y
            - landmarks[10].y
        )

        if width <= 0 or height <= 0:

            return None

        horizontal = (
            landmarks[1].x - left
        ) / width

        vertical = (
            landmarks[1].y
            - landmarks[10].y
        ) / height

        return horizontal, vertical

    @staticmethod
    def detect_head(h, v, bh, bv):

        dh = h - bh
        dv = v - bv

        hs = abs(dh) / 0.12

        vs = abs(dv) / (
            0.06 if dv < 0 else 0.12
        )

        if max(hs, vs) <= 1:

            return "Looking Forward"

        if hs >= vs:

            return (
                "Looking Left"
                if dh < 0
                else "Looking Right"
            )

        return (
            "Looking Up"
            if dv < 0
            else "Looking Down"
        )

    # ==========================================
    # AI MONITORING WORKER
    # ==========================================

    def monitor_exam(
        self,
        name,
        registration,
        exam,
        session_id
    ):

        cap = None
        mesh = None
        phone = None

        error = None
        session_saved = False

        counts = Counter()
        starts = {}
        logged = set()

        calibrated = False

        calibration_start = None
        exam_start = None
        previous_time = None

        samples_h = []
        samples_v = []

        history_h = deque(maxlen=3)
        history_v = deque(maxlen=3)

        baseline_h = 0.5
        baseline_v = 0.5

        fps = 0.0

        try:

            start_session(
                session_id,
                name,
                registration,
                exam
            )

            session_saved = True

            cv2.setNumThreads(1)

            phone = PhoneDetector()
            eyes = EyeDetector()

            eyes.horizontal_history = deque(
                maxlen=3
            )

            eyes.vertical_history = deque(
                maxlen=3
            )

            mesh = mp.solutions.face_mesh.FaceMesh(
                static_image_mode=False,
                max_num_faces=2,
                refine_landmarks=True,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )

            cap = cv2.VideoCapture(
                0, cv2.CAP_DSHOW
            )

            cap.set(
                cv2.CAP_PROP_FRAME_WIDTH, 640
            )

            cap.set(
                cv2.CAP_PROP_FRAME_HEIGHT, 480
            )

            cap.set(
                cv2.CAP_PROP_FPS, 30
            )

            cap.set(
                cv2.CAP_PROP_BUFFERSIZE, 1
            )

            if not cap.isOpened():

                raise RuntimeError(
                    "Unable to open webcam"
                )

            report_path = (
                REPORT_DIR /
                f"exam_{session_id}.csv"
            )

            with open(
                report_path,
                "w",
                newline="",
                encoding="utf-8"
            ) as file:

                writer = csv.writer(file)

                writer.writerow([
                    "Session ID",
                    "Student Name",
                    "Registration Number",
                    "Exam Name",
                    "Date",
                    "Time",
                    "Event",
                    "Duration",
                    "Warning Number"
                ])

                while not self.stop_event.is_set():

                    success, frame = cap.read()

                    if not success:

                        raise RuntimeError(
                            "Unable to capture webcam"
                        )

                    if self.stop_event.is_set():

                        break

                    frame = cv2.flip(frame, 1)

                    phones = phone.detect(frame)

                    rgb = cv2.cvtColor(
                        frame,
                        cv2.COLOR_BGR2RGB
                    )

                    rgb.flags.writeable = False

                    result = mesh.process(rgb)

                    faces = (
                        result.multi_face_landmarks
                        or []
                    )

                    now = time.monotonic()

                    face_count = len(faces)
                    phone_count = len(phones)

                    if (
                        previous_time is not None
                        and now > previous_time
                    ):

                        current_fps = (
                            1 / (now - previous_time)
                        )

                        fps = (
                            current_fps
                            if fps == 0
                            else 0.8 * fps
                            + 0.2 * current_fps
                        )

                    previous_time = now

                    active = set()

                    head = "Unavailable"
                    eye = "Unavailable"
                    status = "Normal Activity"

                    # RECALIBRATION

                    if self.recalibrate_event.is_set():

                        self.recalibrate_event.clear()

                        calibrated = False
                        calibration_start = None

                        samples_h.clear()
                        samples_v.clear()

                        history_h.clear()
                        history_v.clear()

                        eyes.reset()

                        starts.clear()
                        logged.clear()

                    # DRAW FACIAL LANDMARKS

                    for face in faces:

                        mp.solutions.drawing_utils.draw_landmarks(
                            image=frame,
                            landmark_list=face,
                            connections=mp.solutions.face_mesh.FACEMESH_CONTOURS,
                            landmark_drawing_spec=None,
                            connection_drawing_spec=mp.solutions.drawing_utils.DrawingSpec(
                                color=(0, 255, 0),
                                thickness=1
                            )
                        )

                        if len(face.landmark) >= 478:

                            eyes.draw(frame, face)

                    frame = phone.draw(
                        frame, phones
                    )

                    # CALIBRATION

                    if not calibrated:

                        head = "Calibrating"
                        eye = "Calibrating"

                        ratios = (
                            self.get_face_ratios(faces[0])
                            if face_count == 1
                            else None
                        )

                        if ratios is None:

                            calibration_start = None

                            samples_h.clear()
                            samples_v.clear()

                            eyes.reset()

                            status = "Keep one face visible"

                        else:

                            if calibration_start is None:

                                calibration_start = now

                            h, v = ratios

                            samples_h.append(h)
                            samples_v.append(v)

                            eyes.calibrate(faces[0])

                            elapsed = (
                                now - calibration_start
                            )

                            remaining = max(
                                0,
                                CALIBRATION_SECONDS
                                - elapsed
                            )

                            status = (
                                f"Look at Centre: "
                                f"{remaining:.1f}s"
                            )

                            if (
                                elapsed >= CALIBRATION_SECONDS
                                and len(samples_h) >= 10
                            ):

                                if eyes.finish_calibration():

                                    baseline_h = float(
                                        np.median(samples_h)
                                    )

                                    baseline_v = float(
                                        np.median(samples_v)
                                    )

                                    calibrated = True

                                    if exam_start is None:

                                        exam_start = now

                                    status = "Monitoring Started"

                                else:

                                    status = "Keep eyes visible"

                    # MISSING FACE

                    elif face_count == 0:

                        head = "No Face Detected"

                        active.add(
                            "Face Missing"
                        )

                        history_h.clear()
                        history_v.clear()

                        eyes.horizontal_history.clear()
                        eyes.vertical_history.clear()

                    # MULTIPLE FACES

                    elif face_count > 1:

                        head = "Multiple Faces"

                        active.add(
                            "Multiple Persons Detected"
                        )

                        history_h.clear()
                        history_v.clear()

                        eyes.horizontal_history.clear()
                        eyes.vertical_history.clear()

                    # HEAD AND EYE DETECTION

                    else:

                        face = faces[0]

                        ratios = self.get_face_ratios(
                            face
                        )

                        if ratios is None:

                            history_h.clear()
                            history_v.clear()

                            eyes.horizontal_history.clear()
                            eyes.vertical_history.clear()

                            status = "Head Tracking Unavailable"

                        else:

                            h, v = ratios

                            history_h.append(h)
                            history_v.append(v)

                            head = self.detect_head(
                                float(np.median(history_h)),
                                float(np.median(history_v)),
                                baseline_h,
                                baseline_v
                            )

                            if head in HEAD_EVENTS:

                                active.add(head)

                            if head == "Looking Forward":

                                eye = eyes.detect(face)

                                if eye in EYE_EVENTS:

                                    active.add(eye)

                                elif eye != "Eyes Forward":

                                    status = "Eye Tracking Unavailable"

                            else:

                                eye = "Head Movement Active"

                                eyes.horizontal_history.clear()
                                eyes.vertical_history.clear()

                    # PHONE DETECTION

                    if phone_count > 0:

                        active.add(
                            "Mobile Phone Detected"
                        )

                    # RESET INACTIVE WARNINGS

                    for event in list(starts):

                        if event not in active:

                            starts.pop(event, None)
                            logged.discard(event)

                    warning = False

                    # ONE-SECOND WARNING SYSTEM

                    for event in sorted(active):

                        if self.stop_event.is_set():

                            break

                        starts.setdefault(
                            event, now
                        )

                        duration = (
                            now - starts[event]
                        )

                        if duration < WARNING_DELAY:

                            continue

                        warning = True

                        if event in logged:

                            continue

                        warning_number = (
                            sum(counts.values()) + 1
                        )

                        timestamp = datetime.now()

                        save_warning(
                            session_id,
                            event,
                            duration,
                            warning_number
                        )

                        counts[event] += 1

                        logged.add(event)

                        writer.writerow([
                            session_id,
                            name,
                            registration,
                            exam,
                            timestamp.strftime(
                                "%Y-%m-%d"
                            ),
                            timestamp.strftime(
                                "%H:%M:%S"
                            ),
                            event,
                            round(duration, 2),
                            warning_number
                        ])

                        file.flush()

                        message = (
                            f"{timestamp:%H:%M:%S}  "
                            f"{event}  "
                            f"{duration:.2f}s"
                        )

                        self.messages.put(
                            ("warning", message)
                        )

                        self.trigger_alarm()

                    if warning:

                        status = "WARNING: Review Required"

                    elif active and calibrated:

                        status = "Monitoring Activity"

                    elapsed = (
                        now - exam_start
                        if exam_start is not None
                        else 0
                    )

                    statistics = {

                        "status": status,

                        "head": head,

                        "eyes": eye,

                        "faces": str(face_count),

                        "phones": str(phone_count),

                        "fps": f"{fps:.1f} FPS",

                        "timer": timer_text(elapsed),

                        "total": str(
                            sum(counts.values())
                        ),

                        "head_count": str(sum(
                            counts[event]
                            for event in HEAD_EVENTS
                        )),

                        "eye_count": str(sum(
                            counts[event]
                            for event in EYE_EVENTS
                        )),

                        "phone_count": str(
                            counts["Mobile Phone Detected"]
                        ),

                        "missing": str(
                            counts["Face Missing"]
                        ),

                        "multiple": str(
                            counts["Multiple Persons Detected"]
                        )
                    }

                    if self.stop_event.is_set():

                        break

                    try:

                        self.frames.get_nowait()

                    except queue.Empty:

                        pass

                    try:

                        self.frames.put_nowait(
                            (frame, statistics)
                        )

                    except queue.Full:

                        pass

        except Exception as exc:

            error = str(exc)

            print(
                "Monitoring Error:", error
            )

        finally:

            duration = (
                time.monotonic() - exam_start
                if exam_start is not None
                else 0
            )

            # RELEASE ALL CAMERA RESOURCES

            resources = [
                (cap, "release"),
                (mesh, "close"),
                (phone, "close")
            ]

            for resource, method in resources:

                if resource is not None:

                    try:

                        getattr(resource, method)()

                    except Exception as exc:

                        error = error or str(exc)

            # SAVE COMPLETED SESSION

            if session_saved:

                database_finished = False

                try:

                    if error:

                        final_status = "Error"

                    elif exam_start is None:

                        final_status = (
                            "Stopped Before Calibration"
                        )

                    else:

                        final_status = "Completed"

                    finish_session(
                        session_id,
                        duration,
                        final_status
                    )

                    database_finished = True

                except Exception as exc:

                    error = (
                        f"{error or ''} "
                        f"Database: {exc}"
                    ).strip()

                # GENERATE PDF AUTOMATICALLY

                if database_finished:

                    try:

                        with self.pdf_lock:

                            pdf_path = generate_pdf_report(
                                session_id
                            )

                        self.messages.put(
                            ("pdf_ready", str(pdf_path))
                        )

                    except Exception as exc:

                        self.messages.put(
                            ("pdf_error", str(exc))
                        )

            self.messages.put(
                ("finished", error)
            )

    # ==========================================
    # HISTORY MESSAGES
    # ==========================================

    def add_history(self, message):

        self.history.configure(
            state="normal"
        )

        self.history.insert(
            "end", message + "\n"
        )

        self.history.see("end")

        self.history.configure(
            state="disabled"
        )

    # ==========================================
    # FIXED WEBCAM DISPLAY
    # ==========================================

    def display_camera_frame(self, frame):

        image = Image.fromarray(
            cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2RGB
            )
        )

        available_width = max(
            1,
            self.camera_label.winfo_width() - 8
        )

        available_height = max(
            1,
            self.camera_label.winfo_height() - 8
        )

        scale = min(
            available_width / image.width,
            available_height / image.height
        )

        width = max(
            1, int(image.width * scale)
        )

        height = max(
            1, int(image.height * scale)
        )

        image = image.resize(
            (width, height),
            Image.Resampling.BILINEAR
        )

        # CREATE IMAGE IN THE MAIN TK INTERPRETER

        new_image = ImageTk.PhotoImage(
            image=image,
            master=self.camera_label
        )

        # ATTACH NEW IMAGE BEFORE RELEASING OLD IMAGE

        self.camera_label.configure(
            image=new_image,
            text=""
        )

        self.camera_image = new_image

    # ==========================================
    # UPDATE DASHBOARD
    # ==========================================

    def update_statistics(self, statistics):

        for key, value in statistics.items():

            color = WHITE

            if key == "status":

                if self.stop_event.is_set():

                    continue

                if value.startswith("WARNING"):

                    color = RED

                elif value == "Normal Activity":

                    color = GREEN

                else:

                    color = YELLOW

            elif key in self.counter_keys:

                color = (
                    RED if int(value)
                    else GREEN
                )

            elif key == "timer":

                color = BLUE

            elif value in (
                "Looking Forward",
                "Eyes Forward"
            ):

                color = GREEN

            self.labels[key].configure(
                text=value,
                text_color=color
            )

    # ==========================================
    # SAFE GUI UPDATE LOOP
    # ==========================================

    def update_interface(self):

        self.update_job = None

        try:

            try:

                frame, statistics = (
                    self.frames.get_nowait()
                )

            except queue.Empty:

                frame = None
                statistics = None

            if (
                frame is not None
                and self.running
                and not self.stop_event.is_set()
            ):

                try:

                    self.display_camera_frame(
                        frame
                    )

                except tk.TclError as exc:

                    print(
                        "Webcam Display Error:", exc
                    )

                    try:

                        self.clear_camera(
                            "Recovering Webcam..."
                        )

                    except tk.TclError:

                        pass

                if statistics is not None:

                    self.update_statistics(
                        statistics
                    )

            # PROCESS WORKER MESSAGES

            while True:

                try:

                    kind, data = (
                        self.messages.get_nowait()
                    )

                except queue.Empty:

                    break

                if kind == "warning":

                    self.add_history(data)

                elif kind == "pdf_ready":

                    self.add_history(
                        "PDF Report Generated Successfully"
                    )

                    self.add_history(
                        f"Saved: {data}"
                    )

                elif kind == "pdf_error":

                    self.add_history(
                        f"PDF Generation Error: {data}"
                    )

                elif kind == "manual_pdf_ready":

                    self.add_history(
                        f"PDF Generated: {data}"
                    )

                    if not self.closing:

                        messagebox.showinfo(
                            "PDF Report",
                            f"PDF generated successfully!\n\n{data}",
                            parent=self
                        )

                elif kind == "manual_pdf_error":

                    if not self.closing:

                        messagebox.showerror(
                            "PDF Error",
                            data,
                            parent=self
                        )

                elif kind == "finished":

                    self.finish_interface(data)

                    if self.closing:

                        self.destroy()

                        return

        except Exception as exc:

            print(
                "GUI Update Error:", exc
            )

        finally:

            try:

                if self.winfo_exists():

                    self.update_job = self.after(
                        30,
                        self.update_interface
                    )

            except tk.TclError:

                pass

    # ==========================================
    # RESET AFTER STOP EXAM
    # ==========================================

    def finish_interface(self, error):

        self.running = False

        self.clear_frame_queue()

        try:

            self.clear_camera(
                "Webcam Stopped"
            )

        except tk.TclError as exc:

            print(
                "Camera Reset Error:", exc
            )

        self.start_button.configure(
            state="normal"
        )

        self.stop_button.configure(
            state="disabled"
        )

        self.calibrate_button.configure(
            state="disabled"
        )

        for entry in self.entries:

            entry.configure(
                state="normal"
            )

        self.labels["status"].configure(
            text=(
                f"Error: {error}"
                if error
                else "Exam Stopped"
            ),
            text_color=(
                RED if error else GREEN
            )
        )

        self.labels["head"].configure(
            text="Not Active",
            text_color=GRAY
        )

        self.labels["eyes"].configure(
            text="Not Active",
            text_color=GRAY
        )

        self.labels["faces"].configure(
            text="0"
        )

        self.labels["phones"].configure(
            text="0"
        )

        self.labels["fps"].configure(
            text="0 FPS"
        )

    # ==========================================
    # EXAM HISTORY
    # ==========================================

    def open_exam_history(self):

        window = ctk.CTkToplevel(self)

        window.title(
            "Examination History"
        )

        window.geometry("1000x650")
        window.minsize(750, 450)
        window.configure(fg_color=BG)

        window.after(100, window.lift)

        ctk.CTkLabel(
            window,
            text="EXAMINATION HISTORY",
            font=("Segoe UI", 24, "bold"),
            text_color=BLUE
        ).pack(pady=10)

        container = ctk.CTkScrollableFrame(
            window,
            fg_color=PANEL
        )

        container.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=8
        )

        def refresh():

            for child in container.winfo_children():

                child.destroy()

            try:

                sessions = get_all_sessions()

            except Exception as exc:

                ctk.CTkLabel(
                    container,
                    text=f"Database error: {exc}",
                    text_color=RED
                ).pack()

                return

            ctk.CTkLabel(
                container,
                text=(
                    f"Total Exam Sessions: "
                    f"{len(sessions)}"
                ),
                text_color=GREEN,
                font=("Segoe UI", 16, "bold")
            ).pack(pady=5)

            if not sessions:

                ctk.CTkLabel(
                    container,
                    text="No examination records found."
                ).pack(pady=20)

            for session in sessions:

                session_id = session["session_id"]

                card = ctk.CTkFrame(
                    container,
                    fg_color=BG,
                    corner_radius=10
                )

                card.pack(
                    fill="x",
                    padx=6,
                    pady=6
                )

                ctk.CTkLabel(
                    card,
                    text=session["student_name"],
                    font=("Segoe UI", 19, "bold"),
                    text_color=BLUE
                ).pack(
                    anchor="w",
                    padx=12,
                    pady=5
                )

                duration = timer_text(
                    session["duration_seconds"]
                )

                details = (
                    f"Registration: "
                    f"{session['registration_number']}\n"
                    f"Exam: {session['exam_name']}\n"
                    f"Started: {session['start_time']}\n"
                    f"Duration: {duration}\n"
                    f"Status: {session['status']}"
                )

                ctk.CTkLabel(
                    card,
                    text=details,
                    justify="left",
                    font=("Segoe UI", 13)
                ).pack(
                    anchor="w",
                    padx=12
                )

                total = session["total_warnings"]

                ctk.CTkLabel(
                    card,
                    text=f"Total Warnings: {total}",
                    font=("Segoe UI", 15, "bold"),
                    text_color=RED if total else GREEN
                ).pack(
                    anchor="w",
                    padx=12,
                    pady=5
                )

                pdf_path = (
                    PDF_DIR /
                    f"Exam_Report_{session_id}.pdf"
                )

                pdf_exists = pdf_path.is_file()

                ctk.CTkLabel(
                    card,
                    text=(
                        "PDF Status: Generated"
                        if pdf_exists
                        else "PDF Status: Not Generated"
                    ),
                    text_color=(
                        GREEN if pdf_exists else YELLOW
                    )
                ).pack(
                    anchor="w",
                    padx=12,
                    pady=3
                )

                actions = ctk.CTkFrame(
                    card,
                    fg_color="transparent"
                )

                actions.pack(
                    fill="x",
                    padx=10,
                    pady=8
                )

                for column in range(3):

                    actions.grid_columnconfigure(
                        column,
                        weight=1
                    )

                ctk.CTkButton(
                    actions,
                    text="View Warning Details",
                    fg_color="#2563EB",
                    command=lambda sid=session_id:
                        self.view_warning_details(sid)
                ).grid(
                    row=0, column=0,
                    padx=4,
                    sticky="ew"
                )

                pdf_state = (
                    "disabled"
                    if session["status"] == "Running"
                    else "normal"
                )

                ctk.CTkButton(
                    actions,
                    text="Generate PDF",
                    fg_color="#15803D",
                    state=pdf_state,
                    command=lambda sid=session_id:
                        self.create_pdf(sid)
                ).grid(
                    row=0, column=1,
                    padx=4,
                    sticky="ew"
                )

                ctk.CTkButton(
                    actions,
                    text="View PDF",
                    fg_color="#7C3AED",
                    state=pdf_state,
                    command=lambda sid=session_id:
                        self.view_pdf(sid)
                ).grid(
                    row=0, column=2,
                    padx=4,
                    sticky="ew"
                )

        footer = ctk.CTkFrame(
            window,
            fg_color="transparent"
        )

        footer.pack(
            fill="x",
            padx=12,
            pady=8
        )

        ctk.CTkButton(
            footer,
            text="Refresh History",
            command=refresh
        ).pack(
            side="left",
            padx=5
        )

        ctk.CTkButton(
            footer,
            text="Open PDF Folder",
            fg_color="#0E7490",
            command=self.open_pdf_reports
        ).pack(
            side="left",
            padx=5
        )

        ctk.CTkButton(
            footer,
            text="Close",
            fg_color="#334155",
            command=window.destroy
        ).pack(
            side="right",
            padx=5
        )

        refresh()

    # ==========================================
    # WARNING DETAILS
    # ==========================================

    def view_warning_details(
        self,
        session_id
    ):

        window = ctk.CTkToplevel(self)

        window.title("Warning Details")
        window.geometry("850x500")
        window.configure(fg_color=BG)

        window.after(100, window.lift)

        ctk.CTkLabel(
            window,
            text="WARNING DETAILS",
            text_color=BLUE,
            font=("Segoe UI", 23, "bold")
        ).pack(pady=10)

        ctk.CTkLabel(
            window,
            text="Automated observations - Human review required",
            text_color=YELLOW
        ).pack()

        textbox = ctk.CTkTextbox(
            window,
            font=("Consolas", 13),
            fg_color=PANEL
        )

        textbox.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=8
        )

        try:

            records = get_session_warnings(
                session_id
            )

            if not records:

                textbox.insert(
                    "end",
                    "No warnings recorded.\n"
                )

            for record in records:

                message = (
                    f"Warning: "
                    f"{record['warning_number']}\n"
                    f"Event: "
                    f"{record['event_name']}\n"
                    f"Time: "
                    f"{record['event_time']}\n"
                    f"Duration at alert: "
                    f"{record['duration_seconds']:.2f}s\n"
                    + "-" * 50 + "\n"
                )

                textbox.insert(
                    "end", message
                )

        except Exception as exc:

            textbox.insert(
                "end",
                f"Database error: {exc}"
            )

        textbox.configure(
            state="disabled"
        )

        ctk.CTkButton(
            window,
            text="Close",
            command=window.destroy
        ).pack(pady=8)

    # ==========================================
    # GENERATE PDF
    # ==========================================

    def create_pdf(self, session_id):

        def generate():

            try:

                with self.pdf_lock:

                    pdf_path = generate_pdf_report(
                        session_id
                    )

                self.messages.put(
                    (
                        "manual_pdf_ready",
                        str(pdf_path)
                    )
                )

            except Exception as exc:

                self.messages.put(
                    (
                        "manual_pdf_error",
                        str(exc)
                    )
                )

        threading.Thread(
            target=generate,
            daemon=True
        ).start()

    # ==========================================
    # VIEW PDF
    # ==========================================

    def view_pdf(self, session_id):

        def open_report():

            try:

                with self.pdf_lock:

                    pdf_path = (
                        PDF_DIR /
                        f"Exam_Report_{session_id}.pdf"
                    )

                    if not pdf_path.is_file():

                        pdf_path = generate_pdf_report(
                            session_id
                        )

                    os.startfile(
                        str(pdf_path)
                    )

            except Exception as exc:

                self.messages.put(
                    (
                        "manual_pdf_error",
                        str(exc)
                    )
                )

        threading.Thread(
            target=open_report,
            daemon=True
        ).start()

    # ==========================================
    # OPEN PDF REPORTS
    # ==========================================

    def open_pdf_reports(self):

        try:

            PDF_DIR.mkdir(
                parents=True,
                exist_ok=True
            )

            os.startfile(
                str(PDF_DIR)
            )

        except Exception as exc:

            messagebox.showerror(
                "Folder Error",
                str(exc),
                parent=self
            )

    # ==========================================
    # OPEN CSV REPORTS
    # ==========================================

    def open_reports(self):

        try:

            os.startfile(
                str(REPORT_DIR)
            )

        except Exception as exc:

            messagebox.showerror(
                "Folder Error",
                str(exc),
                parent=self
            )

    # ==========================================
    # CLOSE APPLICATION SAFELY
    # ==========================================

    def close_application(self):

        self.closing = True

        if self.running:

            self.stop_exam()

            return

        if self.update_job is not None:

            try:

                self.after_cancel(
                    self.update_job
                )

            except tk.TclError:

                pass

            self.update_job = None

        try:

            self.clear_camera()

        except tk.TclError:

            pass

        self.destroy()


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    app = ExamMonitor()

    app.mainloop()
