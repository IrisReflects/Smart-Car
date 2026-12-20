"""通过蓝牙虚拟 COM 口或 USB 转 TTL，用鼠标摇杆控制机器狗。"""

import argparse
import tkinter as tk

import serial


def run(port):
    window = tk.Tk()
    window.title("曼波机器狗摇杆")
    canvas = tk.Canvas(window, width=260, height=260, bg="white")
    canvas.pack()
    canvas.create_oval(30, 30, 230, 230, outline="#999")
    for text, x, y in (("前", 130, 15), ("后", 130, 245),
                       ("左", 15, 130), ("右", 245, 130)):
        canvas.create_text(x, y, text=text)
    knob = canvas.create_oval(114, 114, 146, 146, fill="#2868ad", outline="")
    status = tk.StringVar(value="拖动摇杆，松手停止")
    tk.Label(window, textvariable=status).pack()
    x = y = 0
    moving = False

    def send(command):
        try:
            port.write(f"{command}\n".encode("ascii"))
        except serial.SerialException as error:
            status.set(f"串口错误：{error}")
            return False
        return True

    def drag(event):
        nonlocal x, y
        x = max(-100, min(100, event.x - 130))
        y = max(-100, min(100, 130 - event.y))
        canvas.coords(knob, 114 + x, 114 - y, 146 + x, 146 - y)

    def stop(_event=None):
        nonlocal x, y, moving
        x = y = 0
        moving = False
        canvas.coords(knob, 114, 114, 146, 146)
        send("STOP")

    def refresh():
        nonlocal moving
        if max(abs(x), abs(y)) > 20:
            moving = send(f"JOY,{x},{y}")
            if not moving:
                stop()
        elif moving:
            send("STOP")
            moving = False
        window.after(100, refresh)

    tk.Button(window, text="STOP", command=stop).pack(fill="x")
    canvas.bind("<Button-1>", drag)
    canvas.bind("<B1-Motion>", drag)
    window.bind("<ButtonRelease-1>", stop)
    window.bind("<Escape>", stop)
    window.bind("<FocusOut>", stop)
    try:
        send("STOP")
        refresh()
        window.mainloop()
    finally:
        send("STOP")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", help="例如 COM7")
    parser.add_argument("--baud", type=int, default=9600)
    args = parser.parse_args()
    with serial.Serial(args.port, args.baud, write_timeout=0.2) as port:
        run(port)


if __name__ == "__main__":
    main()
