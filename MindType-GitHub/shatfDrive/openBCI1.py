from pyOpenBCI import OpenBCICyton
import time
import matplotlib.pyplot as plt
import numpy as np
from threading import Thread
import logging

logging.basicConfig(level=logging.DEBUG)  # Added at the top of the file


# Start the stream and set the callback
def raw_data_callback(sample):
    global eeg_data

    eeg_data = np.roll(eeg_data, -1, axis=1)
    eeg_data[:, -1] = sample.channels_data  # Update the data buffer
    print(f"Channel data: {sample.channels_data} {len(eeg_data)}{len(eeg_data[0])}")  # Optional printing


def start_stream():
    board.start_stream(raw_data_callback)


# Configuration parameters
PORT = 'COM29'  # COM port number of the Bluetooth/USB serial port (check in Device Manager)
SAMPLING_RATE = 250  # CytonDefault sampling rate 250 Hz
BUFFER_SIZE = 500  # Data buffer length (for plotting)

# Initialize the data buffer
eeg_data = np.zeros((8, BUFFER_SIZE))  # 8Channel
timestamps = np.linspace(-BUFFER_SIZE / SAMPLING_RATE, 0, BUFFER_SIZE)

# Initialize the OpenBCI device
try:
    board = OpenBCICyton(port=PORT, baud=115200)
    # Manually send the start-stream command
    board.ser.write(b'b')  # Send in binary format 'b' Command
    print('Send in binary format ')
    # Start the data stream
    stream_thread = Thread(target=start_stream)
    stream_thread.start()

except Exception as e:
    print(f"Connection failed: {e}")
    print("Please check: 1. whether the device is paired 2. whether the COM port is correct 3. permission issues")
    exit()

print("Waiting for the data stream to initialize...")
time.sleep(2)  # Wait for the device to start transmitting data

# Real-time plotting initialization
plt.ion()
fig, ax = plt.subplots()
lines = [ax.plot(timestamps, eeg_data[i])[0] for i in range(8)]
ax.set_xlabel('Time (s)')
ax.set_ylabel('EEG (uV)')
ax.set_title('OpenBCI Real-time EEG')

# Main loop (update plotting)
try:
    print('Update the plot')
    while True:
        # Update the curve data
        if np.any(eeg_data[:, -10:] != 0):  # Update when new data arrives
            for i, line in enumerate(lines):
                line.set_ydata(eeg_data[i])
                line.set_xdata(timestamps)
            ax.relim()
            ax.autoscale_view()
            fig.canvas.draw()
            fig.canvas.flush_events()
        time.sleep(0.05)  # Reduce the refresh rate to 20 Hz

except KeyboardInterrupt:
    print("Stopping the data stream...")
    board.stop_stream()
    plt.close()
