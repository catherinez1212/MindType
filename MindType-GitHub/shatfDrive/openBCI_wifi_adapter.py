import argparse
import logging
import time
from brainflow.board_shim import BoardShim, BrainFlowInputParams, BoardIds
from brainflow.data_filter import DataFilter, FilterTypes, DetrendOperations
from shatfDrive.openBCI_wifi import Graph


class OpenBCIWifiAdapter:
    """
    Adapter class that exposes the functionality of openBCI_wifi.py to motorWin.py
    """

    def __init__(self, serial_port="COM21", board_id=BoardIds.CYTON_BOARD):
        """
        Initialize the OpenBCI WiFi adapter
        
        Args:
            ip_address: IPAddress
            ip_port: Port number
            board_id: Board ID
        """
        # Initialize parameters
        self.params = BrainFlowInputParams()
        # self.params.ip_address = ip_address
        self.params.serial_port = serial_port
        self.board_id = board_id

        # Initialize the board
        self.board = BoardShim(self.board_id, self.params)
        
        # Initialize the Graph object (no-UI mode)
        self.graph = Graph(self.board, use_ui=False)
        
        # Data storage
        self.openbci_allData = []
        self.is_open = False
        self.is_openBCI_all = False
        self.is_streaming_flag = False  # Add the stream status flag
        
    def prepare_session(self):
        """Prepare the session"""
        try:
            self.board.prepare_session()
            self.is_open = True
            return True
        except Exception as e:
            print(f"Session preparation failed: {e}")
            self.is_open = False
            return False
            
    def start_stream(self):
        """Start the data stream"""
        try:
            # Check whether the data stream is already running
            if self.is_streaming_flag:
                print("The data stream is already running")
                return True
                
            self.board.start_stream(450000)
            self.is_open = True
            self.is_streaming_flag = True  # Set the stream status flag
            print("Start the data stream")
            return True
        except Exception as e:
            print(f"Failed to start the data stream: {e}")
            self.is_open = False
            self.is_streaming_flag = False
            return False
            
    def stop_stream(self):
        """Stop the data stream"""
        try:
            # Check whether the data stream is running
            if self.board.is_prepared() and self.is_streaming():
                self.board.stop_stream()
            self.is_open = False
            self.is_streaming_flag = False  # Reset the stream status flag
            print("Stop the data stream")
        except Exception as e:
            print(f"Error while stopping the data stream: {e}")
            
    def release_session(self):
        """Release the session"""
        try:
            if self.board.is_prepared():
                self.board.release_session()
            self.is_open = False
            self.is_streaming_flag = False
        except Exception as e:
            print(f"Error while releasing the session: {e}")
            
    def is_streaming(self):
        """Check whether data streaming is active"""
        # Use a custom flag to check the data stream status
        return self.is_streaming_flag
            
    def get_data(self):
        """
        Get the processed data
        Return channel values and band powers
        """
        try:
            if self.board.is_prepared() and self.is_streaming():
                # Use the Graph.update_no_ui method to get the processed data
                channel_values, avg_bands = self.graph.update_no_ui()
                
                # Append the data to openbci_allData
                if len(channel_values) > 0:
                    # channel_valuesis a list where each element holds one channel of data
                    self.openbci_allData = channel_values
                        
                return channel_values, avg_bands
            else:
                return [], [0, 0, 0, 0, 0]
        except Exception as e:
            print(f"Error while getting data: {e}")
            return [], [0, 0, 0, 0, 0]
            
    def reset_board(self):
        """Reset the board"""
        try:
            self.stop_stream()
            self.release_session()
            time.sleep(1)
            self.prepare_session()
            self.start_stream()
            return True
        except Exception as e:
            print(f"Failed to reset the board: {e}")
            return False


def create_openbci_wifi_adapter(serial_port="COM21"):
    """
    Factory function that creates an OpenBCI WiFi adapter instance
    
    Args:
        ip_address: IPAddress
        
    Returns:
        OpenBCIWifiAdapterInstance
    """
    adapter = OpenBCIWifiAdapter(serial_port=serial_port, board_id=BoardIds.CYTON_BOARD)
    
    # Prepare and start the session
    if adapter.prepare_session():
        if adapter.start_stream():
            print("OpenBCI Serial connection successful")
        else:
            print("OpenBCI Failed to start the serial stream")
    else:
        print("OpenBCI Serial session preparation failed")
        
    return adapter