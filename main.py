
import cv2
import mediapipe as mp
import numpy as np
import time
import csv
import winsound
import threading

from pathlib import Path
from datetime import datetime
from collections import deque

from phone_detector import PhoneDetector
from eye_detector import EyeDetector


# ==========================================
# 1. CONFIGURATION
# ==========================================

HORIZONTAL_THRESHOLD = 0.12
UP_THRESHOLD = 0.06
DOWN_THRESHOLD = 0.12

CALIBRATION_SECONDS = 5.0
SMOOTHING_FRAMES = 3

ALARM_FREQUENCY = 1500
ALARM_DURATION = 400

CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480

PANEL_WIDTH = 480

WINDOW_WIDTH = 1120
WINDOW_HEIGHT = 480

WINDOW_NAME = "Optimized AI Cheating Detector"

LOG_FILE = (
    Path(__file__).resolve().parent
    / "complete_log.csv"
)

SESSION_ID = datetime.now().strftime(
    "%Y%m%d_%H%M%S_%f"
)

EVENT_THRESHOLDS = {
    "Looking Left": 1.0,
    "Looking Right": 1.0,
    "Looking Up": 1.0,
    "Looking Down": 1.0,
    "Eyes Looking Left": 1.0,
    "Eyes Looking Right": 1.0,
    "Eyes Looking Up": 1.0,
    "Eyes Looking Down": 1.0,
    "Multiple Persons Detected": 1.0,
    "Face Missing": 1.0,
    "Mobile Phone Detected": 1.0
}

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


# ==========================================
# 2. PERFORMANCE SETTINGS
# ==========================================

cv2.setNumThreads(1)

print("Loading AI Models...")

phone_detector = PhoneDetector()

eye_detector = EyeDetector()

eye_detector.horizontal_history = deque(
    maxlen=SMOOTHING_FRAMES
)

eye_detector.vertical_history = deque(
    maxlen=SMOOTHING_FRAMES
)

mp_face_mesh = mp.solutions.face_mesh
mp_drawing = mp.solutions.drawing_utils

face_mesh = mp_face_mesh.FaceMesh(
    static_image_mode=False,
    max_num_faces=2,
    refine_landmarks=True,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5
)

print("All AI Models Loaded Successfully")


# ==========================================
# 3. WEBCAM INITIALIZATION
# ==========================================

cap = cv2.VideoCapture(
    0,
    cv2.CAP_DSHOW
)

cap.set(
    cv2.CAP_PROP_FRAME_WIDTH,
    CAMERA_WIDTH
)

cap.set(
    cv2.CAP_PROP_FRAME_HEIGHT,
    CAMERA_HEIGHT
)

cap.set(cv2.CAP_PROP_FPS, 30)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

if not cap.isOpened():

    print("Unable to open webcam")

    cap.release()
    face_mesh.close()
    phone_detector.close()

    raise SystemExit


# ==========================================
# 4. CSV REPORT SYSTEM
# ==========================================

def initialize_log():

    if (
        not LOG_FILE.exists()
        or LOG_FILE.stat().st_size == 0
    ):

        with open(
            LOG_FILE,
            "w",
            newline="",
            encoding="utf-8"
        ) as file:

            csv.writer(file).writerow([
                "Session ID",
                "Date",
                "Time",
                "Event",
                "Duration",
                "Faces Detected",
                "Phones Detected",
                "Head Direction",
                "Eye Direction",
                "Warning Number"
            ])


def save_log(
    event,
    duration,
    faces,
    phones,
    head_direction,
    eye_direction,
    count
):

    now = datetime.now()

    with open(
        LOG_FILE,
        "a",
        newline="",
        encoding="utf-8"
    ) as file:

        csv.writer(file).writerow([
            SESSION_ID,
            now.strftime("%Y-%m-%d"),
            now.strftime("%H:%M:%S"),
            event,
            round(duration, 2),
            faces,
            phones,
            head_direction,
            eye_direction,
            count
        ])

    print(
        f"Warning {count}: {event} - "
        f"{duration:.2f} seconds"
    )


# ==========================================
# 5. AUDIO WARNING SYSTEM
# ==========================================

alarm_lock = threading.Lock()


def play_alarm():

    if not alarm_lock.acquire(
        blocking=False
    ):

        return

    try:

        for _ in range(3):

            winsound.Beep(
                ALARM_FREQUENCY,
                ALARM_DURATION
            )

            time.sleep(0.1)

    except RuntimeError:

        print("Unable to play warning sound")

    finally:

        alarm_lock.release()


def trigger_alarm():

    threading.Thread(
        target=play_alarm,
        daemon=True
    ).start()


# ==========================================
# 6. HEAD LANDMARK RATIOS
# ==========================================

def get_face_ratios(face):

    nose = face.landmark[1]

    cheek1 = face.landmark[234]
    cheek2 = face.landmark[454]

    forehead = face.landmark[10]
    chin = face.landmark[152]

    left_x = min(
        cheek1.x,
        cheek2.x
    )

    right_x = max(
        cheek1.x,
        cheek2.x
    )

    face_width = right_x - left_x

    face_height = chin.y - forehead.y

    if face_width <= 0 or face_height <= 0:

        return None, None

    horizontal = (
        (nose.x - left_x) / face_width
    )

    vertical = (
        (nose.y - forehead.y) / face_height
    )

    return horizontal, vertical


# ==========================================
# 7. HEAD DIRECTION DETECTION
# ==========================================

def detect_head_direction(
    horizontal,
    vertical,
    baseline_h,
    baseline_v
):

    if horizontal is None or vertical is None:

        return "Unknown Direction"

    h_change = horizontal - baseline_h

    v_change = vertical - baseline_v

    h_score = (
        abs(h_change) / HORIZONTAL_THRESHOLD
    )

    if v_change < 0:

        v_score = abs(v_change) / UP_THRESHOLD

    else:

        v_score = v_change / DOWN_THRESHOLD

    if h_score <= 1 and v_score <= 1:

        return "Looking Forward"

    if h_score >= v_score:

        if h_change < -HORIZONTAL_THRESHOLD:

            return "Looking Left"

        if h_change > HORIZONTAL_THRESHOLD:

            return "Looking Right"

    else:

        if v_change < -UP_THRESHOLD:

            return "Looking Up"

        if v_change > DOWN_THRESHOLD:

            return "Looking Down"

    return "Looking Forward"


# ==========================================
# 8. WARNING VARIABLES
# ==========================================

warning_count = 0

warning_details = {
    event: 0
    for event in EVENT_THRESHOLDS
}

event_starts = {
    event: None
    for event in EVENT_THRESHOLDS
}

event_logged = {
    event: False
    for event in EVENT_THRESHOLDS
}


# ==========================================
# 9. CALIBRATION VARIABLES
# ==========================================

calibrated = False

calibration_start = None

horizontal_samples = []
vertical_samples = []

baseline_h = 0.5
baseline_v = 0.5

horizontal_history = deque(
    maxlen=SMOOTHING_FRAMES
)

vertical_history = deque(
    maxlen=SMOOTHING_FRAMES
)

exam_start = None

fps = 0.0

previous_frame_time = None

fullscreen = False


def clear_histories():

    horizontal_history.clear()

    vertical_history.clear()

    eye_detector.horizontal_history.clear()

    eye_detector.vertical_history.clear()


# ==========================================
# 10. CAMERA RESIZING WITHOUT CROPPING
# ==========================================

def resize_camera(frame):

    height, width = frame.shape[:2]

    scale = min(
        CAMERA_WIDTH / width,
        CAMERA_HEIGHT / height
    )

    new_width = max(
        1,
        int(width * scale)
    )

    new_height = max(
        1,
        int(height * scale)
    )

    resized = cv2.resize(
        frame,
        (new_width, new_height)
    )

    canvas = np.zeros(
        (CAMERA_HEIGHT, CAMERA_WIDTH, 3),
        dtype=np.uint8
    )

    x = (CAMERA_WIDTH - new_width) // 2

    y = (CAMERA_HEIGHT - new_height) // 2

    canvas[
        y:y + new_height,
        x:x + new_width
    ] = resized

    return canvas


# ==========================================
# 11. MAIN DETECTION LOOP
# ==========================================

try:

    initialize_log()

    cv2.namedWindow(
        WINDOW_NAME,
        cv2.WINDOW_NORMAL |
        cv2.WINDOW_KEEPRATIO
    )

    cv2.resizeWindow(
        WINDOW_NAME,
        WINDOW_WIDTH,
        WINDOW_HEIGHT
    )

    cv2.moveWindow(
        WINDOW_NAME,
        30,
        30
    )

    print("\nOptimized AI Detector Started")
    print("Background YOLO Enabled")
    print("Look at the centre of your screen")
    print("Calibration takes 5 seconds")
    print("All warning delays: 1 second")
    print("Q: Exit | C: Recalibrate")
    print("T: Sound | F: Full Screen | R: Restore")

    while cap.isOpened():

        success, frame = cap.read()

        if not success:

            print("Unable to capture video")

            break

        frame = cv2.flip(frame, 1)

        height, width = frame.shape[:2]


        # ==================================
        # 12. BACKGROUND PHONE DETECTION
        # ==================================

        phones = phone_detector.detect(frame)

        phone_count = len(phones)


        # ==================================
        # 13. FACE AND EYE DETECTION
        # ==================================

        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        rgb_frame.flags.writeable = False

        results = face_mesh.process(
            rgb_frame
        )

        faces = results.multi_face_landmarks or []

        face_count = len(faces)

        now = time.monotonic()


        # ==================================
        # 14. LIVE FPS CALCULATION
        # ==================================

        if previous_frame_time is not None:

            frame_duration = (
                now - previous_frame_time
            )

            if frame_duration > 0:

                current_fps = (
                    1.0 / frame_duration
                )

                if fps == 0:

                    fps = current_fps

                else:

                    fps = (
                        0.8 * fps
                        + 0.2 * current_fps
                    )

        previous_frame_time = now

        active_events = set()

        active_warnings = []

        head_direction = "Unknown"

        eye_direction = "Eyes Unavailable"

        status = "Normal Activity"

        color = (0, 255, 0)


        # ==================================
        # 15. DRAW FACIAL LANDMARKS
        # ==================================

        for face in faces:

            mp_drawing.draw_landmarks(
                image=frame,
                landmark_list=face,
                connections=mp_face_mesh.FACEMESH_CONTOURS,
                landmark_drawing_spec=None,
                connection_drawing_spec=mp_drawing.DrawingSpec(
                    color=(0, 255, 0),
                    thickness=1
                )
            )

            for index in [1, 10, 152, 234, 454]:

                landmark = face.landmark[index]

                cv2.circle(
                    frame,
                    (
                        int(landmark.x * width),
                        int(landmark.y * height)
                    ),
                    3,
                    (0, 255, 255),
                    -1
                )

            if len(face.landmark) >= 478:

                eye_detector.draw(
                    frame,
                    face
                )

        frame = phone_detector.draw(
            frame,
            phones
        )


        # ==================================
        # 16. HEAD AND EYE CALIBRATION
        # ==================================

        if not calibrated:

            head_direction = "Calibrating Head"

            eye_direction = "Calibrating Eyes"

            status = "Look at Centre of Screen"

            color = (0, 255, 255)

            if face_count == 1:

                face = faces[0]

                horizontal, vertical = get_face_ratios(
                    face
                )

                if (
                    horizontal is not None
                    and vertical is not None
                ):

                    if calibration_start is None:

                        calibration_start = now

                    horizontal_samples.append(
                        horizontal
                    )

                    vertical_samples.append(
                        vertical
                    )

                    eye_detector.calibrate(face)

                    elapsed = (
                        now - calibration_start
                    )

                    remaining = max(
                        0,
                        CALIBRATION_SECONDS - elapsed
                    )

                    status = (
                        f"Calibration: {remaining:.1f}s"
                    )

                    if (
                        elapsed >= CALIBRATION_SECONDS
                        and len(horizontal_samples) >= 10
                    ):

                        if eye_detector.finish_calibration():

                            baseline_h = float(
                                np.median(
                                    horizontal_samples
                                )
                            )

                            baseline_v = float(
                                np.median(
                                    vertical_samples
                                )
                            )

                            calibrated = True

                            clear_histories()

                            if exam_start is None:

                                exam_start = now

                            print("\nHead Calibration Successful")
                            print("Eye Calibration Successful")
                            print("Monitoring Started")

                        else:

                            status = "Keep Eyes Visible"

                else:

                    calibration_start = None

                    horizontal_samples.clear()

                    vertical_samples.clear()

                    eye_detector.reset()

            else:

                calibration_start = None

                horizontal_samples.clear()

                vertical_samples.clear()

                eye_detector.reset()

                status = "Keep Only One Face Visible"


        # ==================================
        # 17. MISSING FACE DETECTION
        # ==================================

        elif face_count == 0:

            head_direction = "No Face Detected"

            eye_direction = "Eyes Unavailable"

            active_events.add(
                "Face Missing"
            )

            clear_histories()


        # ==================================
        # 18. MULTIPLE FACE DETECTION
        # ==================================

        elif face_count > 1:

            head_direction = "Multiple Faces"

            eye_direction = "Eyes Unavailable"

            active_events.add(
                "Multiple Persons Detected"
            )

            clear_histories()


        # ==================================
        # 19. HEAD AND EYE TRACKING
        # ==================================

        else:

            face = faces[0]

            horizontal, vertical = get_face_ratios(
                face
            )

            if (
                horizontal is not None
                and vertical is not None
            ):

                horizontal_history.append(
                    horizontal
                )

                vertical_history.append(
                    vertical
                )

                horizontal = float(
                    np.median(
                        horizontal_history
                    )
                )

                vertical = float(
                    np.median(
                        vertical_history
                    )
                )

                head_direction = detect_head_direction(
                    horizontal,
                    vertical,
                    baseline_h,
                    baseline_v
                )

                if head_direction in HEAD_EVENTS:

                    active_events.add(
                        head_direction
                    )

            else:

                head_direction = "Unknown Direction"

                horizontal_history.clear()

                vertical_history.clear()

                status = "Head Position Unavailable"

                color = (0, 165, 255)

            if head_direction == "Looking Forward":

                eye_direction = eye_detector.detect(
                    face
                )

                if eye_direction in EYE_EVENTS:

                    active_events.add(
                        eye_direction
                    )

                elif eye_direction != "Eyes Forward":

                    status = "Eye Tracking Unavailable"

                    color = (0, 165, 255)

            else:

                eye_direction = "Head Movement Active"

                eye_detector.horizontal_history.clear()

                eye_detector.vertical_history.clear()


        # ==================================
        # 20. MOBILE PHONE WARNING
        # ==================================

        if phone_count > 0:

            active_events.add(
                "Mobile Phone Detected"
            )


        # ==================================
        # 21. INDEPENDENT WARNING TIMERS
        # ==================================

        new_warning = False

        for event, threshold in EVENT_THRESHOLDS.items():

            if event in active_events:

                if event_starts[event] is None:

                    event_starts[event] = now

                elapsed = (
                    now - event_starts[event]
                )

                if elapsed >= threshold:

                    active_warnings.append(
                        event
                    )

                    if not event_logged[event]:

                        warning_count += 1

                        warning_details[event] += 1

                        save_log(
                            event,
                            elapsed,
                            face_count,
                            phone_count,
                            head_direction,
                            eye_direction,
                            warning_count
                        )

                        event_logged[event] = True

                        new_warning = True

            else:

                event_starts[event] = None

                event_logged[event] = False

        if new_warning:

            trigger_alarm()

        if active_warnings:

            status = "WARNING: Review Required"

            color = (0, 0, 255)

        elif active_events:

            status = "Monitoring Activity"

            color = (0, 165, 255)


        # ==================================
        # 22. EXAMINATION TIMER
        # ==================================

        exam_elapsed = (
            int(now - exam_start)
            if exam_start is not None
            else 0
        )

        hours, remainder = divmod(
            exam_elapsed,
            3600
        )

        minutes, seconds = divmod(
            remainder,
            60
        )

        exam_timer = (
            f"{hours:02d}:"
            f"{minutes:02d}:"
            f"{seconds:02d}"
        )


        # ==================================
        # 23. WARNING COUNTERS
        # ==================================

        head_warnings = sum(
            warning_details[event]
            for event in HEAD_EVENTS
        )

        eye_warnings = sum(
            warning_details[event]
            for event in EYE_EVENTS
        )

        phone_warnings = warning_details[
            "Mobile Phone Detected"
        ]

        multiple_warnings = warning_details[
            "Multiple Persons Detected"
        ]

        missing_warnings = warning_details[
            "Face Missing"
        ]


        # ==================================
        # 24. HORIZONTAL DASHBOARD
        # ==================================

        camera_view = resize_camera(frame)

        panel = np.full(
            (
                CAMERA_HEIGHT,
                PANEL_WIDTH,
                3
            ),
            (20, 20, 20),
            dtype=np.uint8
        )

        font = cv2.FONT_HERSHEY_SIMPLEX

        white = (255, 255, 255)

        green = (0, 255, 0)

        red = (0, 0, 255)

        gray = (180, 180, 180)

        blue = (255, 180, 50)

        orange = (0, 165, 255)


        def put_text(
            text,
            y,
            text_color=white,
            scale=0.55,
            thickness=1
        ):

            text_width = cv2.getTextSize(
                text,
                font,
                scale,
                thickness
            )[0][0]

            if text_width > PANEL_WIDTH - 30:

                scale *= (
                    (PANEL_WIDTH - 30)
                    / text_width
                )

            cv2.putText(
                panel,
                text,
                (15, y),
                font,
                scale,
                text_color,
                thickness,
                cv2.LINE_AA
            )


        # ==================================
        # 25. LIVE WEBCAM LABEL
        # ==================================

        cv2.rectangle(
            camera_view,
            (8, 8),
            (205, 96),
            (20, 20, 20),
            -1
        )

        cv2.circle(
            camera_view,
            (22, 22),
            5,
            green,
            -1
        )

        cv2.putText(
            camera_view,
            "LIVE WEBCAM",
            (35, 28),
            font,
            0.5,
            white,
            1
        )

        cv2.putText(
            camera_view,
            f"FPS: {fps:.1f}",
            (18, 55),
            font,
            0.6,
            green if fps >= 15 else orange,
            2
        )

        cv2.putText(
            camera_view,
            f"YOLO: {phone_detector.inference_ms:.0f} ms",
            (18, 80),
            font,
            0.5,
            white,
            1
        )


        # ==================================
        # 26. DASHBOARD INFORMATION
        # ==================================

        put_text(
            "AI CHEATING DETECTOR",
            30,
            blue,
            0.8,
            2
        )

        cv2.line(
            panel,
            (15, 45),
            (PANEL_WIDTH - 15, 45),
            gray,
            1
        )

        put_text(
            f"Head: {head_direction}",
            70
        )

        put_text(
            f"Eyes: {eye_direction}",
            95
        )

        put_text(
            f"Status: {status}",
            120,
            color,
            0.55,
            2
        )

        put_text(
            f"Faces: {face_count} | Phones: {phone_count}",
            145
        )

        cv2.line(
            panel,
            (15, 160),
            (PANEL_WIDTH - 15, 160),
            gray,
            1
        )

        put_text(
            f"Total Warnings: {warning_count}",
            185,
            white,
            0.65,
            2
        )

        put_text(
            f"Head Warnings: {head_warnings}",
            210
        )

        put_text(
            f"Eye Warnings: {eye_warnings}",
            235
        )

        put_text(
            f"Phone Warnings: {phone_warnings}",
            260
        )

        put_text(
            f"Multiple Face Warnings: {multiple_warnings}",
            285
        )

        put_text(
            f"Missing Face Warnings: {missing_warnings}",
            310
        )

        put_text(
            f"Exam Timer: {exam_timer}",
            340,
            blue,
            0.65,
            2
        )

        if active_warnings:

            for index, event in enumerate(
                active_warnings[:2]
            ):

                put_text(
                    f"Alert: {event}",
                    365 + index * 22,
                    red,
                    0.5,
                    2
                )

        else:

            put_text(
                "No Active Warnings",
                365,
                green,
                0.6,
                2
            )

        cv2.line(
            panel,
            (15, 410),
            (PANEL_WIDTH - 15, 410),
            gray,
            1
        )

        put_text(
            "Q: Exit | C: Recalibrate | T: Sound",
            435,
            gray,
            0.5
        )

        put_text(
            "F: Full Screen | R: Restore Window",
            460,
            gray,
            0.5
        )

        display = np.hstack(
            (camera_view, panel)
        )


        # ==================================
        # 27. SHOW APPLICATION
        # ==================================

        cv2.imshow(
            WINDOW_NAME,
            display
        )

        key = cv2.waitKey(1) & 0xFF

        if key == ord("q"):

            break

        elif key == ord("t"):

            trigger_alarm()

        elif key == ord("c"):

            calibrated = False

            calibration_start = None

            horizontal_samples.clear()

            vertical_samples.clear()

            eye_detector.reset()

            clear_histories()

            for event in EVENT_THRESHOLDS:

                if event != "Mobile Phone Detected":

                    event_starts[event] = None

                    event_logged[event] = False

            print("\nRecalibration Started")
            print("Look at the centre of your screen")

        elif key == ord("f"):

            fullscreen = not fullscreen

            if fullscreen:

                cv2.setWindowProperty(
                    WINDOW_NAME,
                    cv2.WND_PROP_FULLSCREEN,
                    cv2.WINDOW_FULLSCREEN
                )

            else:

                cv2.setWindowProperty(
                    WINDOW_NAME,
                    cv2.WND_PROP_FULLSCREEN,
                    cv2.WINDOW_NORMAL
                )

                cv2.resizeWindow(
                    WINDOW_NAME,
                    WINDOW_WIDTH,
                    WINDOW_HEIGHT
                )

        elif key == ord("r"):

            fullscreen = False

            cv2.setWindowProperty(
                WINDOW_NAME,
                cv2.WND_PROP_FULLSCREEN,
                cv2.WINDOW_NORMAL
            )

            cv2.resizeWindow(
                WINDOW_NAME,
                WINDOW_WIDTH,
                WINDOW_HEIGHT
            )

            cv2.moveWindow(
                WINDOW_NAME,
                30,
                30
            )

        if cv2.getWindowProperty(
            WINDOW_NAME,
            cv2.WND_PROP_VISIBLE
        ) < 1:

            break


except KeyboardInterrupt:

    print("Application stopped by user")


finally:

    # ======================================
    # 28. RELEASE RESOURCES
    # ======================================

    cap.release()

    face_mesh.close()

    cv2.destroyAllWindows()

    phone_detector.close()


    # ======================================
    # 29. FINAL EXAMINATION SUMMARY
    # ======================================

    print("\nFINAL EXAMINATION SUMMARY")

    print("=" * 45)

    print(f"Session ID: {SESSION_ID}")

    for event, count in warning_details.items():

        print(f"{event}: {count}")

    print("-" * 45)

    print(f"Total Warnings: {warning_count}")

    print(f"Head Warnings: {head_warnings if 'head_warnings' in locals() else 0}")

    print(f"Eye Warnings: {eye_warnings if 'eye_warnings' in locals() else 0}")

    print(f"Average Smoothed FPS: {fps:.1f}")

    if exam_start is not None:

        duration = int(
            time.monotonic() - exam_start
        )

        print(f"Exam Duration: {duration} seconds")

    print(f"Report Saved: {LOG_FILE}")

    print("Application Closed")
