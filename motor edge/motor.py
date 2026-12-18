
import serial
import time
import os
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from openpyxl import Workbook, load_workbook
from datetime import datetime
from collections import deque

# Change COM3 to your ESP32 port
PORT = "COM5"
BAUD = 115200

EXCEL_FILE = "Motor_Health_Data.xlsx"

print("Connecting to ESP32...")
ser = serial.Serial(PORT, BAUD, timeout=0.1)

# ESP32 may reset when serial port opens
time.sleep(2)

# Excel setup
if os.path.exists(EXCEL_FILE):
    wb = load_workbook(EXCEL_FILE)
    ws = wb.active
else:
    wb = Workbook()
    ws = wb.active
    ws.title = "Motor Monitoring"
    ws.append([
        "Date_Time",
        "Time_ms",
        "Temperature_ADC",
        "Current_A",
        "Vibration_Count",
        "Status",
        "Mode"
    ])

# Keep last 100 readings for live graphs
times = deque(maxlen=100)
temperatures = deque(maxlen=100)
currents = deque(maxlen=100)
vibrations = deque(maxlen=100)

start_time = time.time()
latest_status = "WAITING"
latest_mode = "REAL"

# Dashboard
fig, axes = plt.subplots(3, 1, figsize=(11, 8))
fig.suptitle("MULTIMODAL MOTOR HEALTH MONITORING")

line_temp, = axes[0].plot([], [], label="Temperature ADC")
line_current, = axes[1].plot([], [], label="Current (A)")
line_vibration, = axes[2].plot([], [], label="Vibration events")

axes[0].set_title("Temperature Sensor Monitoring")
axes[1].set_title("Current Sensor Monitoring")
axes[2].set_title("Vibration Sensor Monitoring")

axes[0].set_ylabel("ADC Reading")
axes[1].set_ylabel("Current (A)")
axes[2].set_ylabel("Events / second")

for ax in axes:
    ax.set_xlabel("Time (seconds)")
    ax.grid(True)
    ax.legend(loc="upper left")

status_text = fig.text(
    0.5, 0.015,
    "Waiting for ESP32...",
    ha="center",
    fontsize=13
)

# Keyboard demo controls
def send_command(command):
    ser.write((command + "\n").encode())
    print("Selected mode:", command)

def key_press(event):
    if event.key == "0":
        send_command("REAL")
    elif event.key == "1":
        send_command("DEMO_TEMP")
    elif event.key == "2":
        send_command("DEMO_CURRENT")
    elif event.key == "3":
        send_command("DEMO_VIB")

fig.canvas.mpl_connect("key_press_event", key_press)

def update(frame):
    global latest_status, latest_mode

    # Read all available serial lines
    while ser.in_waiting:
        line = ser.readline().decode(
            "utf-8", errors="ignore"
        ).strip()

        if not line.startswith("DATA,"):
            if line:
                print(line)
            continue

        values = line.split(",")

        if len(values) != 7:
            continue

        try:
            time_ms = int(values[1])
            temp_adc = float(values[2])
            current = float(values[3])
            vibration = float(values[4])
            status = values[5]
            mode = values[6]

            elapsed = time.time() - start_time

            times.append(elapsed)
            temperatures.append(temp_adc)
            currents.append(current)
            vibrations.append(vibration)

            latest_status = status
            latest_mode = mode

            # Save every received reading to Excel
            ws.append([
                datetime.now().strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
                time_ms,
                temp_adc,
                current,
                vibration,
                status,
                mode
            ])

            wb.save(EXCEL_FILE)

            print(
                "Temperature ADC:", temp_adc,
                "| Current:", current,
                "| Vibration:", vibration,
                "| Status:", status,
                "| Mode:", mode
            )

        except ValueError:
            continue

    # Update graphs
    if len(times) > 0:
        line_temp.set_data(times, temperatures)
        line_current.set_data(times, currents)
        line_vibration.set_data(times, vibrations)

        for ax in axes:
            ax.relim()
            ax.autoscale_view()

    status_text.set_text(
        "MOTOR STATUS: " + latest_status +
        "       MODE: " + latest_mode +
        "\nKeys: 0=REAL | 1=OVERHEAT | "
        "2=OVERCURRENT | 3=VIBRATION"
    )

    return (
        line_temp,
        line_current,
        line_vibration,
        status_text
    )

ani = FuncAnimation(
    fig,
    update,
    interval=200,
    cache_frame_data=False
)

try:
    plt.tight_layout(rect=[0, 0.07, 1, 0.96])
    plt.show()

finally:
    wb.save(EXCEL_FILE)
    ser.close()
    print("Excel file saved:", EXCEL_FILE)
