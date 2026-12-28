
import cv2
import time
import threading

from pathlib import Path
from ultralytics import YOLO


class PhoneDetector:

    def __init__(self):

        model_path = (
            Path(__file__).resolve().parent
            / "yolov8n.pt"
        )

        self.model = YOLO(str(model_path))

        self.confidence = 0.45
        self.image_size = 320

        self.latest_frame = None
        self.latest_phones = []

        self.last_result_time = 0.0
        self.inference_ms = 0.0

        self.lock = threading.Lock()

        self.frame_ready = threading.Event()
        self.stop_event = threading.Event()

        self.worker = threading.Thread(
            target=self.process_frames,
            daemon=True
        )

        self.worker.start()

        print("Background YOLO Detection Started")

    def process_frames(self):

        while not self.stop_event.is_set():

            self.frame_ready.wait(timeout=0.1)

            if self.stop_event.is_set():
                break

            with self.lock:

                frame = self.latest_frame

                self.latest_frame = None

                self.frame_ready.clear()

            if frame is None:
                continue

            try:

                start = time.monotonic()

                results = self.model.predict(
                    source=frame,
                    conf=self.confidence,
                    classes=[67],
                    imgsz=self.image_size,
                    device="cpu",
                    verbose=False
                )

                phones = []

                for result in results:

                    for box in result.boxes:

                        confidence = float(
                            box.conf.item()
                        )

                        x1, y1, x2, y2 = map(
                            int,
                            box.xyxy[0].tolist()
                        )

                        phones.append(
                            (
                                x1, y1,
                                x2, y2,
                                confidence
                            )
                        )

                end = time.monotonic()

                with self.lock:

                    self.latest_phones = phones

                    self.last_result_time = end

                    self.inference_ms = (
                        end - start
                    ) * 1000

            except Exception as error:

                print("YOLO Error:", error)

                with self.lock:

                    self.latest_phones = []

                    self.last_result_time = 0.0

                self.stop_event.wait(0.2)

    def detect(self, frame):

        with self.lock:

            self.latest_frame = frame.copy()

            self.frame_ready.set()

            result_age = (
                time.monotonic()
                - self.last_result_time
            )

            if result_age > 1.0:

                return []

            return list(self.latest_phones)

    def draw(self, frame, phones):

        for x1, y1, x2, y2, confidence in phones:

            cv2.rectangle(
                frame,
                (x1, y1),
                (x2, y2),
                (0, 0, 255),
                2
            )

            label = (
                f"Mobile Phone: "
                f"{confidence * 100:.1f}%"
            )

            cv2.putText(
                frame,
                label,
                (x1, max(20, y1 - 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 0, 255),
                2
            )

        return frame

    def close(self):

        self.stop_event.set()

        self.frame_ready.set()

        self.worker.join(timeout=3.0)

        if self.worker.is_alive():

            print("YOLO worker is still finishing")

        else:

            print("Background YOLO Detection Stopped")
