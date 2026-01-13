import logging
from typing import Any, Dict, List, Tuple

import cv2
import mediapipe as mp
import numpy as np

logger = logging.getLogger(__name__)


class VisionDetector:
    def __init__(self):
        self.mp_face_detection = mp.solutions.face_detection
        self.face_detection = self.mp_face_detection.FaceDetection(
            model_selection=1, min_detection_confidence=0.5
        )
        logger.info("MediaPipe Face Detection initialized.")

    def analyze_video_interval(
        self, video_path: str, interval: Tuple[float, float]
    ) -> List[Dict[str, Any]]:
        """
        Analyzes a specific interval of the video to track the speaker's face.
        Returns a list of center coordinates (normalized x, y) for each processed frame.
        """
        start_time, end_time = interval
        cap = cv2.VideoCapture(video_path)

        fps = cap.get(cv2.CAP_PROP_FPS)
        if fps is None or fps <= 0:
            logger.warning(f"Invalid FPS detected ({fps}). Defaulting to 30.0.")
            fps = 30.0

        start_frame = int(start_time * fps)
        end_frame = int(end_time * fps)

        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

        tracking_data = []
        current_frame = start_frame

        # Sampling rate (process every N frames to speed up)
        sample_rate = 2

        logger.info(
            f"Analyzing vision for interval {start_time}-{end_time}s (frames {start_frame}-{end_frame})"
        )

        while current_frame <= end_frame:
            ret, frame = cap.read()
            if not ret:
                break

            if (current_frame - start_frame) % sample_rate == 0:
                # Convert BGR to RGB
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = self.face_detection.process(frame_rgb)

                center_x, center_y = 0.5, 0.5  # Default to center

                if results.detections:
                    # Take the first detection (assume it's the main speaker)
                    detection = results.detections[0]
                    bbox = detection.location_data.relative_bounding_box
                    center_x = bbox.xmin + (bbox.width / 2)
                    center_y = bbox.ymin + (bbox.height / 2)

                tracking_data.append(
                    {
                        "timestamp": current_frame / fps,
                        "center_x": center_x,
                        "center_y": center_y,
                    }
                )

            current_frame += 1

        cap.release()

        # Apply simple moving average smoothing
        smoothed_data = self._apply_smoothing(tracking_data)

        logger.info(
            f"Vision analysis complete for interval. Collected {len(smoothed_data)} data points."
        )
        return smoothed_data

    def _apply_smoothing(
        self, data: List[Dict[str, Any]], window_size: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Applies a moving average filter to the tracking coordinates to reduce jitter.
        """
        if len(data) < window_size:
            return data

        x_coords = [d["center_x"] for d in data]
        y_coords = [d["center_y"] for d in data]

        smoothed_x = np.convolve(
            x_coords, np.ones(window_size) / window_size, mode="same"
        )
        smoothed_y = np.convolve(
            y_coords, np.ones(window_size) / window_size, mode="same"
        )

        for i in range(len(data)):
            data[i]["center_x"] = float(smoothed_x[i])
            data[i]["center_y"] = float(smoothed_y[i])

        return data
