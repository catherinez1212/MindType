import argparse
import logging
import time

import pyqtgraph as pg
from brainflow.board_shim import BoardShim, BrainFlowInputParams, BoardIds
from brainflow.data_filter import DataFilter, FilterTypes, WindowOperations, DetrendOperations

# Fix the Qt import issue
from pyqtgraph.Qt import QtWidgets, QtCore

# If the import above fails, try the traditional import
# from pyqtgraph.Qt.QtWidgets import QApplication
# from pyqtgraph.Qt.QtCore import QTimer


class Graph:
    def __init__(self, board_shim, use_ui=True):
        pg.setConfigOption('background', 'w')
        pg.setConfigOption('foreground', 'k')

        self.board_id = board_shim.get_board_id()
        self.board_shim = board_shim
        self.exg_channels = BoardShim.get_exg_channels(self.board_id)
        self.sampling_rate = BoardShim.get_sampling_rate(self.board_id)
        self.update_speed_ms = 50
        self.window_size = 4
        self.num_points = self.window_size * self.sampling_rate
        print(f"EXG channels: {self.exg_channels}, Number of points: {self.num_points}")

        # Initialize the channel_values array to store the current value of each channel
        self.channel_values = [0.0] * len(self.exg_channels)

        self.use_ui = use_ui

        if self.use_ui:
            # Fix the usage of QApplication
            self.app = QtWidgets.QApplication([])
            # Optimize the window size for 16-channel display
            self.win = pg.GraphicsLayoutWidget(show=True, title='BrainFlow 16-Channel EEG Plot', size=(1400, 900))

            self._init_pens()
            self._init_timeseries()
            self._init_psd()
            self._init_band_plot()

            # Keep a reference to timer to prevent garbage collection
            self.timer = QtCore.QTimer()
            self.timer.timeout.connect(self.update)
            self.timer.start(self.update_speed_ms)
        else:
            # Some variables also need to be initialized in non-UI mode
            self.psd_size = DataFilter.get_nearest_power_of_two(self.sampling_rate)
            self._init_pens()

        # Note: do not call self.app.exec_() here; call it in the main function instead

    def _init_pens(self):
        """Initialize pen and brush colors"""
        self.pens = list()
        self.brushes = list()
        # Extended color list to better support 16-channel display
        colors = [
            '#A54E4E', '#A473B6', '#5B45A4', '#2079D2', 
            '#32B798', '#2FA537', '#9DA52F', '#A57E2F', 
            '#A53B2F', '#4E79A7', '#F28E2B', '#E15759', 
            '#76B7B2', '#59A14F', '#EDC948', '#B07AA1'
        ]
        for i in range(len(colors)):
            pen = pg.mkPen({'color': colors[i], 'width': 2})
            self.pens.append(pen)
            brush = pg.mkBrush(colors[i])
            self.brushes.append(brush)

    def _init_timeseries(self):
        """Initialize the time-series plot"""
        self.plots = list()
        self.curves = list()
        # Optimize the 16-channel display layout
        for i in range(len(self.exg_channels)):
            # Use a more reasonable layout showing 8 channels per column
            row = i % 8
            col = i // 8
            p = self.win.addPlot(row=row, col=col)
            p.showAxis('left', False)
            p.setMenuEnabled('left', False)
            p.showAxis('bottom', False)
            p.setMenuEnabled('bottom', False)
            if i == 0:
                p.setTitle('TimeSeries Plot')
            self.plots.append(p)
            curve = p.plot(pen=self.pens[i % len(self.pens)])
            # Add channel labels
            p.setLabel('left', f'Ch{i+1}')
            self.curves.append(curve)

    def _init_psd(self):
        """Initialize the power spectral density plot"""
        # Dynamically set the PSD plot position based on the actual channel count
        self.psd_plot = self.win.addPlot(row=0, col=2, rowspan=4)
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
        # Dynamically set the BandPower plot position based on the actual channel count
        self.band_plot = self.win.addPlot(row=4, col=2, rowspan=4)
        self.band_plot.showAxis('left', False)
        self.band_plot.setMenuEnabled('left', False)
        self.band_plot.showAxis('bottom', False)
        self.band_plot.setMenuEnabled('bottom', False)
        self.band_plot.setTitle('BandPower Plot')
        y = [0, 0, 0, 0, 0]
        x = [1, 2, 3, 4, 5]
        self.band_bar = pg.BarGraphItem(x=x, height=y, width=0.8, pen=self.pens[0], brush=self.brushes[0])
        self.band_plot.addItem(self.band_bar)

    def update(self):
        """Update the data and chart display"""
        try:
            # Get the current EEG data from the device; the number of data points is self.num_points
            data = self.board_shim.get_current_board_data(self.num_points)
            
            # Initialize the array of average power for each frequency band
            avg_bands = [0, 0, 0, 0, 0]

            # Iterate over each EEG channel
            for count, channel in enumerate(self.exg_channels):
                # Check whether there is enough data
                if data.shape[1] == 0:
                    continue
                    
                # Detrend the data to remove the DC component
                DataFilter.detrend(data[channel], DetrendOperations.CONSTANT.value)

                # Apply a band-pass filter keeping the 0.5-45 Hz range (the effective EEG band)
                DataFilter.perform_bandpass(data[channel], self.sampling_rate, 0.5, 45.0, 2,
                                            FilterTypes.BUTTERWORTH_ZERO_PHASE, 0)

                # Apply a band-stop filter to remove 50 Hz mains interference (48-52 Hz)
                DataFilter.perform_bandstop(data[channel], self.sampling_rate, 48.0, 52.0, 2,
                                            FilterTypes.BUTTERWORTH_ZERO_PHASE, 0)

                if self.use_ui:
                    # Update the time-series plot to show the current channel data
                    self.curves[count].setData(data[channel].tolist())

                # Store the data value of the current channel
                self.channel_values[count] = data[channel]
                
                # If the data is long enough for power spectral density analysis
                if data.shape[1] > self.psd_size:
                    try:
                        # Compute the Welch power spectral density
                        psd_data = DataFilter.get_psd_welch(data[channel], self.psd_size, self.psd_size // 2,
                                                            self.sampling_rate,
                                                            WindowOperations.BLACKMAN_HARRIS.value)
                        lim = min(70, len(psd_data[0]))

                        if self.use_ui:
                            # Update the power spectral density plot
                            self.psd_curves[count].setData(psd_data[1][0:lim].tolist(), psd_data[0][0:lim].tolist())

                        # Accumulate the power of each band
                        avg_bands[0] = avg_bands[0] + DataFilter.get_band_power(psd_data, 0.5, 4.0)   # Deltawave (0.5-4Hz)
                        avg_bands[1] = avg_bands[1] + DataFilter.get_band_power(psd_data, 4.0, 8.0)   # Thetawave (4-8Hz)
                        avg_bands[2] = avg_bands[2] + DataFilter.get_band_power(psd_data, 8.0, 13.0)  # Alphawave (8-13Hz)
                        avg_bands[3] = avg_bands[3] + DataFilter.get_band_power(psd_data, 13.0, 30.0) # Betawave (13-30Hz)
                        avg_bands[4] = avg_bands[4] + DataFilter.get_band_power(psd_data, 30.0, 45.0) # Gammawave (30-45Hz)
                    except Exception as e:
                        logging.warning(f"Error processing PSD for channel {channel}: {e}")
                        continue
                        
            # Compute the average power of each band and update the band-power bar chart
            if len(self.exg_channels) > 0:
                avg_bands = [int(x * 100 / len(self.exg_channels)) for x in avg_bands]
            else:
                avg_bands = [0, 0, 0, 0, 0]

            if self.use_ui:
                self.band_bar.setOpts(height=avg_bands)
                # Process pending GUI events to keep the UI responsive
                self.app.processEvents()

            return self.channel_values, avg_bands
            
        except Exception as e:
            logging.error(f"Error in update method: {e}")
            return self.channel_values, [0, 0, 0, 0, 0]

    def update_no_ui(self):
        """Data acquisition and processing function without UI"""
        return self.update()


def main():
    BoardShim.enable_dev_board_logger()
    logging.basicConfig(level=logging.DEBUG)

    parser = argparse.ArgumentParser()
    # use docs to check which parameters are required for specific board, e.g. for Cyton - set serial port
    parser.add_argument('--timeout', type=int, help='timeout for device discovery or connection', required=False,
                        default=0)
    parser.add_argument('--ip-port', type=int, help='ip port', required=False, default=3)
    parser.add_argument('--ip-protocol', type=int, help='ip protocol, check IpProtocolType enum', required=False,
                        default=0)
    parser.add_argument('--ip-address', type=str, help='ip address', required=False, default='192.168.4.1')
    parser.add_argument('--serial-port', type=str, help='serial port', required=False, default='')
    parser.add_argument('--mac-address', type=str, help='mac address', required=False, default='')
    parser.add_argument('--other-info', type=str, help='other info', required=False, default='')
    parser.add_argument('--streamer-params', type=str, help='streamer params', required=False, default='')
    parser.add_argument('--serial-number', type=str, help='serial number', required=False, default='')
    parser.add_argument('--board-id', type=int, help='board id, check docs to get a list of supported boards',
                        required=False, default=BoardIds.CYTON_WIFI_BOARD)
    parser.add_argument('--file', type=str, help='file', required=False, default='')
    parser.add_argument('--master-board', type=int, help='master board id for streaming and playback boards',
                        required=False, default=BoardIds.NO_BOARD)
    # Add the no-ui argument
    parser.add_argument('--no-ui', action='store_true', help='disable UI and run in console mode')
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
    graph = None
    try:
        board_shim.prepare_session()
        board_shim.start_stream(450000, args.streamer_params)
        # Decide whether to use the UI based on the argument
        use_ui = not args.no_ui
        if not use_ui:
            print("Running in no-UI mode. Press Ctrl+C to stop.")

        graph = Graph(board_shim, use_ui=use_ui)

        if use_ui:
            # Run the event loop here
            graph.app.exec()
        else:
            # Run in no-UI mode
            try:
                while True:
                    values, bands = graph.update_no_ui()
                    # Data can be processed here, e.g. saved to a file or sent to another system
                    time.sleep(0.01)  # Limit the update rate to reduce CPU usage
            except KeyboardInterrupt:
                print("\nStopping data collection...")
    except BaseException:
        logging.warning('Exception', exc_info=True)
    finally:
        if board_shim.is_prepared():
            logging.info('Releasing session')
            board_shim.release_session()


if __name__ == '__main__':
    main()
    #  Enter in the terminal: python -u ".\eeg\plot_real_time.py" --ip-address 192.168.4.1 --board-id 5  --ip-port 3
    # If you want to run in no-UI mode, add the --no-ui argument: python shatfDrive/test_BCI.py --ip-address 192.168.4.1 --no-ui