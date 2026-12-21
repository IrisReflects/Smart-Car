"""曼波视觉工作台的本地 HTTP 服务与串口控制。"""

import argparse
from collections import deque
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import socket
from threading import Event, Lock, Thread
from time import monotonic
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen
import webbrowser

import serial
from ble_uart import BleRadio
from segmentation import BASE_WEIGHTS, TRAIN_RUN, Training
from serial_ports import describe_ports
from vision_engine import Vision, decode_jpeg


ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "web"


class DogControl:
    def __init__(self, open_port=serial.Serial, open_ble=None):
        self.open_port = open_port
        self.open_ble = open_ble
        self.lock = Lock()
        self.port = None
        self.state = "disconnected"
        self.epoch = 0
        self.turn = -100
        self.deadline = 0
        self.last_sent = 0
        self.last_command = ""
        self.candidate = self.accepted = None
        self.frames = 0
        self.since = self.last_sample = 0
        self.neutral_required = True
        self.events = deque(maxlen=40)
        self.message = ""
        self.connection_version = 0
        self.connection_target = ""
        self.transport = ""
        self.link = "offline"
        self.next_ping = 0
        self.pong_deadline = 0
        self.rx_line = bytearray()

    def record(self, event, wire="", detail=""):
        self.events.appendleft({
            "time": datetime.now().strftime("%H:%M:%S"), "event": event, "wire": wire, "detail": detail,
        })

    def send(self, event, wire, detail="", keepalive=False):
        if self.port is None:
            return False
        try:
            payload = (wire + "\n").encode("ascii")
            if self.port.write(payload) != len(payload):
                raise serial.SerialTimeoutException("串口写入不完整")
        except (OSError, serial.SerialException) as exc:
            self.fail_link(f"串口通信中断：{exc}")
            return False
        if wire != "PING":
            self.last_sent = monotonic()
            self.last_command = wire
        if not keepalive:
            self.record(event, wire, detail)
        return True

    def close_port(self):
        if self.port is not None:
            try:
                self.port.close()
            except (OSError, serial.SerialException):
                pass
            self.port = None
        self.link = "offline"
        self.rx_line.clear()

    def fail_link(self, message):
        self.message = message
        self.record("连接异常", detail=message)
        self.close_port()
        self.epoch += 1
        self.state = "error"

    def open_worker(self, name, baud, version, transport):
        # Windows 打开蓝牙传出口可能耗时数秒，期间仍允许查询状态或取消。
        try:
            port = (self.open_ble(name) if transport == "ble"
                    else self.open_port(name, baud, timeout=0, write_timeout=.25))
        except (OSError, serial.SerialException) as exc:
            with self.lock:
                if version == self.connection_version:
                    if transport == "ble":
                        self.fail_link(f"无法连接 HC-04 BLE。请让模块保持上电，断开手机上的 BLE 连接并重新扫描。{exc}")
                    else:
                        self.fail_link(f"无法打开 {name}。请确认模块已上电、串口为传出口，"
                                       f"并关闭其他串口工具或手机蓝牙连接。系统返回：{exc}")
            return
        with self.lock:
            if version != self.connection_version:
                try:
                    port.close()
                except OSError:
                    pass
                return
            self.port = port
            self.halt("连接后回到站姿")
            if self.port is not None:
                if transport == "ble":
                    self.record("BLE 已连接", detail=port.name)
                else:
                    self.record("串口已打开", detail=f"{name} · {baud}")
                self.start_probe()

    def start_probe(self):
        self.link = "checking"
        self.next_ping = monotonic()
        self.pong_deadline = self.next_ping + 2.6

    def poll_link(self, now):
        try:
            response = self.port.read(min(self.port.in_waiting, 256))
        except (OSError, serial.SerialException) as exc:
            self.fail_link(f"串口连接已中断：{exc}")
            return
        for byte in response:
            if byte == 10:
                if self.rx_line.rstrip(b"\r") == b"PONG":
                    if self.link != "verified":
                        self.record("机器狗已应答", "PONG", "STM32 双向通信正常")
                    self.link = "verified"
                    self.pong_deadline = now + 4.5
                    self.next_ping = now + 1.5
                self.rx_line.clear()
            elif len(self.rx_line) < 80:
                self.rx_line.append(byte)
        if self.link == "checking" and now >= self.pong_deadline:
            self.link = "unverified"
            self.record("未收到应答", detail="串口已打开。请检查 H2 接线，或烧录支持 PING 的固件。")
        elif self.link == "verified" and now >= self.pong_deadline:
            self.halt("机器狗应答超时")
            if self.port is not None:
                self.fail_link("机器狗应答超时，已停止联动。请检查模块供电后重新连接。")
        elif self.link in {"checking", "verified"} and now >= self.next_ping:
            if self.send("探测", "PING", keepalive=True):
                self.next_ping = now + (.7 if self.link == "checking" else 1.5)

    def halt(self, detail, reset=True):
        if reset:
            self.epoch += 1
            self.candidate = self.accepted = None
            self.frames = 0
        if self.port is not None and self.send("STOP", "STOP", detail):
            self.state = "ready" if reset else "armed"

    def command(self, args):
        action = args.get("action")
        with self.lock:
            if action in {"connect", "connect_ble"}:
                name, baud = args.get("port"), args.get("baud")
                ble = action == "connect_ble"
                if ble:
                    if not self.open_ble or not isinstance(name, str) or not re.fullmatch(r"[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}", name):
                        raise ValueError("请扫描并选择 HC-04 BLE 设备")
                else:
                    if not isinstance(name, str) or not re.fullmatch(r"COM[1-9][0-9]*", name, re.IGNORECASE):
                        raise ValueError("请选择 Windows COM 串口")
                    if baud not in (115200, 9600):
                        raise ValueError("请选择 USB TTL 或蓝牙透传")
                if self.port is not None or self.state == "connecting":
                    raise ValueError("请先断开或取消当前连接")
                self.message = ""
                self.connection_version += 1
                self.connection_target = name
                self.transport = "ble" if ble else "spp" if baud == 9600 else "usb"
                self.state = "connecting"
                self.record("正在连接 BLE" if ble else "正在连接串口",
                            detail="" if ble else f"{name} · {baud}")
                Thread(target=self.open_worker, args=(name, baud, self.connection_version, self.transport), daemon=True).start()
            elif action == "disconnect":
                self.connection_version += 1
                self.halt("断开前停止")
                self.close_port()
                self.state = "disconnected"
                self.message = ""
                self.record("串口已断开")
            elif action == "probe":
                if self.state != "ready":
                    raise ValueError("请连接串口并关闭手势联动后再检测")
                self.start_probe()
            elif action == "arm":
                if self.state != "ready" or self.link == "checking":
                    raise ValueError("请先连接串口并等待链路检测完成")
                self.epoch += 1
                self.turn = 100 if args.get("direction") == "right" else -100
                self.candidate = self.accepted = None
                self.neutral_required = True
                self.frames = 0
                self.deadline = monotonic() + 1.2
                self.state = "armed"
                self.record("手势联动已启用")
            elif action == "stop":
                self.halt("停止联动")
            else:
                raise ValueError("未知控制操作")
            return self.status()

    def status(self):
        return {
            "state": self.state, "port": self.port.port if self.port else "",
            "link": self.link, "target": self.connection_target,
            "transport": self.transport, "name": getattr(self.port, "name", "") if self.transport == "ble" else "",
            "baud": self.port.baudrate if self.port else None, "command": self.last_command,
            "direction": "right" if self.turn > 0 else "left", "error": self.message,
            "events": list(self.events),
        }

    def gesture(self, command, epoch):
        with self.lock:
            if epoch != self.epoch or self.state not in {"armed", "turning"}:
                return
            now = monotonic()
            self.deadline = now + 1.2
            if not self.frames or self.candidate != command or now - self.last_sample > .45:
                self.since = now
                self.frames = 0
            self.last_sample = now
            self.frames += 1
            self.candidate = command
            # 张掌快速停机，其余动作同时检查帧数和持续时间，避免高帧率下瞬间误触。
            if command == "STOP":
                if self.frames < 2:
                    return
            elif self.frames < 3 or now - self.since < (.26 if command in {"TAIL", "DOWN", "SIT", "DISARM"} else .16):
                return
            if command in {None, "STOP"}:
                self.neutral_required = False
            if (self.neutral_required and command != "DISARM") or command == self.accepted:
                return
            self.accepted = command
            if command == "STOP":
                self.halt("张开手掌", reset=False)
            elif command == "DISARM":
                self.halt("我爱你手势，退出联动")
            elif command in {"TAIL", "DOWN", "SIT"} and self.state == "armed":
                self.send(command, command, {"TAIL": "拇指向上", "DOWN": "拇指向下", "SIT": "食指向上"}[command])
            elif command == "START" and self.state == "armed":
                if self.send(command, f"JOY,{self.turn},0", "握拳"):
                    self.state = "turning"
            elif command == "REVERSE" and self.state == "turning":
                self.turn = -self.turn
                self.send(command, f"JOY,{self.turn},0", "V 字手势")

    def watchdog(self, done):
        while not done.wait(.06):
            with self.lock:
                now = monotonic()
                if self.port is not None:
                    self.poll_link(now)
                if self.state in {"armed", "turning"} and now >= self.deadline:
                    self.halt("画面或识别超时")
                elif self.state == "turning" and now - self.last_sent >= .42:
                    self.send("续发", f"JOY,{self.turn},0", keepalive=True)


class Workbench:
    def __init__(self, data, dog=None):
        self.ble = BleRadio()
        self.dog = dog or DogControl(open_ble=self.ble.open)
        self.vision = Vision(ROOT / "gesture_recognizer.task")
        self.training = Training(data)
        self.vision_lock = Lock()
        self.training_lock = Lock()
        self.track_session = None

    def frame(self, jpeg, query):
        mode = query.get("mode", ["gesture"])[0]
        with self.dog.lock:
            epoch = self.dog.epoch
        # 浏览器废弃旧请求时，丢掉等待中的帧，避免在切换后补跑旧帧。
        if not self.vision_lock.acquire(blocking=False):
            return {"busy": True}
        try:
            image = decode_jpeg(jpeg)
            if mode == "gesture":
                result = self.vision.gesture(image)
                self.dog.gesture(result["gesture"], epoch)
                return result
            if mode != "track":
                raise ValueError("未知识别模式")
            session = query.get("session", [None])[0]
            if session != self.track_session:
                self.vision.reset_target()
                self.track_session = session
            model = query.get("model", ["base"])[0]
            if model != "base":
                weights = self.training.best() if model == "custom" else self.training.checkpoint(model)
                if weights is None:
                    raise ValueError("请先完成自定义模型训练")
            else:
                weights = self.training.root / BASE_WEIGHTS
            return self.vision.track(image, weights, query.get("enhance") == ["1"])
        finally:
            self.vision_lock.release()

    def post(self, path, payload):
        if path == "/api/control":
            if payload.get("action") == "connect":
                port = next((item for item in describe_ports() if item["device"] == payload.get("port")), None)
                if port is None:
                    raise ValueError("所选串口已不可用，请刷新后重选")
                if port["direction"] == "incoming":
                    raise ValueError("请选择配对模块对应的蓝牙传出串口")
                if (payload.get("baud") == 9600) != (port["kind"] == "bluetooth"):
                    raise ValueError("所选串口与连接方式不匹配，请重新选择")
            return self.dog.command(payload)
        if path == "/api/select":
            if not all(type(payload.get(axis)) in (int, float) and 0 <= payload[axis] <= 1 for axis in ("x", "y")):
                raise ValueError("点选坐标无效")
            with self.vision_lock:
                if payload.get("session") != self.track_session:
                    raise ValueError("追踪画面已刷新，请重新点选目标")
                return self.vision.select(payload.get("frame"), payload["x"], payload["y"])
        if path == "/api/clear":
            with self.vision_lock:
                self.vision.reset_target()
            return {}
        if path == "/api/sample":
            with self.training_lock:
                return self.training.save(payload["image"], payload["polygons"], payload.get("validation", False))
        if path == "/api/sample/update":
            with self.training_lock:
                return self.training.update_sample(payload["id"], payload["polygons"], payload["validation"])
        if path == "/api/train":
            with self.training_lock:
                return self.training.start(payload["epochs"], payload["device"])
        raise ValueError("未知接口")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    server_version = "MamboWorkbench"

    def reply(self, data, content_type, status=HTTPStatus.OK):
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def json(self, value, status=HTTPStatus.OK):
        self.reply(json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json", status)

    def local_request(self):
        hosts = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")
        return host in hosts and (not origin or origin == f"http://{host}")

    def do_GET(self):
        if not self.local_request():
            return self.json({"error": "工作台仅接受本机访问"}, HTTPStatus.FORBIDDEN)
        url = urlsplit(self.path)
        path = url.path
        app = self.server.app
        try:
            if path == "/api/ports":
                return self.json(describe_ports())
            if path == "/api/status":
                with app.dog.lock:
                    state = app.dog.status()
                return self.json(state)
            if path == "/api/training":
                return self.json(app.training.status())
            if path == "/api/training/history":
                return self.json(app.training.history())
            if path in {"/api/dataset", "/api/dataset/sample", "/api/dataset/image"}:
                query = parse_qs(url.query)
                run_id = query.get("run", [None])[0]
                with app.training_lock:
                    if path == "/api/dataset":
                        return self.json(app.training.dataset(run_id))
                    sample_id = query.get("id", [None])[0]
                    split = query.get("split", [None])[0]
                    if path == "/api/dataset/sample":
                        return self.json(app.training.sample(sample_id, run_id, split))
                    image, _ = app.training.sample_paths(sample_id, run_id, split)
                    return self.reply(image.read_bytes(), "image/jpeg")
            if path in {"/api/training/best.pt", "/api/training/results.csv"}:
                run_id = parse_qs(url.query).get("run", [None])[0]
                best = app.training.checkpoint(run_id) if run_id else app.training.best()
                if path.endswith(".pt"):
                    asset = best
                else:
                    job = app.training.run(run_id) if run_id else (best.parents[2] if best else None)
                    asset = job / TRAIN_RUN / "results.csv" if job else None
                if asset and asset.is_file():
                    return self.reply(asset.read_bytes(), "application/octet-stream")
                return self.json({"error": "暂无该训练文件"}, HTTPStatus.NOT_FOUND)
            static = {
                "/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
                "/style.css": ("style.css", "text/css"),
            }
            if path in static:
                name, mime = static[path]
                return self.reply((STATIC / name).read_bytes(), mime + "; charset=utf-8")
            self.json({"error": "找不到页面"}, HTTPStatus.NOT_FOUND)
        except FileNotFoundError as exc:
            self.json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
        except ValueError as exc:
            self.json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except OSError as exc:
            self.json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_POST(self):
        # 请求体尚未读取时，拒绝请求必须关闭连接，避免残留字节影响下一帧。
        close_after_reply = self.close_connection
        self.close_connection = True
        if not self.local_request() or self.headers.get("X-Mambo-Client") != "workbench":
            return self.json({"error": "无效的工作台请求"}, HTTPStatus.FORBIDDEN)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 2_000_000:
                raise ValueError("请求内容大小无效")
            body = self.rfile.read(size)
            self.close_connection = close_after_reply
            url = urlsplit(self.path)
            app = self.server.app
            if url.path == "/api/frame":
                return self.json(app.frame(body, parse_qs(url.query)))
            if url.path == "/api/annotate":
                image = decode_jpeg(body)
                with app.vision_lock:
                    polygons = app.vision.suggest_annotations(image, app.training.root / BASE_WEIGHTS)
                return self.json({"polygons": polygons})
            if url.path == "/api/ble-scan":
                return self.json(app.ble.scan())
            if url.path == "/api/bluetooth-settings":
                os.startfile("ms-settings:bluetooth")
                return self.json({})
            return self.json(app.post(url.path, json.loads(body)))
        except (ValueError, KeyError, TypeError, OSError) as exc:
            self.json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self.json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def log_request(self, code="-", size="-"):
        if not self.path.startswith("/api/") or str(code) != "200":
            super().log_request(code, size)


class LocalServer(ThreadingHTTPServer):
    allow_reuse_address = False

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    data = ROOT / "vision-data"
    data.mkdir(exist_ok=True)
    done = Event()
    app = Workbench(data)
    try:
        server = LocalServer(("127.0.0.1", args.port), Handler)
    except OSError as error:
        url = f"http://127.0.0.1:{args.port}"
        try:
            with urlopen(url + "/api/status", timeout=1) as reply:
                existing = reply.headers.get("Server", "").startswith("MamboWorkbench ")
        except OSError:
            existing = False
        if not existing:
            raise error
        print(f"曼波视觉工作台已运行 {url}", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        return
    with server:
        server.app = app
        Thread(target=app.dog.watchdog, args=(done,), daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"曼波视觉工作台 {url}", flush=True)
        if not args.no_browser:
            Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            done.set()
            app.dog.command({"action": "disconnect"})


if __name__ == "__main__":
    main()
