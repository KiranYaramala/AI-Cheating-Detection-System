
import cv2
import numpy as np
from collections import deque


class EyeDetector:

    def __init__(self):

        self.horizontal_threshold = 0.18

        self.up_threshold = 0.20
        self.down_threshold = 0.30

        self.baseline_h = 0.5
        self.baseline_v = 0.5

        self.horizontal_samples = []
        self.vertical_samples = []

        self.horizontal_history = deque(maxlen=7)
        self.vertical_history = deque(maxlen=7)

        self.calibrated = False

    def get_eye_ratio(
        self, landmarks, iris_ids,
        corner_ids, top_id, bottom_id
    ):

        iris_x = np.mean([
            landmarks[i].x for i in iris_ids
        ])

        iris_y = np.mean([
            landmarks[i].y for i in iris_ids
        ])

        left_x = min(
            landmarks[corner_ids[0]].x,
            landmarks[corner_ids[1]].x
        )

        right_x = max(
            landmarks[corner_ids[0]].x,
            landmarks[corner_ids[1]].x
        )

        top_y = landmarks[top_id].y
        bottom_y = landmarks[bottom_id].y

        eye_width = right_x - left_x
        eye_height = bottom_y - top_y

        if eye_width <= 0 or eye_height <= 0:

            return None

        # Ignore closed eyes and blinking

        if eye_height / eye_width < 0.12:

            return None

        horizontal = (
            (iris_x - left_x) / eye_width
        )

        vertical = (
            (iris_y - top_y) / eye_height
        )

        return horizontal, vertical

    def get_ratios(self, face):

        landmarks = face.landmark

        if len(landmarks) < 478:

            return None, None

        right_eye = self.get_eye_ratio(
            landmarks,
            [468, 469, 470, 471, 472],
            [33, 133],
            159,
            145
        )

        left_eye = self.get_eye_ratio(
            landmarks,
            [473, 474, 475, 476, 477],
            [362, 263],
            386,
            374
        )

        if right_eye is None or left_eye is None:

            return None, None

        horizontal = (
            right_eye[0] + left_eye[0]
        ) / 2

        vertical = (
            right_eye[1] + left_eye[1]
        ) / 2

        return horizontal, vertical

    def calibrate(self, face):

        horizontal, vertical = self.get_ratios(face)

        if horizontal is not None and vertical is not None:

            self.horizontal_samples.append(horizontal)
            self.vertical_samples.append(vertical)

    def finish_calibration(self):

        if len(self.horizontal_samples) < 10:

            return False

        self.baseline_h = float(
            np.median(self.horizontal_samples)
        )

        self.baseline_v = float(
            np.median(self.vertical_samples)
        )

        self.calibrated = True

        self.horizontal_history.clear()
        self.vertical_history.clear()

        return True

    def reset(self):

        self.calibrated = False

        self.horizontal_samples.clear()
        self.vertical_samples.clear()

        self.horizontal_history.clear()
        self.vertical_history.clear()

    def detect(self, face):

        if not self.calibrated:

            return "Calibrating Eyes"

        horizontal, vertical = self.get_ratios(face)

        if horizontal is None or vertical is None:

            self.horizontal_history.clear()
            self.vertical_history.clear()

            return "Blinking or Eyes Unavailable"

        self.horizontal_history.append(horizontal)
        self.vertical_history.append(vertical)

        horizontal = float(
            np.median(self.horizontal_history)
        )

        vertical = float(
            np.median(self.vertical_history)
        )

        h_change = horizontal - self.baseline_h
        v_change = vertical - self.baseline_v

        h_score = (
            abs(h_change) / self.horizontal_threshold
        )

        if v_change < 0:

            v_score = abs(v_change) / self.up_threshold

        else:

            v_score = v_change / self.down_threshold

        if h_score <= 1 and v_score <= 1:

            return "Eyes Forward"

        if h_score >= v_score:

            if h_change < -self.horizontal_threshold:

                return "Eyes Looking Left"

            if h_change > self.horizontal_threshold:

                return "Eyes Looking Right"

        else:

            if v_change < -self.up_threshold:

                return "Eyes Looking Up"

            if v_change > self.down_threshold:

                return "Eyes Looking Down"

        return "Eyes Forward"

    def draw(self, frame, face):

        height, width = frame.shape[:2]

        for index in range(468, 478):

            landmark = face.landmark[index]

            x = int(landmark.x * width)
            y = int(landmark.y * height)

            cv2.circle(
                frame,
                (x, y),
                2,
                (0, 255, 255),
                -1
            )

        return frame
