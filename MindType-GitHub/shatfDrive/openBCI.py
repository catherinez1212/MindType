from pyOpenBCI import OpenBCICyton
import time
import numpy as np
from threading import Thread, Lock
import threading
import serial
import serial.tools.list_ports
import logging
import queue

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("OpenBCI")
global eeg_data, last_sample_time


class openBCI_data():
    """EMG acquisition"""

    def __init__(self, portName, data_queues):
        super(openBCI_data, self).__init__()
        # Change COM here to the actual EEG device serial port
        self.is_openBCI_all = None
        self.portName = portName
        self.data_queue = data_queues
        self.openbci_allData = []
        try:
            self.board = OpenBCICyton(port=self.portName, baud=115200)
            print('openBCI_data Initialization complete ')
            self.is_open = True
        except Exception as exc:
            print(exc, 'Failed to open the EMG serial port; serial port error')
            print("Please check: 1. whether the device is paired 2. whether the COM port is correct 3. permission issues")
            self.is_open = False
        # Get all serial device instances.
        ports_list = list(serial.tools.list_ports.comports())
        if len(ports_list) <= 0:
            print("No serial device.")
        else:
            print("Available serial devices:")
            for com_port in ports_list:
                print(list(com_port)[0], list(com_port)[1])

    def raw_data_callback(self, sample):
        global eeg_data, last_sample_time

        self.data_queue.put(sample.channels_data)  # Put the data into the queue
        last_sample_time = time.time()
        logger.debug(f"Data received: {sample.channels_data[0]:.1f} uV")
        data = self.data_queue.get()
        self.openbci_allData.append(data)
        # print(data)
        # print(f"Data received: {sample.channels_data} uV,{self.openbci_allData}+{self.data_queue.qsize()}")
        if not self.is_openBCI_all:
            self.openbci_allData = self.openbci_allData[-3000:]

    def start_stream(self):
        self.board.start_stream(self.raw_data_callback)

    def reset_board(self):
        """Hard reset the device connection"""
        logger.warning("Trying to reconnect the device...")
        try:
            self.start_stream()
            board = OpenBCICyton(port=self.portName, baud=115200)
            board.ser.write(b'b')
            return board
        except Exception as e:
            logger.error(f"Reconnection failed: {e}")
            return None

    def run(self):
        global eeg_data, last_sample_time

        try:
            while True:
                # Check data liveness every 5 seconds
                print('01 openBCI_data')
                if self.is_open:
                    self.start_stream()
                    self.is_open = False
                    pass
                else:
                    print('Failed to start serial port openBCI_data')
                    break
               # print('1', len(self.openbci_allData[0]))
                if time.time() - last_sample_time > 5:
                    logger.error("Data stream interrupted!")
                    print("Data stream interrupted!")
                    self.start_stream()
                    """self.board.stop_stream()
                    new_board = self.reset_board()
                    if new_board:
                        self.board = new_board
                        self.board.start_stream(self.raw_data_callback)
                        last_sample_time = time.time()
                    else:
                        break"""
                # print('2', len(self.openbci_allData[0]))'''
                time.sleep(1)
                # print('3', len(self.openbci_allData[0]))
        except KeyboardInterrupt:
            print('Abnormal EEG exit')
            self.board.stop_stream()


if __name__ == '__main__':
    data_queue = queue.Queue(maxsize=50)  # Queue used to store serial data

    open_get = openBCI_data('com21', data_queue)
    print('port',open_get.board.reconnect())
