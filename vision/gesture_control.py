"""识别笔记本摄像头的手势，通过蓝牙或 USB 转 TTL 串口控制机器狗。"""

import argparse
from pathlib import Path
from time import monotonic_ns

import cv2
import mediapipe as mp
import serial


def send(port, command):
    port.write(f"{command}\n".encode("ascii"))


def control(camera, recognizer, port):
    previous = accepted = ""
    frames = 0
    moving = False
    turn_x = -100
    last_send = 0
    timestamp = -1
    send(port, "STOP")

    while True:
        ok, frame = camera.read()
        if not ok:
            raise RuntimeError("摄像头读取失败")

        image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB),
        )
        timestamp = max(timestamp + 1, monotonic_ns() // 1_000_000)
        result = recognizer.recognize_for_video(image, timestamp)
        category = result.gestures[0][0] if result.gestures else None
        gesture = category.category_name if category and category.score >= 0.65 else ""
        frames = frames + 1 if gesture == previous else 1
        previous = gesture

        # 连续帧确认，长时间保持同一手势只触发一次。
        if frames >= 3 and gesture != accepted:
            accepted = gesture
            command = None
            if gesture == "Closed_Fist":
                moving = True
                command = f"JOY,{turn_x},0"
            elif gesture == "Open_Palm":
                moving = False
                command = "STOP"
            elif gesture == "Victory" and moving:
                turn_x = -turn_x
                command = f"JOY,{turn_x},0"
            if command:
                send(port, command)
                last_send = timestamp
                print(command, flush=True)

        if moving and timestamp - last_send >= 500:
            send(port, f"JOY,{turn_x},0")
            last_send = timestamp

        # 画出手部关键点，方便现场调试识别效果。
        height, width = frame.shape[:2]
        for hand in result.hand_landmarks:
            for point in hand:
                cv2.circle(frame, (int(point.x * width), int(point.y * height)), 3, (0, 255, 0), -1)
        cv2.putText(frame, f"{gesture or '--'}   {'Turning' if moving else 'Stopped'}",
                    (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.imshow("Smartdog", frame)
        if (cv2.waitKey(1) & 0xFF) in (27, ord("q")):
            break


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", help="例如 COM7")
    parser.add_argument("--baud", type=int, default=9600, help="蓝牙 9600，有线 115200")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--model", type=Path, default=Path(__file__).with_name("gesture_recognizer.task"))
    args = parser.parse_args()

    vision = mp.tasks.vision
    options = vision.GestureRecognizerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=args.model.read_bytes()),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1,
    )
    camera = cv2.VideoCapture(args.camera)
    try:
        if not camera.isOpened():
            raise RuntimeError("无法打开摄像头")
        with vision.GestureRecognizer.create_from_options(options) as recognizer:
            with serial.Serial(args.port, args.baud, write_timeout=0.5) as port:
                try:
                    control(camera, recognizer, port)
                finally:
                    send(port, "STOP")
    finally:
        camera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
