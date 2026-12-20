"""本地手势识别、实例分割和跨帧关联。"""

from collections import deque
from math import hypot
from time import monotonic

import cv2
import mediapipe as mp
import numpy as np

cv2.setNumThreads(2)

GESTURES = {
    "Closed_Fist": "START", "Open_Palm": "STOP", "Victory": "REVERSE",
    "Thumb_Up": "TAIL", "Thumb_Down": "DOWN", "Pointing_Up": "SIT",
    "ILoveYou": "DISARM",
}


def center(box):
    return [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2]


def overlap(a, b):
    width = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    intersection = width * height
    area = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1])
    return intersection / max(area - intersection, 1e-6)


def decode_jpeg(data):
    frame = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None or max(frame.shape[:2]) > 1600:
        raise ValueError("无法读取图像，或图像尺寸超出范围")
    return frame


class Vision:
    def __init__(self, gesture_path):
        self.gesture_path = gesture_path
        self.gesture_model = None
        self.segment_model = None
        self.segment_path = None
        self.people = []
        self.target = None
        self.recent = deque(maxlen=4)
        self.updated = 0
        self.frame_id = 0
        self.timestamp = -1

    def gesture(self, frame):
        if self.gesture_model is None:
            vision = mp.tasks.vision
            options = vision.GestureRecognizerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_buffer=self.gesture_path.read_bytes()),
                running_mode=vision.RunningMode.VIDEO,
                num_hands=2,
            )
            self.gesture_model = vision.GestureRecognizer.create_from_options(options)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        self.timestamp = max(self.timestamp + 1, int(monotonic() * 1000))
        result = self.gesture_model.recognize_for_video(
            mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), self.timestamp
        )
        categories = [group[0] for group in result.gestures if group]
        # 同时出现多只手时，张掌优先。其余控制手势要求只有一只手。
        stop = next((c for c in categories if c.category_name == "Open_Palm" and c.score >= .65), None)
        best = stop or (categories[0] if len(result.hand_landmarks) == len(categories) == 1 else None)
        command = GESTURES.get(best.category_name) if best else None
        if best and best.score < (.80 if command in {"TAIL", "DOWN", "SIT", "DISARM"} else .70):
            command = None
        if stop:
            command = "STOP"
        return {
            "gesture": command,
            "score": float(best.score) if best else 0,
            "hands": [[[point.x, point.y] for point in hand] for hand in result.hand_landmarks],
        }

    def reset_target(self):
        self.target = None
        self.people = []
        self.recent.clear()

    def select(self, frame_id, x, y):
        snapshot = next((item for item in self.recent if item[0] == frame_id), None)
        if snapshot is None or monotonic() - snapshot[1] > 1.5:
            raise ValueError("画面已刷新，请重新点选目标")
        hits = [
            person for person in snapshot[2]
            if cv2.pointPolygonTest(np.asarray(person["mask"], dtype=np.float32), (x, y), False) >= 0
        ]
        if not hits:
            raise ValueError("请点击人物分割区域")
        self.target = max(hits, key=lambda person: person["score"]) | {"seen": snapshot[1]}
        return {"selected": True}

    def track(self, frame, weights, enhance=False):
        if self.segment_path != weights:
            import torch
            from ultralytics import YOLO

            torch.set_num_threads(min(4, torch.get_num_threads()))
            self.segment_model = YOLO(str(weights), task="segment")
            self.segment_path = weights
            self.reset_target()
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        image = frame
        if enhance:
            light = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
            light[:, :, 0] = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(light[:, :, 0])
            image = cv2.cvtColor(light, cv2.COLOR_LAB2BGR)

        result = self.segment_model.predict(image, imgsz=416, classes=[0], conf=.32, max_det=8, verbose=False)[0]
        self.people = []
        if result.masks is not None:
            boxes = result.boxes.xyxyn.cpu().tolist()
            scores = result.boxes.conf.cpu().tolist()
            for box, score, polygon in zip(boxes, scores, result.masks.xyn):
                polygon = np.clip(polygon, 0, 1)
                if len(polygon) < 3:
                    continue
                pixels = (polygon * [frame.shape[1] - 1, frame.shape[0] - 1]).astype(np.int32)
                mask = cv2.fillPoly(np.zeros(frame.shape[:2], dtype=np.uint8), [pixels], 255)
                histogram = cv2.calcHist([hsv], [0, 1], mask, [16, 8], [0, 180, 0, 256])
                cv2.normalize(histogram, histogram, alpha=1, norm_type=cv2.NORM_L1)
                self.people.append({
                    "box": box, "mask": polygon.tolist(), "center": center(box),
                    "score": score, "histogram": histogram,
                })

        now = monotonic()
        tracked = self.associate(now)
        self.updated = now
        self.frame_id += 1
        self.recent.append((self.frame_id, now, self.people))
        return {
            "frame": self.frame_id,
            "people": [
                {k: v for k, v in person.items() if k != "histogram"} | {"tracked": person is tracked}
                for person in self.people
            ],
            "target": "tracking" if tracked is not None else "lost" if self.target else "idle",
        }

    def associate(self, now):
        if self.target is None:
            return None
        # 遮挡后短时间尝试重连。候选接近时保持丢失状态，避免换人。
        if now - self.target["seen"] > 2:
            return None
        candidates = []
        for person in self.people:
            dx = person["center"][0] - self.target["center"][0]
            dy = person["center"][1] - self.target["center"][1]
            distance = hypot(dx, dy)
            iou = overlap(person["box"], self.target["box"])
            similarity = 1 - cv2.compareHist(person["histogram"], self.target["histogram"], cv2.HISTCMP_BHATTACHARYYA)
            if distance <= .19 and similarity >= .42:
                score = .40 * iou + .40 * similarity + .20 * (1 - distance / .19)
                candidates.append((score, person, similarity))
        candidates.sort(key=lambda item: item[0], reverse=True)
        if not candidates or candidates[0][0] < .42:
            return None
        if len(candidates) > 1 and candidates[0][0] - candidates[1][0] < .09:
            return None
        _, person, similarity = candidates[0]
        template = self.target["histogram"]
        if similarity >= .65:
            template = .85 * template + .15 * person["histogram"]
        self.target = person | {"histogram": template, "seen": now}
        return person
