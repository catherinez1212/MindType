import argparse
import logging
import time
from typing import List, Tuple, Optional, Callable

import pyqtgraph as pg
import numpy as np
from brainflow.board_shim import BoardShim, BrainFlowInputParams, BoardIds
from brainflow.data_filter import DataFilter, FilterTypes, WindowOperations, DetrendOperations

# Fix the Qt import issue
from pyqtgraph.Qt import QtWidgets, QtCore


class EEGProcessor:
    """
    EEGSignal handler for third-party calls
    
    Provides the following features:
    1. EEGData acquisition
    2. Real-time data filtering and processing
    3. Optional GUI display
    4. Data callback mechanism
    """
    
    def __init__(self, board_shim: BoardShim, use_ui: bool = True, 
                 data_callback: Optional[Callable] = None):
        """
        Initialize the EEG processor
        
        Args:
            board_shim: BrainFlowBoard object
            use_ui: Whether to use the GUI
            data_callback: Data callback, invoked on each update
        """
        self.board_id = board_shim.get_board_id()
        self.board_shim = board_shim
        self.exg_channels = BoardShim.get_exg_channels(self.board_id)
        self.sampling_rate = BoardShim.get_sampling_rate(self.board_id)
        self.update_speed_ms = 50
        self.window_size = 4
        self.num_points = self.window_size * self.sampling_rate
        
        # Initialize the channel_values array to store the current value of each channel
        self.channel_values = [0.0] * len(self.exg_channels)
        self.use_ui = use_ui
        self.data_callback = data_callback
        self.is_running = False
        
        # Initialize GUI components (if needed)
        if self.use_ui:
            pg.setConfigOption('background', 'w')
            pg.setConfigOption('foreground', 'k')
            
            # Fix the usage of QApplication
            self.app = QtWidgets.QApplication.instance()
            if self.app is None:
                self.app = QtWidgets.QApplication([])
            
            self.win = pg.GraphicsLayoutWidget(show=True, title='BrainFlow Plot', size=(1200, 800))

            self._init_pens()
            self._init_timeseries()
            self._init_psd()
            self._init_band_plot()

            # Keep a reference to timer to prevent garbage collection
            self.timer = QtCore.QTimer()
            self.timer.timeout.connect(self._update_with_ui)
        else:
            # Some variables also need to be initialized in non-UI mode
            self.psd_size = DataFilter.get_nearest_power_of_two(self.sampling_rate)
            self._init_pens()
            
        logging.info(f"EEG Processor initialized with {len(self.exg_channels)} channels")

    def _init_pens(self):
        """Initialize pen and colors"""
        self.pens = list()
        self.brushes = list()
        colors = ['#A54E4E', '#A473B6', '#5B45A4', '#2079D2', '#32B798', '#2FA537', '#9DA52F', '#A57E2F', '#A53B2F',
                  '#4E79A7', '#F28E2B', '#E15759', '#76B7B2', '#59A14F', '#EDC948', '#B07AA1']
        for i in range(len(colors)):
            pen = pg.mkPen({'color': colors[i], 'width': 2})
            self.pens.append(pen)
            brush = pg.mkBrush(colors[i])
            self.brushes.append(brush)

    def _init_timeseries(self):
        """Initialize the time-series plot"""
        if not self.use_ui:
            return
            
        self.plots = list()
        self.curves = list()
        # Supports 16-channel display
        for i in range(len(self.exg_channels)):
            p = self.win.addPlot(row=i, col=0)
            p.showAxis('left', False)
            p.setMenuEnabled('left', False)
            p.showAxis('bottom', False)
            p.setMenuEnabled('bottom', False)
            if i == 0:
                p.setTitle('TimeSeries Plot')
            self.plots.append(p)
            curve = p.plot(pen=self.pens[i % len(self.pens)])
            self.curves.append(curve)

    def _init_psd(self):
        """Initialize the power spectral density plot"""
        if not self.use_ui:
            return
            
        # Dynamically set the PSD plot rows based on the actual channel count
        self.psd_plot = self.win.addPlot(row=0, col=1, rowspan=max(1, len(self.exg_channels) // 2))
        self.psd_plot.showAxis('left', False)
        self.psd_plot.setMenuEnabled('left', False)
        self.psd_plot.setTitle('PSD Plot')
        self.psd_plot.setLogMode(False, True)
        self.psd_curves = list()
        self.psd_size = DataFilter.get_nearest_power_of_two(self.sampling_rate)
        for i in range(len(self.exg_channels)):
            psd_curve = self.psd_plot.plot(pen=self.pens[i % len(self.pens)])
            psd_curve.setDownsampling(auto=True, method='mean', ds=3)
            self.psd_curves.append(psd_curve)

    def _init_band_plot(self):
        """Initialize the band power plot"""
        if not self.use_ui:
            return
            
        # Dynamically set the BandPower plot rows based on the actual channel count
        band_plot_row = max(1, len(self.exg_channels) // 2)
        self.band_plot = self.win.addPlot(row=band_plot_row, col=1,
                                          rowspan=max(1, len(self.exg_channels) // 2))
        self.band_plot.showAxis('left', False)
        self.band_plot.setMenuEnabled('left', False)
        self.band_plot.showAxis('bottom', False)
        self.band_plot.setMenuEnabled('bottom', False)
        self.band_plot.setTitle('BandPower Plot')
        y = [0, 0, 0, 0, 0]
        x = [1, 2, 3, 4, 5]
        self.band_bar = pg.BarGraphItem(x=x, height=y, width=0.8, pen=self.pens[0], brush=self.brushes[0])
        self.band_plot.addItem(self.band_bar)

    def _process_data(self) -> Tuple[List, List]:
        """
        Process EEG data
        
        Returns:
            tuple: (channel_values, avg_bands) - Channel values and average band powers
        """
        # Get the current EEG data from the device; the number of data points is self.num_points
        data = self.board_shim.get_current_board_data(self.num_points)
        
        # Initialize the array of average power for each frequency band
        avg_bands = [0, 0, 0, 0, 0]

        # Iterate over each EEG channel
        for count, channel in enumerate(self.exg_channels):
            # Detrend the data to remove the DC component
            DataFilter.detrend(data[channel], DetrendOperations.CONSTANT.value)

            # Apply a band-pass filter keeping the 3-45 Hz range (the effective EEG band)
            DataFilter.perform_bandpass(data[channel], self.sampling_rate, 3.0, 45.0, 2,
                                        FilterTypes.BUTTERWORTH_ZERO_PHASE, 0)

            # Apply a band-stop filter to remove 50 Hz mains interference (48-52 Hz)
            DataFilter.perform_bandstop(data[channel], self.sampling_rate, 48.0, 52.0, 2,
                                        FilterTypes.BUTTERWORTH_ZERO_PHASE, 0)

            # Apply another band-stop filter to remove 60 Hz mains interference (58-62 Hz)
            DataFilter.perform_bandstop(data[channel], self.sampling_rate, 58.0, 62.0, 2,
                                        FilterTypes.BUTTERWORTH_ZERO_PHASE, 0)

            if self.use_ui:
                # Update the time-series plot to show the current channel data
                self.curves[count].setData(data[channel].tolist())

            # Store the data value of the current channel (the latest data point)
            self.channel_values[count] = data[channel][-1] if len(data[channel]) > 0 else 0.0
            
            # If the data is long enough for power spectral density analysis
            if data.shape[1] > self.psd_size:
                # Compute the Welch power spectral density
                psd_data = DataFilter.get_psd_welch(data[channel], self.psd_size, self.psd_size // 2,
                                                    self.sampling_rate,
                                                    WindowOperations.BLACKMAN_HARRIS.value)
                lim = min(70, len(psd_data[0]))

                if self.use_ui:
                    # Update the power spectral density plot
                    self.psd_curves[count].setData(psd_data[1][0:lim].tolist(), psd_data[0][0:lim].tolist())

                # Accumulate the power of each band
                avg_bands[0] = avg_bands[0] + DataFilter.get_band_power(psd_data, 2.0, 4.0)  # Deltawave (2-4Hz)
                avg_bands[1] = avg_bands[1] + DataFilter.get_band_power(psd_data, 4.0, 8.0)  # Thetawave (4-8Hz)
                avg_bands[2] = avg_bands[2] + DataFilter.get_band_power(psd_data, 8.0, 13.0)  # Alphawave (8-13Hz)
                avg_bands[3] = avg_bands[3] + DataFilter.get_band_power(psd_data, 13.0, 30.0)  # Betawave (13-30Hz)
                avg_bands[4] = avg_bands[4] + DataFilter.get_band_power(psd_data, 30.0, 50.0)  # Gammawave (30-50Hz)

        # Compute the average power of each band
        avg_bands = [int(x * 100 / len(self.exg_channels)) for x in avg_bands]
        
        if self.use_ui:
            self.band_bar.setOpts(height=avg_bands)

        return self.channel_values, avg_bands

    def _update_with_ui(self):
        """Update method with UI"""
        try:
            channel_values, avg_bands = self._process_data()
            
            # Call the callback function (if provided)
            if self.data_callback:
                self.data_callback(channel_values, avg_bands)
                
            # Process pending GUI events to keep the UI responsive
            self.app.processEvents()
        except Exception as e:
            logging.error(f"Error in UI update: {e}")

    def _update_without_ui(self):
        """Update method without UI"""
        try:
            channel_values, avg_bands = self._process_data()
            
            # Call the callback function (if provided)
            if self.data_callback:
                self.data_callback(channel_values, avg_bands)
                
            return channel_values, avg_bands
        except Exception as e:
            logging.error(f"Error in non-UI update: {e}")
            return None, None

    def start_stream(self):
        """Start data stream processing"""
        self.is_running = True
        if self.use_ui:
            self.timer.start(self.update_speed_ms)
        else:
            # In no-UI mode, an external loop must call the update method
            pass

    def stop_stream(self):
        """Stop data stream processing"""
        self.is_running = False
        if self.use_ui:
            self.timer.stop()

    def update(self):
        """
        Update data (for external calls)
        In no-UI mode, external code must call this method periodically
        """
        if self.use_ui:
            raise RuntimeError("In UI mode, updates are handled automatically")
        return self._update_without_ui()

    def get_channel_values(self) -> List[float]:
        """Get the current channel values"""
        return self.channel_values.copy()

    def run_event_loop(self):
        """
        Run the event loop (only used in UI mode)
        """
        if not self.use_ui:
            raise RuntimeError("Event loop only available in UI mode")
            
        if self.app:
            self.app.exec()


class EEGProcessorFactory:
    """
    EEGProcessor factory class that simplifies third-party use
    """
    
    @staticmethod
    def create_processor_from_args(use_ui: bool = True, 
                                 data_callback: Optional[Callable] = None) -> EEGProcessor:
        """
        Create the EEG processor from command-line arguments
        
        Args:
            use_ui: Whether to use the GUI
            data_callback: Data callback
            
        Returns:
            EEGProcessor: The created processor instance
        """
        parser = argparse.ArgumentParser()
        parser.add_argument('--timeout', type=int, help='timeout for device discovery or connection', required=False,
                            default=0)
        parser.add_argument('--ip-port', type=int, help='ip port', required=False, default=0)
        parser.add_argument('--ip-protocol', type=int, help='ip protocol, check IpProtocolType enum', required=False,
                            default=0)
        parser.add_argument('--ip-address', type=str, help='ip address', required=False, default='')
        parser.add_argument('--serial-port', type=str, help='serial port', required=False, default='')
        parser.add_argument('--mac-address', type=str, help='mac address', required=False, default='')
        parser.add_argument('--other-info', type=str, help='other info', required=False, default='')
        parser.add_argument('--streamer-params', type=str, help='streamer params', required=False, default='')
        parser.add_argument('--serial-number', type=str, help='serial number', required=False, default='')
        parser.add_argument('--board-id', type=int, help='board id, check docs to get a list of supported boards',
                            required=False, default=BoardIds.SYNTHETIC_BOARD)
        parser.add_argument('--file', type=str, help='file', required=False, default='')
        parser.add_argument('--master-board', type=int, help='master board id for streaming and playback boards',
                            required=False, default=BoardIds.NO_BOARD)
        
        args = parser.parse_args()

        params = BrainFlowInputParams()
        params.ip_port = args.ip_port
        params.serial_port = args.serial_port
        params.mac_address = args.mac_address
        params.other_info = args.other_info
        params.serial_number = args.serial_number
        params.ip_address = args.ip_address
        params.ip_protocol = args.ip_protocol
        params.timeout = args.timeout
        params.file = args.file
        params.master_board = args.master_board

        board_shim = BoardShim(args.board_id, params)
        board_shim.prepare_session()
        board_shim.start_stream(450000, args.streamer_params)
        
        return EEGProcessor(board_shim, use_ui=use_ui, data_callback=data_callback)
    
    @staticmethod
    def create_processor_from_params(params: BrainFlowInputParams, 
                                   board_id: int = BoardIds.SYNTHETIC_BOARD,
                                   use_ui: bool = True,
                                   data_callback: Optional[Callable] = None) -> EEGProcessor:
        """
        Create the EEG processor from parameters
        
        Args:
            params: BrainFlowInput parameters
            board_id: Board ID
            use_ui: Whether to use the GUI
            data_callback: Data callback
            
        Returns:
            EEGProcessor: The created processor instance
        """
        board_shim = BoardShim(board_id, params)
        board_shim.prepare_session()
        board_shim.start_stream(450000, '')
        
        return EEGProcessor(board_shim, use_ui=use_ui, data_callback=data_callback)


def example_data_callback(channel_values: List[float], avg_bands: List[int]):
    """
    Example data callback
    
    Args:
        channel_values: Current value of each channel
        avg_bands: Average band power [delta, theta, alpha, beta, gamma]
    """
    print(f"Channel values: {channel_values}")
    print(f"Average bands: {avg_bands}")


def main():
    """Main function example"""
    BoardShim.enable_dev_board_logger()
    logging.basicConfig(level=logging.DEBUG)
    
    try:
        # Create the processor (using the example callback)
        processor = EEGProcessorFactory.create_processor_from_args(
            use_ui=True, 
            data_callback=example_data_callback
        )
        
        # Start the data stream
        processor.start_stream()
        
        # Run the event loop (only needed in UI mode)
        if processor.use_ui:
            processor.run_event_loop()
        else:
            # Processing loop in no-UI mode
            try:
                while True:
                    processor.update()
                    time.sleep(0.05)  # 50msUpdate interval
            except KeyboardInterrupt:
                print("\nStopping data collection...")
                
    except Exception as e:
        logging.error(f"Error in main: {e}")
    finally:
        # Clean up resources
        # Note: in real use, keep a reference to board_shim so it can be released properly
        logging.info('Session completed')


if __name__ == '__main__':
    main()