"""保存多边形标注并在独立进程训练 YOLO 实例分割。"""

import base64
import csv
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
import psutil

from vision_engine import decode_jpeg


MIN_SAMPLES = 5
BASE_WEIGHTS = "yolo11n-seg.pt"
TRAIN_RUN = "person-seg"
SAMPLE_ID = re.compile(r"[0-9]+-[a-f0-9]{8}(?:-val)?")


class Training:
    def __init__(self, root):
        self.root = root
        self.samples = root / "samples"
        self.runs = root / "runs"
        self.process = None
        self.job = None

    def annotations(self):
        return sorted(file for file in self.samples.glob("*.txt") if file.with_suffix(".jpg").is_file())

    @staticmethod
    def encode_labels(polygons):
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
        return "\n".join(lines) + "\n"

    def save(self, image, polygons, validation=False):
        if type(validation) is not bool:
            raise ValueError("样本用途无效")
        labels = self.encode_labels(polygons)
        frame = decode_jpeg(base64.b64decode(image, validate=True))
        ok, encoded = cv2.imencode(".jpg", frame)
        if not ok:
            raise ValueError("无法保存样本图像")
        self.samples.mkdir(parents=True, exist_ok=True)
        suffix = "-val" if validation else ""
        stem = self.samples / f"{int(time() * 1000)}-{uuid4().hex[:8]}{suffix}"
        stem.with_suffix(".jpg").write_bytes(encoded.tobytes())
        stem.with_suffix(".txt").write_text(labels, encoding="utf-8")
        return self.status()

    def run(self, run_id):
        if not isinstance(run_id, str) or not re.fullmatch(r"[0-9]+", run_id):
            raise ValueError("训练记录编号无效")
        job = self.runs / run_id
        if not job.is_dir():
            raise FileNotFoundError("找不到这轮训练")
        return job

    def sample_paths(self, sample_id, run_id=None, split=None):
        if not isinstance(sample_id, str) or not SAMPLE_ID.fullmatch(sample_id):
            raise ValueError("样本编号无效")
        if run_id is None:
            label = self.samples / f"{sample_id}.txt"
            image = label.with_suffix(".jpg")
        else:
            if split not in {"train", "val"}:
                raise ValueError("训练快照的样本用途无效")
            dataset = self.run(run_id) / "dataset"
            label = dataset / "labels" / split / f"{sample_id}.txt"
            image = dataset / "images" / split / f"{sample_id}.jpg"
        if not image.is_file() or not label.is_file():
            raise FileNotFoundError("找不到该样本，可能已经修改，请重新打开")
        return image, label

    def sample(self, sample_id, run_id=None, split=None):
        _, label = self.sample_paths(sample_id, run_id, split)
        polygons = []
        for line in label.read_text(encoding="utf-8").splitlines():
            if line.strip():
                values = list(map(float, line.split()[1:]))
                polygons.append([list(point) for point in zip(values[::2], values[1::2])])
        result = {"id": sample_id, "validation": split == "val" if run_id else sample_id.endswith("-val"),
                  "polygons": polygons}
        if run_id:
            stem = sample_id.removesuffix("-val")
            result["current"] = next(
                (item for item in (stem, stem + "-val") if (self.samples / f"{item}.txt").is_file()
                 and (self.samples / f"{item}.jpg").is_file()), None,
            )
        return result

    def update_sample(self, sample_id, polygons, validation):
        if type(validation) is not bool:
            raise ValueError("样本用途无效")
        labels = self.encode_labels(polygons)
        image, label = self.sample_paths(sample_id)
        new_id = sample_id.removesuffix("-val") + ("-val" if validation else "")
        new_label = self.samples / f"{new_id}.txt"
        pending = self.samples / f"{uuid4().hex}.tmp"
        try:
            pending.write_text(labels, encoding="utf-8")
            if new_label == label:
                pending.replace(label)
            else:
                new_image = new_label.with_suffix(".jpg")
                if new_label.exists() or new_image.exists():
                    raise ValueError("样本已被改动，请刷新样本库")
                pending.replace(new_label)
                try:
                    image.rename(new_image)
                except OSError:
                    new_label.unlink()
                    raise
                label.unlink()
        finally:
            pending.unlink(missing_ok=True)
        return {"id": new_id}

    def dataset(self, run_id=None):
        if run_id is None:
            return {"items": [
                {"id": label.stem, "split": "val" if label.stem.endswith("-val") else "train"}
                for label in reversed(self.annotations())
            ]}
        job = self.run(run_id)
        labels = job / "dataset" / "labels"
        images = job / "dataset" / "images"
        items = [
            {"id": label.stem, "split": split}
            for split in ("train", "val")
            for label in sorted((labels / split).glob("*.txt"))
            if (images / split / f"{label.stem}.jpg").is_file()
        ]
        return {"items": items, "report": self.run_report(job), "log": self.run_log(job)}

    def run_state(self, job):
        if (job / "complete").is_file():
            return "done"
        if job == self.job and self.process and self.process.poll() is None:
            return "running"
        try:
            pid = int((job / "worker.pid").read_text(encoding="ascii"))
            args = psutil.Process(pid).cmdline()
            if len(args) >= 7 and Path(args[-5]).resolve() == Path(__file__).resolve() and Path(args[-3]).resolve() == job.resolve():
                return "running"
        except (OSError, ValueError, psutil.Error):
            pass
        return "failed"

    def history(self):
        return [
            {"id": job.name, "state": self.run_state(job)}
            for job in sorted(self.runs.iterdir(), reverse=True)
            if job.is_dir() and job.name.isdigit()
        ] if self.runs.is_dir() else []

    @staticmethod
    def run_log(job):
        logfile = job / "train.log"
        if not logfile.is_file():
            return []
        with logfile.open("rb") as stream:
            stream.seek(max(0, logfile.stat().st_size - 6000))
            recent = stream.read().decode("utf-8", errors="replace")
        return re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", recent).splitlines()[-16:]

    def run_report(self, job):
        metrics = job / TRAIN_RUN / "results.csv"
        weights = job / TRAIN_RUN / "weights" / "best.pt"
        report = {
            "run": job.name, "state": self.run_state(job),
            "train": len(list((job / "dataset/images/train").glob("*.jpg"))),
            "val": len(list((job / "dataset/images/val").glob("*.jpg"))),
            "metrics": metrics.is_file(),
            "weights": weights.is_file() and (job / "complete").is_file(),
        }
        config = job / TRAIN_RUN / "args.yaml"
        if config.is_file():
            args = config.read_text(encoding="utf-8")
            epochs = re.search(r"(?m)^epochs: ([0-9]+)\s*$", args)
            if epochs:
                report["epochs"] = int(epochs[1])
        if metrics.is_file():
            with metrics.open(newline="", encoding="utf-8-sig") as stream:
                rows = [{key.strip(): value for key, value in row.items() if key}
                        for row in csv.DictReader(stream)]
            scores = [float(row["metrics/mAP50-95(M)"]) for row in rows
                      if row.get("metrics/mAP50-95(M)", "").strip()]
            finite_scores = [score for score in scores if math.isfinite(score)]
            report["epochs_done"] = len(rows)
            if finite_scores:
                report["mask_map"] = max(finite_scores)
        return report

    def checkpoint(self, run_id):
        job = self.run(run_id)
        weights = job / TRAIN_RUN / "weights" / "best.pt"
        return weights if (job / "complete").is_file() and weights.is_file() else None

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
        if any(run["state"] == "running" for run in self.history()):
            raise ValueError("已有训练正在运行")
        samples = self.annotations()
        if len(samples) < MIN_SAMPLES:
            raise ValueError(f"至少需要 {MIN_SAMPLES} 张标注图片，才能划分训练集和验证集")
        validation = [label for label in samples if label.stem.endswith("-val")]
        training = [label for label in samples if not label.stem.endswith("-val")]
        if validation and len(training) < MIN_SAMPLES - 1:
            raise ValueError("手动指定验证集时，至少需要 4 张训练图片")
        if not validation:
            Random(42).shuffle(training)
            val_count = max(1, math.ceil(len(training) * .2))
            validation, training = training[:val_count], training[val_count:]
        self.job = self.runs / f"{int(time() * 1000)}"
        self.job.mkdir(parents=True)
        dataset = self.job / "dataset"
        for split, items in (("val", validation), ("train", training)):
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
        (self.job / "worker.pid").write_text(str(self.process.pid), encoding="ascii")
        return self.status()

    def status(self):
        best = self.best()
        history = self.history()
        latest = next((run for run in history if run["state"] == "running"), history[0] if history else None)
        job = self.run(latest["id"]) if latest else None
        state = "idle"
        log = []
        if job:
            state, log = self.run_state(job), self.run_log(job)
        labels = self.annotations()
        report = self.run_report(best.parents[2]) if best else None
        return {"samples": len(labels), "minimum": MIN_SAMPLES,
                "validation": sum(label.stem.endswith("-val") for label in labels),
                "training": state, "custom": best is not None, "report": report, "log": log}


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
