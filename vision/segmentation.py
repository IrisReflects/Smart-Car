"""保存多边形标注并在独立进程训练 YOLO 实例分割。"""

import base64
import json
import math
import os
from pathlib import Path
from random import Random
import re
import shutil
import subprocess
import sys
from time import time
from uuid import uuid4

import cv2

from vision_engine import decode_jpeg


MIN_SAMPLES = 5
BASE_WEIGHTS = "yolo11n-seg.pt"
TRAIN_RUN = "person-seg"


class Training:
    def __init__(self, root):
        self.root = root
        self.samples = root / "samples"
        self.runs = root / "runs"
        self.process = None
        self.job = None

    def annotations(self):
        return sorted(file for file in self.samples.glob("*.txt") if file.with_suffix(".jpg").is_file())

    def save(self, image, polygons):
        if not isinstance(polygons, list) or not 1 <= len(polygons) <= 12:
            raise ValueError("请标注至少一个人物轮廓")
        lines = []
        for polygon in polygons:
            if not isinstance(polygon, list) or not 3 <= len(polygon) <= 200:
                raise ValueError("每个轮廓需要 3 到 200 个点")
            if any(
                not isinstance(point, list) or len(point) != 2 or
                any(type(value) not in (float, int) or not 0 <= value <= 1 for value in point)
                for point in polygon
            ):
                raise ValueError("轮廓坐标无效")
            area = abs(sum(
                a[0] * b[1] - a[1] * b[0] for a, b in zip(polygon, polygon[1:] + polygon[:1])
            )) / 2
            if area < .001:
                raise ValueError("轮廓面积太小，请沿人物外缘标注")
            lines.append("0 " + " ".join(f"{value:.6f}" for point in polygon for value in point))
        frame = decode_jpeg(base64.b64decode(image, validate=True))
        ok, encoded = cv2.imencode(".jpg", frame)
        if not ok:
            raise ValueError("无法保存样本图像")
        self.samples.mkdir(parents=True, exist_ok=True)
        stem = self.samples / f"{int(time() * 1000)}-{uuid4().hex[:8]}"
        stem.with_suffix(".jpg").write_bytes(encoded.tobytes())
        stem.with_suffix(".txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return self.status()

    def best(self):
        runs = sorted(self.runs.glob("*/complete"), reverse=True)
        for marker in runs:
            checkpoint = marker.parent / TRAIN_RUN / "weights" / "best.pt"
            if checkpoint.is_file():
                return checkpoint
        return None

    def start(self, epochs, device):
        if type(epochs) is not int or not 1 <= epochs <= 200 or device not in {"auto", "cpu"}:
            raise ValueError("训练轮数须为 1 到 200，设备须为自动或 CPU")
        if self.process and self.process.poll() is None:
            raise ValueError("已有训练正在运行")
        samples = self.annotations()
        if len(samples) < MIN_SAMPLES:
            raise ValueError(f"至少需要 {MIN_SAMPLES} 张标注图片，才能划分训练集和验证集")
        self.job = self.runs / f"{int(time() * 1000)}"
        self.job.mkdir(parents=True)
        dataset = self.job / "dataset"
        Random(42).shuffle(samples)
        val_count = max(1, math.ceil(len(samples) * .2))
        for split, items in (("val", samples[:val_count]), ("train", samples[val_count:])):
            for name in ("images", "labels"):
                (dataset / name / split).mkdir(parents=True)
            for label in items:
                shutil.copyfile(label.with_suffix(".jpg"), dataset / "images" / split / label.with_suffix(".jpg").name)
                shutil.copyfile(label, dataset / "labels" / split / label.name)
        config = dataset / "data.yaml"
        config.write_text(
            f"path: {json.dumps(dataset.as_posix(), ensure_ascii=False)}\n"
            "train: images/train\nval: images/val\nnames: [person]\n",
            encoding="utf-8",
        )
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        with (self.job / "train.log").open("wb") as log:
            self.process = subprocess.Popen(
                [sys.executable, "-u", __file__, str(config), str(self.job), str(epochs), device],
                stdout=log, stderr=subprocess.STDOUT, env=env, cwd=self.root,
            )
        return self.status()

    def status(self):
        best = self.best()
        job = self.job or next(iter(sorted(self.runs.glob("[0-9]*"), reverse=True)), None)
        state = "idle"
        log = []
        if job:
            if self.process and self.process.poll() is None:
                state = "running"
            else:
                state = "done" if (job / "complete").is_file() else "failed"
            logfile = job / "train.log"
            if logfile.is_file():
                with logfile.open("rb") as stream:
                    stream.seek(max(0, logfile.stat().st_size - 6000))
                    recent = stream.read().decode("utf-8", errors="replace")
                    log = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", recent).splitlines()[-16:]
        return {"samples": len(self.annotations()), "minimum": MIN_SAMPLES,
                "training": state, "custom": best is not None, "log": log}


if __name__ == "__main__":
    from ultralytics import YOLO, settings

    config_file, job_folder, epochs_text, device_name = sys.argv[1:]
    settings.update({"sync": False})
    model = YOLO(BASE_WEIGHTS)
    model.train(data=config_file, epochs=int(epochs_text), imgsz=416, batch=4,
                workers=0, project=job_folder, name=TRAIN_RUN, exist_ok=True,
                device=None if device_name == "auto" else device_name,
                plots=True, hsv_v=.35, translate=.12, scale=.35, erasing=0)
    if not (Path(job_folder) / TRAIN_RUN / "weights" / "best.pt").is_file():
        raise RuntimeError("训练结束后未生成权重")
    (Path(job_folder) / "complete").touch()
