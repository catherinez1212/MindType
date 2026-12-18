import csv
import os

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"  # Disable GPU

'''from tensorflow.python.pywrap_tensorflow_internal import *
from tensorflow.python.checkpoint import checkpoint_management
from tensorflow.python.training import checkpoint_management'''
import threading
import time
import numpy as np
# from threading import Thread
from PySide2.QtCore import QSettings, QTimer
from PySide2.QtGui import QPixmap
from PySide2.QtWidgets import QApplication, QMainWindow, QStatusBar, QMessageBox, QGraphicsScene

from ui.uiMain import Ui_MainWindow
# Comment out the original import
# from shatfDrive.openBCI_wifi import *
# Import the new adapter
from shatfDrive.openBCI_wifi_adapter import create_openbci_wifi_adapter
from AI.deep_learning import DeepLearning
from AI.getdata import getDATA
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
import matplotlib
import matplotlib.pyplot as plt
# from matplotlib import pyplot as plt
import scipy.io as sio
from keras.models import load_model  # Load the model
from collections import Counter

# Add the pyqtgraph import
import pyqtgraph as pg
from pyqtgraph.Qt import QtWidgets, QtCore
from brainflow.data_filter import DataFilter, FilterTypes, WindowOperations, DetrendOperations

from modbus_relay.relay_module import RelayController
import show_image.show_image
import random

global data_acquisition, type_list

matplotlib.use("Qt5Agg")  # Declare the use of QT5


# from collections import Counter

class MyFigureCanvas(FigureCanvas):
    """
    By inheriting FigureCanvas, this class is both a PyQt5 QWidget and a matplotlib FigureCanvas
    """

    def __init__(self, parent=None, width=6, height=4, xlim=(0, 2 * np.pi), ylim=(-1, 1), dpi=100):
        # Ensure the minimum size
        width = max(width, 4)  # Minimum 4 inches
        height = max(height, 3)  # Minimum 3 inches

        # Set matplotlib parameters
        plt.rcParams['font.family'] = 'FangSong'  # Set the font to FangSong
        plt.rcParams['font.size'] = 9  # Set the font size
        plt.rcParams['axes.unicode_minus'] = False  # Show the sign
        plt.rcParams['figure.autolayout'] = True  # Enable auto layout

        # Create the Figure
        self.fig = plt.figure(figsize=(width, height), dpi=dpi)

        # Save the axis ranges
        self.xlim = xlim
        self.ylim = ylim

        # Initialize the parent class
        FigureCanvas.__init__(self, self.fig)

        if parent:
            self.setParent(parent)

        # Set the Qt size policy
        self.setMinimumSize(200, 150)
        from PySide2.QtWidgets import QSizePolicy
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # Enable interactive features
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.setFocus()



class BCIWiFiGraph:
    def __init__(self, board_shim, widget):
        self.widget = widget
        pg.setConfigOption('background', 'w')
        pg.setConfigOption('foreground', 'k')

        self.board_id = board_shim.get_board_id()
        self.board_shim = board_shim
        self.exg_channels = board_shim.get_exg_channels(self.board_id)
        self.sampling_rate = board_shim.get_sampling_rate(self.board_id)
        self.update_speed_ms = 50
        self.window_size = 4
        self.num_points = self.window_size * self.sampling_rate

        # Initialize the channel_values array to store the current value of each channel
        self.channel_values = [0.0] * len(self.exg_channels)

        # Clear the existing layout and widgets inside the widget
        self._clear_widget()

        # Create a GraphicsLayoutWidget inside the widget
        self.win = pg.GraphicsLayoutWidget()
        self.win.setWindowTitle('BCI WiFi Graph')
        layout = QtWidgets.QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.win)
        self.widget.setLayout(layout)

        self._init_pens()
        self._init_timeseries()
        self._init_psd()
        self._init_band_plot()

        # Keep a reference to timer to prevent garbage collection
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.update)
        self.timer.start(self.update_speed_ms)

    def _clear_widget(self):
        """Clear the existing layout and widgets inside the widget"""
        if self.widget.layout() is not None:
            # Delete the existing layout and all its widgets
            old_layout = self.widget.layout()
            for i in reversed(range(old_layout.count())):
                widget = old_layout.itemAt(i).widget()
                if widget is not None:
                    widget.setParent(None)
            QtWidgets.QWidget().setLayout(old_layout)

    def _init_pens(self):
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

    def update(self):
        # Get the current EEG data from the device; the number of data points is self.num_points
        data = self.board_shim.get_current_board_data(self.num_points)

        # Added a check for empty data to prevent INVALID_ARGUMENTS_ERROR
        if data is None or data.shape[1] == 0:
            print("Warning: Got empty data; skipping this update")
            return self.channel_values, [0, 0, 0, 0, 0]

        # Initialize the array of average power for each frequency band
        avg_bands = [0, 0, 0, 0, 0]

        # Iterate over each EEG channel
        for count, channel in enumerate(self.exg_channels):
            # Check whether the channel data is empty
            if len(data[channel]) == 0:
                print(f"Warning: Channel {channel} Data is empty; skipping processing")
                continue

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

            # Update the time-series plot to show the current channel data
            self.curves[count].setData(data[channel].tolist())

            self.channel_values[count] = data[channel]
            # If the data is long enough for power spectral density analysis
            if data.shape[1] > self.psd_size:
                # Compute the Welch power spectral density
                psd_data = DataFilter.get_psd_welch(data[channel], self.psd_size, self.psd_size // 2,
                                                    self.sampling_rate,
                                                    WindowOperations.BLACKMAN_HARRIS.value)
                lim = min(70, len(psd_data[0]))

                # Update the power spectral density plot
                self.psd_curves[count].setData(psd_data[1][0:lim].tolist(), psd_data[0][0:lim].tolist())

                # Accumulate the power of each band
                avg_bands[0] = avg_bands[0] + DataFilter.get_band_power(psd_data, 2.0, 4.0)  # Deltawave (2-4Hz)
                avg_bands[1] = avg_bands[1] + DataFilter.get_band_power(psd_data, 4.0, 8.0)  # Thetawave (4-8Hz)
                avg_bands[2] = avg_bands[2] + DataFilter.get_band_power(psd_data, 8.0, 13.0)  # Alphawave (8-13Hz)
                avg_bands[3] = avg_bands[3] + DataFilter.get_band_power(psd_data, 13.0, 30.0)  # Betawave (13-30Hz)
                avg_bands[4] = avg_bands[4] + DataFilter.get_band_power(psd_data, 30.0, 50.0)  # Gammawave (30-50Hz)

        # Compute the average power of each band and update the band-power bar chart
        avg_bands = [int(x * 100 / len(self.exg_channels)) for x in avg_bands]
        self.band_bar.setOpts(height=avg_bands)

        return self.channel_values, avg_bands

    def stop(self):
        """Stop the timer"""
        if self.timer is not None:
            self.timer.stop()
            self.timer = None

    def close(self):
        """Close the GUI"""
        self.stop()
        if self.win is not None:
            self.win.close()
            self.win = None

class MainWindow(QMainWindow):
    """This class is the main program connecting the UI and the driver functions"""

    def __init__(self):
        """Initialize the UI and functions"""
        super(MainWindow, self).__init__()
        # Add a flag variable
        self.deep_learning_warning_shown = False  # Flag whether the deep learning warning has been shown
        self.data_v = []
        self.is_data_EA = True
        self.is_data_clear = False
        self.is_data_com_all = False
        self.is_tabWidget_1 = True
        self.is_tabWidget_2 = True
        self.lengOld = 0
        self.lengNew = 0
        self.ui = Ui_MainWindow()  # qtEncapsulation of the designed UI
        self.ui.setupUi(self)


        # Get the project root directory
        self.project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

        # Initialize the gv_visual_data display
        self.gv_visual_data_deepLearning = MyFigureCanvas(width=6, height=4, xlim=(0, 2 * np.pi),
                                                          ylim=(-1, 1))  # Instantiate a FigureCanvas for the small training window on the AI page
        self.visual_data_com = MyFigureCanvas(width=6, height=4, xlim=(0, 2 * np.pi),
                                              ylim=(-1, 1))  # Instantiate a FigureCanvas for real-time EEG acquisition display on the AI page
        self.visual_dataActualTime = MyFigureCanvas(width=11, height=6, xlim=(0, 2 * np.pi),
                                                    ylim=(-1, 1))  # Instantiate a FigureCanvas for real-time EEG acquisition display on the work page
        self.visual_rawdata_8EEG_power = MyFigureCanvas(width=11, height=3, xlim=(0, 2 * np.pi),
                                                        ylim=(-0.1, 1))  # Instantiate a FigureCanvas for real-time EEG power display on the manual page,the cell above
        self.visual_Signal_Attention_Meditation = MyFigureCanvas(width=11, height=3, xlim=(0, 2 * np.pi),
                                                                 ylim=(-0.1, 0.1))  # Instantiate a FigureCanvas for the real-time display on the manual page, the cell below

        # Call the plotting method first
        self.plot_rawdata_8EEG_power()
        self.plot_Signal_Attention_Meditation()
        self.plot_cos_auto_deepLearning()
        self.plot_cos_autoEA()
        self.plot_cos_workEA()

        self.generalInit()  # Update page data in real time
        comNUM = self.setting.value("COM/comNum")

        try:
            # Initialize EEG sensor communication
            self.openBCI_get = create_openbci_wifi_adapter(serial_port=comNUM)
        except Exception as exc:
            print(exc, 'EEG sensor communication failed')
            self.ui.lineEdit_EEG_Condition.setText('Connection failed')
            self.ui.lineEdit_EEG_Condition_3.setText('Connection failed')

        # Initialize the keyboard relay serial port
        self.relaycontroller = RelayController()
        comNUM_relay = self.setting.value("COM/comNum_relay")
        # Connect the device
        success, message = self.relaycontroller.connect(comNUM_relay, 38400)
        if not success:
            print(f"Connection failed: {message}")
            self.ui.lineEdit_EEG_Condition_2.setText('Connection failed')
        else:
            print(f"Connection successful: {message}")
            self.ui.lineEdit_EEG_Condition_2.setText('Connection successful')

        try:
            self.deepLearning = DeepLearning()  # Instantiate deep learning
            print("Deep learning module initialized successfully")
        except Exception as e:
            print(f"Deep learning module initialization failed: {e}")
            # Create an empty DeepLearning object
            self.deepLearning = None

        # Add training callback related attributes
        self.training_callback_set = False

        # Initialize data
        self.x_data = []
        self.y_data = []
        print('mainInitial')

        # Initialize the BCI WiFi graph display
        self.bci_wifi_graph = None

        # """Initialize slot connections for the window; connect buttons to functions"""
        self.widgetInit()

    def widgetInit(self):
        """Initialize slot connections for the window; connect buttons to functions"""
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)
        # login
        self.ui.pushButton_loginLogin.clicked.connect(self.onBtnLoginClicked)
        self.ui.tabWidget.setTabVisible(1, False)
        self.ui.tabWidget.setTabVisible(2, False)
        self.ui.tabWidget.setTabVisible(3, False)
        self.ui.tabWidget.setTabVisible(4, False)
        self.ui.tabWidget.setTabVisible(5, False)

        #This section wires up each page and button, i.e. which function runs when a button is clicked
        # Manual page
        self.ui.pushButton_manual_start.clicked.connect(self.on_eeg_start_brainflow)
        self.ui.pushButton_manual_stop.clicked.connect(self.on_eeg_stop_brainflow)
        self.ui.pushButton_manual_start_2.clicked.connect(self.on_bci_wifi_start)  # BCI WiFiStart
        self.ui.pushButton_manual_stop_2.clicked.connect(self.on_bci_wifi_stop)  # BCI WiFiStop

        # AIPage
        self.ui.pushButton_deep_model_run.clicked.connect(self.deep_thread_model)  # Training started
        self.ui.pushButton_deep_model_stop.clicked.connect(self.deep_models_stop)  # Training stopped
        self.ui.pushButton_auto_start.clicked.connect(self.on_ai_start)  # Start acquiring EEG
        self.ui.pushButton_auto_stop.clicked.connect(self.on_auto_stop)  # Stop acquiring EEG
        self.ui.pushButton_auto_saveCVS.clicked.connect(self.on_auto_saveCVS)  # Save csv
        self.ui.pushButton_auto_saveMAT.clicked.connect(self.on_auto_saveMAT)  # Save mat
        self.ui.pushButton_data_pretreatment.clicked.connect(self.on_data_pretreatment)  # Data preprocessing
        # Add the signal connection for comboBox_type
        self.ui.comboBox_type.currentIndexChanged.connect(self.on_combo_type_changed)

        # Initialize and display the default image
        self.on_combo_type_changed(self.ui.comboBox_type.currentIndex())

        # Work page
        self.ui.pushButton_workShow_prepare.clicked.connect(self.on_work_start)  # EEG signal acquisition preparation
        self.ui.pushButton_workShow_start.clicked.connect(self.on_thread_pre_s)  # Start online keyboard prediction
        self.ui.pushButton_workShow_stop.clicked.connect(self.on_word_stop)  # Stop online keyboard prediction

        # Settings page
        self.ui.pushButton_set_save.clicked.connect(self.on_set_save)
        self.ui.pushButton_key_esc.clicked.connect(self.relaycontroller.on_key_ESC)
        self.ui.pushButton_key_Q.clicked.connect(self.relaycontroller.on_key_Q)
        self.ui.pushButton_key_W.clicked.connect(self.relaycontroller.on_key_W)
        self.ui.pushButton_key_E.clicked.connect(self.relaycontroller.on_key_E)
        self.ui.pushButton_key_R.clicked.connect(self.relaycontroller.on_key_R)
        self.ui.pushButton_key_T.clicked.connect(self.relaycontroller.on_key_T)
        self.ui.pushButton_key_Y.clicked.connect(self.relaycontroller.on_key_Y)
        self.ui.pushButton_key_U.clicked.connect(self.relaycontroller.on_key_U)
        self.ui.pushButton_key_I.clicked.connect(self.relaycontroller.on_key_I)
        self.ui.pushButton_key_O.clicked.connect(self.relaycontroller.on_key_O)
        self.ui.pushButton_key_P.clicked.connect(self.relaycontroller.on_key_P)
        self.ui.pushButton_key_A.clicked.connect(self.relaycontroller.on_key_A)
        self.ui.pushButton_key_S.clicked.connect(self.relaycontroller.on_key_S)
        self.ui.pushButton_key_D.clicked.connect(self.relaycontroller.on_key_D)
        self.ui.pushButton_key_F.clicked.connect(self.relaycontroller.on_key_F)
        self.ui.pushButton_key_G.clicked.connect(self.relaycontroller.on_key_G)
        self.ui.pushButton_key_H.clicked.connect(self.relaycontroller.on_key_H)
        self.ui.pushButton_key_J.clicked.connect(self.relaycontroller.on_key_J)
        self.ui.pushButton_key_K.clicked.connect(self.relaycontroller.on_key_K)
        self.ui.pushButton_key_L.clicked.connect(self.relaycontroller.on_key_L)
        self.ui.pushButton_key_Z.clicked.connect(self.relaycontroller.on_key_Z)
        self.ui.pushButton_key_X.clicked.connect(self.relaycontroller.on_key_X)
        self.ui.pushButton_key_C.clicked.connect(self.relaycontroller.on_key_C)
        self.ui.pushButton_key_V.clicked.connect(self.relaycontroller.on_key_V)
        self.ui.pushButton_key_B.clicked.connect(self.relaycontroller.on_key_B)
        self.ui.pushButton_key_N.clicked.connect(self.relaycontroller.on_key_N)
        self.ui.pushButton_key_M.clicked.connect(self.relaycontroller.on_key_M)
        self.ui.pushButton_key_SPACE.clicked.connect(self.relaycontroller.on_key_SPACE)
        self.ui.pushButton_key_ENT.clicked.connect(self.relaycontroller.on_key_ENTER)
        self.ui.pushButton_key_DELETE.clicked.connect(self.relaycontroller.on_key_DELETE)

    def close_all_plots(self):
        """Close all matplotlib figures"""
        plt.close('all')
        self.statusBar.showMessage("All charts closed")

    def on_combo_type_changed(self, index):
        """Switch the displayed PNG image according to the comboBox_type selection"""
        # Build the image path
        image_path = os.path.join(self.project_root, "data", "keyboard.jpeg")

        # Check whether the image file exists
        if not os.path.exists(image_path):
            # Try other possible paths
            alt_paths = [
                os.path.join(os.path.dirname(__file__), "data", "keyboard.jpeg"),
                os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "keyboard.jpeg"),
                "keyboard.jpeg"
            ]

            for alt_path in alt_paths:
                if os.path.exists(alt_path):
                    image_path = alt_path
                    break

        if os.path.exists(image_path):
            pixmap = QPixmap(image_path)
            # Resize the image to fit the label
            pixmap = pixmap.scaled(self.ui.label_png.size(),
                                   QtCore.Qt.KeepAspectRatio,
                                   QtCore.Qt.SmoothTransformation)
            self.ui.label_png.setPixmap(pixmap)
        else:
            # If the image does not exist, show default text
            self.ui.label_png.setText(f"Keyboard layout image does not exist\nPlease put keyboard.jpeg into the data folder")
            print(f"Image does not exist: {image_path}")

    def on_set_save(self):
        """Save the settings from the settings page"""
        com = self.ui.lineEdit_comNum.text()
        self.setting.setValue("COM/comNum", com)
        com_2 = self.ui.lineEdit_comNum_2.text()
        self.setting.setValue("COM/comNum_relay", com_2)

        EA_trigger_MAX = self.ui.lineEdit_EA_trigger_MAX.text()
        self.setting.setValue("setParameter/EA_trigger_MAX", EA_trigger_MAX)
        forecast_accuracyMIN = self.ui.lineEdit_forecast_accuracyMIN.text()
        self.setting.setValue("setParameter/forecast_accuracyMIN", forecast_accuracyMIN)
        self.statusBar.showMessage('Settings saved successfully')

    def onBtnLoginClicked(self):
        """Login display tab"""
        print("onBtnLoginClicked")
        user = self.ui.lineEdit_loginUser.text()
        password = self.ui.lineEdit_loginPassword.text()
        auth = self.ui.comboBox_loginAuth.currentText()

        if user is None or password is None:
            QMessageBox.warning(self, "Hint", "Username or password cannot be empty")
            return
        #On successful login show the other pages; on failure exit without showing them
        self.ui.tabWidget.setTabVisible(1, True)
        self.ui.tabWidget.setTabVisible(2, True)
        self.ui.tabWidget.setTabVisible(3, True)
        self.ui.tabWidget.setTabVisible(4, True)
        self.ui.tabWidget.setTabVisible(5, True)

    def generalInit(self):
        """Always update the page real-time data at intervals"""
        dir_name = os.path.realpath('.\\shatfDrive\\setting.ini')
        self.setting = QSettings(dir_name, QSettings.IniFormat)
        # Update only once
        self.ui.lineEdit_comNum.setText(self.setting.value("COM/comNum"))
        self.ui.lineEdit_comNum_2.setText(self.setting.value("COM/comNum_relay"))
        self.ui.lineEdit_EA_trigger_MAX.setText(self.setting.value("setParameter/EA_trigger_MAX"))
        self.ui.lineEdit_forecast_accuracyMIN.setText(self.setting.value("setParameter/forecast_accuracyMIN"))

        self.statusTimer = QTimer()
        self.statusTimer.setInterval(200)
        self.statusTimer.start()
        self.statusTimer.timeout.connect(self.onStatusTimerTimeout)

    def onStatusTimerTimeout(self):
        """Update the UI real-time data feedback"""
        try:
            self.ui.lineEdit_EEG_Condition.setText('Connection successful' if self.openBCI_get.is_open else 'Connection failed')
            self.ui.lineEdit_EEG_Condition_3.setText('Connection successful' if self.openBCI_get.is_open else 'Connection failed')

            # Only update the accuracy display when deepLearning exists
            if hasattr(self, 'deepLearning') and self.deepLearning is not None:
                try:
                    # Safely get the prediction accuracy
                    if hasattr(self.deepLearning, 'preds_train'):
                        if len(self.deepLearning.preds_train) > 1:
                            preds_train = round(self.deepLearning.preds_train[1], 4)
                        else:
                            preds_train = 0.0
                    else:
                        preds_train = 0.0
                except:
                    preds_train = 0.0
                self.ui.label_precision.setText(str(preds_train))
            else:
                self.ui.label_precision.setText("0.0")

            # Note: plot_deep_show is no longer called here; training curve refresh is handled by monitor_training_progress

        except Exception as e:
            print(f"Error while updating the status: {e}")

    def deep_thread_model(self):
        """Start training in a separate thread"""
        print('=== Start deep learning training ===')

        # Reset all flags
        if hasattr(self, '_last_plot_update'):
            delattr(self, '_last_plot_update')

        if hasattr(self, '_last_epoch_count'):
            delattr(self, '_last_epoch_count')

        if hasattr(self, '_training_complete_shown'):
            delattr(self, '_training_complete_shown')

        if hasattr(self, 'force_refresh_plot'):
            delattr(self, 'force_refresh_plot')

        # Check whether deepLearning exists
        if not hasattr(self, 'deepLearning') or self.deepLearning is None:
            print("Error: Deep learning module not initialized")
            self.statusBar.showMessage("Deep learning module not initialized")
            return

        # Reset the warning flag
        self.deep_learning_warning_shown = False

        epochs_num = self.ui.spinBox_trainNum.value()
        print(f'Number of epochs: {epochs_num}')

        try:
            print("Starting data preprocessing...")
            success = self.deepLearning.preprocessor()
            if not success:
                print("Data preprocessing failed")
                self.statusBar.showMessage("Data preprocessing failed")
                return

            print("Data preprocessing succeeded, training started...")

            # Check whether training data exists
            if (self.deepLearning.X_train is None or
                    self.deepLearning.Y_train is None or
                    len(self.deepLearning.X_train) == 0):
                print("Error: Training data is empty")
                self.statusBar.showMessage("Training data is empty")
                return

            print(f"Training data shape: X_train={self.deepLearning.X_train.shape}, Y_train={self.deepLearning.Y_train.shape}")

            print("Starting model training...")
            self.deepLearning.thread_model(epochs_num)
            self.statusBar.showMessage("Deep learning training started")

            # Start training status monitoring
            self.start_training_monitor()

            # Call the progress monitor once immediately to show the initial state
            QTimer.singleShot(100, lambda: self.monitor_training_progress())

        except Exception as e:
            print(f"Deep learning training failed: {e}")
            import traceback
            traceback.print_exc()
            self.statusBar.showMessage(f"Training failed: {str(e)}")

    def on_training_complete(self, success=True, message=""):
        """Training completion callback"""
        print(f"Training completion callback: success={success}, message={message}")

        # Use the signal-slot mechanism to update the UI on the main thread
        from PySide2.QtCore import QMetaObject, Qt
        QMetaObject.invokeMethod(self, "_handle_training_complete",
                                 Qt.QueuedConnection,
                                 Qt.Q_ARG(bool, success),
                                 Qt.Q_ARG(str, message))

    def _handle_training_complete(self, success=True, message=""):
        """Handle training completion on the main thread"""
        print(f"Handle training completion: success={success}, message={message}")

        # Stop the training monitor timer
        if hasattr(self, 'training_monitor_timer'):
            self.training_monitor_timer.stop()
            print("Training monitor timer stopped")

        # Update the UI status
        if success:
            self.statusBar.showMessage(f"Training completed: {message}")
            # self.ui.label_training_status.setText("Training completed")
            print("Training completion status updated")
        else:
            self.statusBar.showMessage(f"Training failed: {message}")
            # self.ui.label_training_status.setText("Training failed")
            print("Training failure status updated")

        # Update the training curve display
        self.plot_deep_show()
        print("Training curves updated")

    def start_training_monitor(self):
        """Start the training status monitor timer"""
        if hasattr(self, 'training_monitor_timer'):
            self.training_monitor_timer.stop()

        self.training_monitor_timer = QTimer()
        self.training_monitor_timer.timeout.connect(self.monitor_training_progress)
        self.training_monitor_timer.start(500)  # Changed to 500 ms to refresh faster
        print("Training monitor timer started with a 500 ms interval")

    def check_and_update_training_plot(self):
        """Check and update the training curves"""
        if not hasattr(self, 'deepLearning') or self.deepLearning is None:
            return

        status = self.deepLearning.get_training_status()

        # Update only during training or when new data arrives
        if status['is_training']:
            # Check whether there is new epoch data
            if hasattr(self.deepLearning, 'history') and self.deepLearning.history:
                if hasattr(self.deepLearning.history, 'losses') and 'epoch' in self.deepLearning.history.losses:
                    current_epochs = len(self.deepLearning.history.losses['epoch'])

                    # Record the previous epoch count
                    if not hasattr(self, '_last_epoch_count'):
                        self._last_epoch_count = 0

                    # If there is a new epoch, update the curves
                    if current_epochs > self._last_epoch_count:
                        self.plot_deep_show()
                        self._last_epoch_count = current_epochs
                        print(f"New epoch detected: {current_epochs}")
        elif status['training_complete']:
            # Update once when training completes
            self.plot_deep_show()

    def monitor_training_progress(self):
        """Monitor training progress"""
        if not hasattr(self, 'deepLearning') or self.deepLearning is None:
            if hasattr(self, 'training_monitor_timer'):
                self.training_monitor_timer.stop()
            return

        status = self.deepLearning.get_training_status()

        if status['is_training']:
            # Training in progress - update the training curves (no debug output)
            self.plot_deep_show(debug=False)  # Set to False to disable debug output

            # Update the status bar message
            progress_text = "Training in progress..."
            if hasattr(self.deepLearning, 'history') and self.deepLearning.history:
                if hasattr(self.deepLearning.history, 'losses') and 'epoch' in self.deepLearning.history.losses:
                    epochs = len(self.deepLearning.history.losses['epoch'])
                    if epochs > 0:
                        progress_text = f"Training in progress... epoch{epochs}round"

            self.statusBar.showMessage(progress_text)

        elif status['training_complete']:
            # Training finished - stop the monitor timer
            self.statusBar.showMessage("Training completed")
            if hasattr(self, 'training_monitor_timer'):
                self.training_monitor_timer.stop()

            # Update the training curves (debug info printed only once)
            self.plot_deep_show(debug=True)  # Print debug info once when training completes

        elif status['is_stop']:
            # Training was stopped
            self.statusBar.showMessage("Training stopped")
            if hasattr(self, 'training_monitor_timer'):
                self.training_monitor_timer.stop()
        else:
            # Training not started
            self.statusBar.showMessage("Training not started")
            if hasattr(self, 'training_monitor_timer'):
                self.training_monitor_timer.stop()

    def deep_models_stop(self):
        """Stop the threaded training"""
        print('deep_models_stop - Stop training')

        # Stop the training status monitor timer
        if hasattr(self, 'training_monitor_timer'):
            self.training_monitor_timer.stop()
            print("Training monitor timer stopped")

        # Check whether deepLearning exists
        if hasattr(self, 'deepLearning') and self.deepLearning is not None:
            try:
                # Call the model's stop method
                self.deepLearning.models_stop()
                print("The deep learning model's stop method has been called")

                # Update the status display
                self.statusBar.showMessage("Training stopped")
                # self.ui.label_training_status.setText("Training stopped")

                # Update the training curve display
                self.plot_deep_show()

            except Exception as e:
                print(f"Error while stopping training: {e}")
                self.statusBar.showMessage(f"Error while stopping training: {str(e)}")
        else:
            print("Warning: Deep learning module not initialized; cannot stop")
            self.statusBar.showMessage("Deep learning module not initialized")

    def check_training_status(self):
        """Check the training status and display related information"""
        if not hasattr(self, 'deepLearning') or self.deepLearning is None:
            return

        status = self.deepLearning.get_training_status()
        print(f"Training status: {status}")

        # Show the training status in the status bar
        if status['is_training']:
            self.statusBar.showMessage("Training in progress...")
        elif status['training_complete']:
            self.statusBar.showMessage("Training completed")
        else:
            self.statusBar.showMessage("Training not started")

    def plot_deep_show(self, debug=False):
        """Show the curves in the training window"""
        try:
            # Only in debug=Trueprint debug info only in debug mode
            if debug:
                print("=== Start plotting the training curves ===")

            # Check whether the deepLearning attribute exists
            if not hasattr(self, 'deepLearning') or self.deepLearning is None:
                if not self.deep_learning_warning_shown:
                    self.deep_learning_warning_shown = True
                    self.statusBar.showMessage("Deep learning module not initialized")
                self._show_default_deep_learning_graph()
                return

            # Check whether the graph is initialized
            if not hasattr(self, 'data_content_axes') or self.data_content_axes is None:
                if debug:
                    print("The deep learning plot is not initialized yet")
                self._show_default_deep_learning_graph()
                return

            # Get the training status
            status = self.deepLearning.get_training_status()

            if debug:
                print(f"Training status: {status}")

            # If there is no training history, show the initial state
            if not status['has_history'] and not status['has_training_history'] and not status['is_training']:
                self._show_initial_state()
                return

            # Get deep learning training data
            if debug:
                print("Fetching training history data...")

            deep_list = []
            try:
                # Get the training history
                if status['has_training_history'] or status['has_history']:
                    deep_list = self.deepLearning.models_list_re()
                    if debug:
                        print(f"Got the training history data: {len(deep_list)} elements")

                        # Print detailed data info only in debug mode
                        if len(deep_list) >= 6:
                            for i, item in enumerate(deep_list[:3]):  # Print only the first 3 elements
                                if isinstance(item, (list, np.ndarray)):
                                    print(f"  elements {i}: List type, length = {len(item)}")
                                else:
                                    print(f"  elements {i}: {type(item)}, Value = {item}")
            except Exception as e:
                if debug:
                    print(f"Failed to get the training history: {e}")

            # If there is no data or the format is invalid, show the default plot
            if (not deep_list or len(deep_list) < 6 or
                    not isinstance(deep_list[1], (list, np.ndarray)) or
                    len(deep_list[1]) == 0):

                # Check whether partial data is available
                if deep_list and len(deep_list) >= 6:
                    # Try to plot the partially available data
                    self._try_plot_partial_data(deep_list)
                else:
                    self._show_default_deep_learning_graph()
                return

            # Unpack data
            try:
                loss_type, iters, accuracy, losses, val_acc, val_loss = deep_list

                if debug:
                    print(f"Data statistics:")
                    print(f"  loss_type: {loss_type}")
                    print(f"  iters: {len(iters)}")
                    print(f"  accuracy: {len(accuracy)}")
                    print(f"  losses: {len(losses)}")
                    print(f"  val_acc: {len(val_acc)}")
                    print(f"  val_loss: {len(val_loss)}")

                # Ensure the data is a list
                if not isinstance(iters, (list, np.ndarray)):
                    iters = list(range(1, 11))
                if not isinstance(accuracy, (list, np.ndarray)):
                    accuracy = []
                if not isinstance(losses, (list, np.ndarray)):
                    losses = []
                if not isinstance(val_acc, (list, np.ndarray)):
                    val_acc = []
                if not isinstance(val_loss, (list, np.ndarray)):
                    val_loss = []

                # Clear the previous chart
                self.data_content_axes.clear()

                # Plot the training curves
                labels_added = False

                if len(iters) > 0 and len(accuracy) > 0 and len(accuracy) == len(iters):
                    # Filter out None values
                    valid_accuracy = [x if x is not None else 0 for x in accuracy]
                    self.data_content_axes.plot(iters, valid_accuracy, 'r-', label='Training accuracy', linewidth=1.5)
                    labels_added = True
                    if debug:
                        print(f"Plot the training accuracy: {len(valid_accuracy)} points")

                if len(iters) > 0 and len(losses) > 0 and len(losses) == len(iters):
                    self.data_content_axes.plot(iters, losses, 'g-', label='Training loss', linewidth=1.5)
                    labels_added = True
                    if debug:
                        print(f"Plot the training loss: {len(losses)} points")

                if len(iters) > 0 and len(val_acc) > 0 and len(val_acc) == len(iters):
                    # Filter out None values
                    valid_val_acc = [x if x is not None else 0 for x in val_acc]
                    self.data_content_axes.plot(iters, valid_val_acc, 'b-', label='Validation accuracy', linewidth=1.5)
                    labels_added = True
                    if debug:
                        print(f"Plot the validation accuracy: {len(valid_val_acc)} points")

                if len(iters) > 0 and len(val_loss) > 0 and len(val_loss) == len(iters):
                    self.data_content_axes.plot(iters, val_loss, 'k-', label='Validation loss', linewidth=1.5)
                    labels_added = True
                    if debug:
                        print(f"Plot the validation loss: {len(val_loss)} points")

                # Add a legend only when there are labels
                if labels_added:
                    self.data_content_axes.legend(loc='upper right')
                    if debug:
                        print("Legend added")
                else:
                    # If there is no data, show a hint message
                    self.data_content_axes.text(0.5, 0.5, 'No training data yet\nPlease start training first',
                                                horizontalalignment='center',
                                                verticalalignment='center',
                                                transform=self.data_content_axes.transAxes,
                                                fontsize=12,
                                                color='red')

                # Set the legend, axis labels, etc.
                self.data_content_axes.set_xlabel('Iterations', fontsize=9)
                self.data_content_axes.set_ylabel('Accuracy/Loss', fontsize=9)
                self.data_content_axes.set_title('Deep learning training curves', fontsize=11)
                self.data_content_axes.grid(True, alpha=0.3, linestyle='--')

                # Set the axis ranges
                if len(iters) > 0:
                    max_iter = max(iters)
                    if max_iter > 0:
                        self.data_content_axes.set_xlim(0, max_iter * 1.1)
                        if debug:
                            print(f"Set the X axis range: 0-{max_iter * 1.1}")

                # Refresh the canvas
                self.gv_visual_data_deepLearning.draw()
                if debug:
                    print("Canvas refreshed")

            except Exception as e:
                if debug:
                    print(f"Error while unpacking and plotting training data: {e}")
                self._show_default_deep_learning_graph()

        except Exception as e:
            if debug:
                print(f"plot_deep_show The method failed as a whole: {e}")
            self._show_default_deep_learning_graph()

    def _show_initial_state(self):
        """Show the initial state"""
        try:
            self.data_content_axes.clear()

            # Show welcome/guidance text
            self.data_content_axes.text(0.5, 0.5,
                                        'Deep learning training curves\n\n'
                                        'Please perform the following steps first:\n'
                                        '1. Click the "Data Preprocessing" button\n'
                                        '2. Set the number of training epochs\n'
                                        '3. Click the "Start Training" button',
                                        horizontalalignment='center',
                                        verticalalignment='center',
                                        transform=self.data_content_axes.transAxes,
                                        fontsize=10,
                                        color='blue')

            self.data_content_axes.set_xlabel('Iterations', fontsize=9)
            self.data_content_axes.set_ylabel('Accuracy/Loss', fontsize=9)
            self.data_content_axes.set_title('Deep learning training curves', fontsize=11)
            self.data_content_axes.grid(True, alpha=0.3, linestyle='--')
            self.data_content_axes.set_xlim(0, 10)
            self.data_content_axes.set_ylim(0, 1)

            self.gv_visual_data_deepLearning.draw()

        except Exception as e:
            print(f"Failed to show the initial state: {e}")
            self._show_default_deep_learning_graph()

    def _try_plot_partial_data(self, deep_list):
        """Try to plot the partially available data"""
        try:
            if len(deep_list) < 6:
                return

            self.data_content_axes.clear()

            # Try to get valid data
            iters = []
            if isinstance(deep_list[1], (list, np.ndarray)) and len(deep_list[1]) > 0:
                iters = deep_list[1]
            elif isinstance(deep_list[2], (list, np.ndarray)) and len(deep_list[2]) > 0:
                iters = list(range(1, len(deep_list[2]) + 1))
            elif isinstance(deep_list[3], (list, np.ndarray)) and len(deep_list[3]) > 0:
                iters = list(range(1, len(deep_list[3]) + 1))

            if len(iters) > 0:
                # Try to plot each data series
                if isinstance(deep_list[2], (list, np.ndarray)) and len(deep_list[2]) == len(iters):
                    self.data_content_axes.plot(iters, deep_list[2], 'r-', label='Training accuracy', linewidth=1.5)

                if isinstance(deep_list[3], (list, np.ndarray)) and len(deep_list[3]) == len(iters):
                    self.data_content_axes.plot(iters, deep_list[3], 'g-', label='Training loss', linewidth=1.5)

                if isinstance(deep_list[4], (list, np.ndarray)) and len(deep_list[4]) == len(iters):
                    self.data_content_axes.plot(iters, deep_list[4], 'b-', label='Validation accuracy', linewidth=1.5)

                if isinstance(deep_list[5], (list, np.ndarray)) and len(deep_list[5]) == len(iters):
                    self.data_content_axes.plot(iters, deep_list[5], 'k-', label='Validation loss', linewidth=1.5)

                # Add legend and labels
                if self.data_content_axes.get_legend_handles_labels()[1]:
                    self.data_content_axes.legend(loc='upper right')

                self.data_content_axes.set_xlabel('Iterations', fontsize=9)
                self.data_content_axes.set_ylabel('Accuracy/Loss', fontsize=9)
                self.data_content_axes.set_title('Deep learning training curves', fontsize=11)
                self.data_content_axes.grid(True, alpha=0.3, linestyle='--')

                self.gv_visual_data_deepLearning.draw()
                print("Partial data plotted successfully")
            else:
                self._show_default_deep_learning_graph()

        except Exception as e:
            print(f"Failed to plot partial data: {e}")
            self._show_default_deep_learning_graph()

    def _show_default_deep_learning_graph(self):
        """Show the default deep learning training plot"""
        try:
            if not hasattr(self, 'data_content_axes') or self.data_content_axes is None:
                return

            x = np.arange(0, 2 * np.pi, np.pi / 100)
            y = np.cos(x)
            self.data_content_axes.clear()
            self.data_content_axes.plot(x, y, 'b-', linewidth=1.5, alpha=0.5, label='Default curve')
            self.data_content_axes.set_title('Deep learning training curves', fontsize=11)
            self.data_content_axes.set_xlabel('Iterations', fontsize=9)
            self.data_content_axes.set_ylabel('Accuracy/Loss', fontsize=9)
            self.data_content_axes.grid(True, alpha=0.3, linestyle='--')
            # Add a legend only when there are labels
            if self.data_content_axes.get_legend_handles_labels()[1]:
                self.data_content_axes.legend(loc='upper right')
            self.gv_visual_data_deepLearning.draw()
        except Exception as e:
            print(f"Failed to show the default plot: {e}")

    def plot_cos_auto_deepLearning(self):
        """cos1Sample plot shown in the training window"""
        try:
            x = np.arange(0, 2 * np.pi, np.pi / 100)
            y = np.cos(x)

            self.data_content_axes = self.gv_visual_data_deepLearning.fig.add_subplot(111)

            # Set the boundary lines
            self.data_content_axes.spines['top'].set_visible(False)
            self.data_content_axes.spines['right'].set_visible(False)
            self.data_content_axes.spines['left'].set_visible(True)
            self.data_content_axes.spines['bottom'].set_visible(True)

            # Set the axis ranges
            self.data_content_axes.set_xlim(0, 2 * np.pi)
            self.data_content_axes.set_ylim(-1.2, 1.2)

            # Add the label parameter when plotting data
            self.data_content_axes.plot(x, y, 'b-', linewidth=1.5, label='Training curves')
            self.data_content_axes.set_title('Deep learning training curves', fontsize=11)
            self.data_content_axes.set_xlabel('Iterations', fontsize=9)
            self.data_content_axes.set_ylabel('Accuracy/Loss', fontsize=9)
            self.data_content_axes.grid(True, alpha=0.3, linestyle='--')

            # Add a legend only when there are labels
            if self.data_content_axes.get_legend_handles_labels()[1]:
                self.data_content_axes.legend(loc='upper right')

            # Compact layout
            self.gv_visual_data_deepLearning.fig.tight_layout()

            # Create and set up the scene
            self.graphic_scene = QGraphicsScene()
            self.graphic_scene.addWidget(self.gv_visual_data_deepLearning)
            self.ui.graphicsView_auto_deepLearning.setScene(self.graphic_scene)
            self.ui.graphicsView_auto_deepLearning.show()

        except Exception as e:
            print(f"Failed to initialize the deep learning plot: {e}")

    def plot_cos_autoEA(self):
        """cos3Sample plot shown in the real-time EEG acquisition window on the AI page"""
        try:
            x = np.arange(0, 2 * np.pi, np.pi / 100)
            y = np.cos(x)

            self.data_content_com = self.visual_data_com.fig.add_subplot(111)

            # Set the boundary lines
            self.data_content_com.spines['top'].set_visible(False)
            self.data_content_com.spines['right'].set_visible(False)
            self.data_content_com.spines['left'].set_visible(True)
            self.data_content_com.spines['bottom'].set_visible(True)

            # Set the axis ranges
            self.data_content_com.set_xlim(0, 2 * np.pi)
            self.data_content_com.set_ylim(-1.2, 1.2)

            # Add the label parameter when plotting data
            self.data_content_com.plot(x, y, 'r-', linewidth=1.5, label='EEG signal')
            self.data_content_com.set_title('EEG signal 1', fontsize=11)
            self.data_content_com.set_xlabel('Time', fontsize=9)
            self.data_content_com.set_ylabel('Amplitude', fontsize=9)
            self.data_content_com.grid(True, alpha=0.3, linestyle='--')

            # Add a legend only when there are labels
            if self.data_content_com.get_legend_handles_labels()[1]:
                self.data_content_com.legend(loc='upper right')

            # Compact layout
            self.visual_data_com.fig.tight_layout()

            # Create and set up the scene
            self.graphic_scene_auto = QGraphicsScene()
            self.graphic_scene_auto.addWidget(self.visual_data_com)
            self.ui.graphicsView_auto_dataCollection.setScene(self.graphic_scene_auto)
            self.ui.graphicsView_auto_dataCollection.show()

        except Exception as e:
            print(f"Failed to initialize the AI page EEG plot: {e}")

    def plot_cos_workEA(self):
        """cos4Sample plot shown in the real-time EEG acquisition window on the work page"""
        try:
            x = np.arange(0, 2 * np.pi, np.pi / 100)
            y = np.cos(x)

            self.data_content_ActualTime = self.visual_dataActualTime.fig.add_subplot(111)

            # Set the boundary lines
            self.data_content_ActualTime.spines['top'].set_visible(False)
            self.data_content_ActualTime.spines['right'].set_visible(False)
            self.data_content_ActualTime.spines['left'].set_visible(True)
            self.data_content_ActualTime.spines['bottom'].set_visible(True)

            # Set the axis ranges
            self.data_content_ActualTime.set_xlim(0, 2 * np.pi)
            self.data_content_ActualTime.set_ylim(-1.2, 1.2)

            # Plot data
            self.data_content_ActualTime.plot(x, y, 'g-', linewidth=1.5)
            self.data_content_ActualTime.set_title('EEG signal 2', fontsize=11)
            self.data_content_ActualTime.set_xlabel('Time', fontsize=9)
            self.data_content_ActualTime.set_ylabel('Amplitude', fontsize=9)
            self.data_content_ActualTime.grid(True, alpha=0.3, linestyle='--')

            # Compact layout
            self.visual_dataActualTime.fig.tight_layout()

            # Create and set up the scene
            self.graphic_dataActualTime = QGraphicsScene()
            self.graphic_dataActualTime.addWidget(self.visual_dataActualTime)
            self.ui.graphicsView_work_actualTime.setScene(self.graphic_dataActualTime)
            self.ui.graphicsView_work_actualTime.show()

        except Exception as e:
            print(f"Failed to initialize the work page EEG plot: {e}")

    def plot_rawdata_8EEG_power(self):
        """EEG power plot on the manual page"""
        try:
            x = np.arange(0, 2 * np.pi, np.pi / 100)
            y = np.cos(x)

            self.rawdata_8EEG_power = self.visual_rawdata_8EEG_power.fig.add_subplot(111)

            # Set the boundary lines
            self.rawdata_8EEG_power.spines['top'].set_visible(False)
            self.rawdata_8EEG_power.spines['right'].set_visible(False)
            self.rawdata_8EEG_power.spines['left'].set_visible(True)
            self.rawdata_8EEG_power.spines['bottom'].set_visible(True)

            # Set the axis ranges
            self.rawdata_8EEG_power.set_xlim(0, 2 * np.pi)
            self.rawdata_8EEG_power.set_ylim(-0.2, 1.2)

            # Plot data
            self.rawdata_8EEG_power.plot(x, y, 'b-', linewidth=1.5)
            self.rawdata_8EEG_power.set_title('8Channel EEG power', fontsize=11)
            self.rawdata_8EEG_power.set_xlabel('Time', fontsize=9)
            self.rawdata_8EEG_power.set_ylabel('Power', fontsize=9)
            self.rawdata_8EEG_power.grid(True, alpha=0.3, linestyle='--')

            # Compact layout
            self.visual_rawdata_8EEG_power.fig.tight_layout()

            # Create and set up the scene
            self.graphic_rawdata_8EEG_power = QGraphicsScene()
            self.graphic_rawdata_8EEG_power.addWidget(self.visual_rawdata_8EEG_power)
            self.ui.graphicsView_rawdata_8EEG_power.setScene(self.graphic_rawdata_8EEG_power)

        except Exception as e:
            print(f"Failed to initialize the 8-channel EEG plot: {e}")

    def plot_Signal_Attention_Meditation(self):
        """Attention and meditation plot on the manual page"""
        try:
            x = np.arange(0, 2 * np.pi, np.pi / 100)
            y = np.cos(x)

            self.Signal_Attention_Meditation = self.visual_Signal_Attention_Meditation.fig.add_subplot(111)

            # Set the boundary lines
            self.Signal_Attention_Meditation.spines['top'].set_visible(False)
            self.Signal_Attention_Meditation.spines['right'].set_visible(False)
            self.Signal_Attention_Meditation.spines['left'].set_visible(True)
            self.Signal_Attention_Meditation.spines['bottom'].set_visible(True)

            # Set the axis ranges
            self.Signal_Attention_Meditation.set_xlim(0, 2 * np.pi)
            self.Signal_Attention_Meditation.set_ylim(-0.2, 0.2)

            # Plot data
            self.Signal_Attention_Meditation.plot(x, y * 0.1, 'r-', linewidth=1.5)
            self.Signal_Attention_Meditation.set_title('Attention/meditation signal', fontsize=11)
            self.Signal_Attention_Meditation.set_xlabel('Time', fontsize=9)
            self.Signal_Attention_Meditation.set_ylabel('Signal strength', fontsize=9)
            self.Signal_Attention_Meditation.grid(True, alpha=0.3, linestyle='--')

            # Compact layout
            self.visual_Signal_Attention_Meditation.fig.tight_layout()

            # Create and set up the scene
            self.graphic_Signal_Attention_Meditation = QGraphicsScene()
            self.graphic_Signal_Attention_Meditation.addWidget(self.visual_Signal_Attention_Meditation)
            self.ui.graphicsView_Signal_Attention_Meditation.setScene(self.graphic_Signal_Attention_Meditation)

        except Exception as e:
            print(f"Failed to initialize the attention/meditation plot: {e}")

    def on_eeg_start_brainflow(self):
        """Start the timer to acquire OpenBCI EEG data"""
        print('Startup time,on_eeg_start_brainflow')
        # Check whether the data stream is already running
        if hasattr(self.openBCI_get, 'is_streaming') and self.openBCI_get.is_streaming():
            print("EEG curve display started; data stream is already running")
            self.statusBar.showMessage('EEG curve display started; data stream is already running')
            # return

        # Start acquisition data processing in a separate thread
        # self.openBCI_get.reset_board()
        if self.openBCI_get.is_openBCI_all:
            self.openBCI_get.graph.num_points = 60 * self.openBCI_get.graph.sampling_rate
        else:
            self.openBCI_get.graph.num_points = 4 * self.openBCI_get.graph.sampling_rate

        run_thread_eegBF = threading.Thread(target=self.openBCI_get.start_stream)
        run_thread_eegBF.start()
        self.openBCI_get.openbci_allData = []
        self.statTimer_eeg_bf = QTimer()
        self.statTimer_eeg_bf.setInterval(50)
        self.statTimer_eeg_bf.start()
        self.statTimer_eeg_bf.timeout.connect(self.timerEvent)
        print('EEG curve display startup complete')

    def on_eeg_stop_brainflow(self):
        """Stop the timer; stop acquiring BrainFlow EEG data"""
        print('Stop the timer, on_eeg_stop_brainflow')
        try:
            self.statTimer_eeg_bf.stop()
            # self.openBCI_get.stop_stream()
            # Check whether the data stream is running before trying to stop it
            if self.openBCI_get.is_streaming():
                self.openBCI_get.stop_stream()
        except Exception as exc:
            print(exc, 'on_eeg_stop_brainflow')
        self.statusBar.showMessage(f'Stop acquiring data')

    def timerEvent(self):
        """Acquires OpenBCI channel EEG signals and displays them in the manual page window in real time"""
        """Update EEG acquisition data in real time"""
        # Get the processed data
        try:
            channel_values, avg_bands = self.openBCI_get.get_data()
            if not channel_values or len(channel_values) == 0:
                return

            openBCI_array = channel_values
        except Exception as exc:
            print(exc, 'timerEvent_eeg_bf Data error')
            self.statusBar.showMessage(f'Data error; execution failed')
            return False

        # Generate a new data point
        try:
            if len(openBCI_array) == 8:
                y_data_1 = openBCI_array[0]
                y_data_2 = openBCI_array[1]
                y_data_3 = openBCI_array[2]
                y_data_4 = openBCI_array[3]
                y_data_5 = openBCI_array[4]
                y_data_6 = openBCI_array[5]
                y_data_7 = openBCI_array[6]
                y_data_8 = openBCI_array[7]

                y_data_9 = openBCI_array[0]
                y_data_10 = openBCI_array[1]
                y_data_11 = openBCI_array[2]
                y_data_12 = openBCI_array[3]
                y_data_13 = openBCI_array[4]
                y_data_14 = openBCI_array[5]
                y_data_15 = openBCI_array[6]
                y_data_16 = openBCI_array[7]
            elif len(openBCI_array) == 16:
                y_data_1 = openBCI_array[0]
                y_data_2 = openBCI_array[1]
                y_data_3 = openBCI_array[2]
                y_data_4 = openBCI_array[3]
                y_data_5 = openBCI_array[4]
                y_data_6 = openBCI_array[5]
                y_data_7 = openBCI_array[6]
                y_data_8 = openBCI_array[7]

                y_data_9 = openBCI_array[8]
                y_data_10 = openBCI_array[9]
                y_data_11 = openBCI_array[10]
                y_data_12 = openBCI_array[11]
                y_data_13 = openBCI_array[12]
                y_data_14 = openBCI_array[13]
                y_data_15 = openBCI_array[14]
                y_data_16 = openBCI_array[15]
            else:
                # Not enough data; return
                return
            # print('EEG', len(y_data_1), len(y_data_2), len(y_data_3), len(y_data_4), len(y_data_5), len(y_data_6))
        except Exception as exc:
            print(exc, 'timerEvent_eeg_bf Data error')
            self.statusBar.showMessage(f'Data error; execution failed')
            return False

        # Keep only the last 100 data points
        if len(y_data_1) > 2000:
            self.x_data = self.x_data[-2000:]
            y_data_1 = y_data_1[-4000:]
            y_data_2 = y_data_2[-4000:]
            y_data_3 = y_data_3[-4000:]
            y_data_4 = y_data_4[-4000:]
            y_data_5 = y_data_5[-4000:]
            y_data_6 = y_data_6[-4000:]
            y_data_7 = y_data_7[-4000:]
            y_data_8 = y_data_8[-4000:]

            y_data_9 = y_data_9[-4000:]
            y_data_10 = y_data_10[-4000:]
            y_data_11 = y_data_11[-4000:]
            y_data_12 = y_data_12[-4000:]
            y_data_13 = y_data_13[-4000:]
            y_data_14 = y_data_14[-4000:]
            y_data_15 = y_data_15[-4000:]
            y_data_16 = y_data_16[-4000:]
        else:
            if len(self.x_data) > 0 and len(self.x_data) > len(y_data_1):
                y_data_1 = y_data_1[-len(self.x_data):] if len(y_data_1) >= len(self.x_data) else y_data_1
                y_data_2 = y_data_2[-len(self.x_data):] if len(y_data_2) >= len(self.x_data) else y_data_2
                y_data_3 = y_data_3[-len(self.x_data):] if len(y_data_3) >= len(self.x_data) else y_data_3
                y_data_4 = y_data_4[-len(self.x_data):] if len(y_data_4) >= len(self.x_data) else y_data_4
                y_data_5 = y_data_5[-len(self.x_data):] if len(y_data_5) >= len(self.x_data) else y_data_5
                y_data_6 = y_data_6[-len(self.x_data):] if len(y_data_6) >= len(self.x_data) else y_data_6
                y_data_7 = y_data_7[-len(self.x_data):] if len(y_data_7) >= len(self.x_data) else y_data_7
                y_data_8 = y_data_8[-len(self.x_data):] if len(y_data_8) >= len(self.x_data) else y_data_8

                y_data_9 = y_data_9[-len(self.x_data):] if len(y_data_9) >= len(self.x_data) else y_data_9
                y_data_10 = y_data_10[-len(self.x_data):] if len(y_data_10) >= len(self.x_data) else y_data_10
                y_data_11 = y_data_11[-len(self.x_data):] if len(y_data_11) >= len(self.x_data) else y_data_11
                y_data_12 = y_data_12[-len(self.x_data):] if len(y_data_12) >= len(self.x_data) else y_data_12
                y_data_13 = y_data_13[-len(self.x_data):] if len(y_data_13) >= len(self.x_data) else y_data_13
                y_data_14 = y_data_14[-len(self.x_data):] if len(y_data_14) >= len(self.x_data) else y_data_14
                y_data_15 = y_data_15[-len(self.x_data):] if len(y_data_15) >= len(self.x_data) else y_data_15
                y_data_16 = y_data_16[-len(self.x_data):] if len(y_data_16) >= len(self.x_data) else y_data_16

        # Clear the previous chart
        self.rawdata_8EEG_power.clear()
        # print(len(self.x_data))
        # print(len(self.x_data), len(y_data_1), len(y_data_2), len(y_data_3), len(y_data_4), len(y_data_5), len(y_data_6), y_data_1)
        # Plot a new chart
        self.rawdata_8EEG_power.plot(list(range(0, len(y_data_1))), y_data_1, color='b', label='Channel 1',
                                     linewidth=0.3)
        self.rawdata_8EEG_power.plot(list(range(0, len(y_data_2))), y_data_2, color='r', label='Channel 2',
                                     linewidth=0.3)
        self.rawdata_8EEG_power.plot(list(range(0, len(y_data_3))), y_data_3, color='k', label='Channel 3',
                                     linewidth=0.3)
        self.rawdata_8EEG_power.plot(list(range(0, len(y_data_4))), y_data_4, color='g', label='Channel 4',
                                     linewidth=0.3)
        self.rawdata_8EEG_power.plot(list(range(0, len(y_data_5))), y_data_5, color='b', label='Channel 5',
                                     linewidth=0.3)
        self.rawdata_8EEG_power.plot(list(range(0, len(y_data_6))), y_data_6, color='r', label='Channel 6',
                                     linewidth=0.3)
        self.rawdata_8EEG_power.plot(list(range(0, len(y_data_7))), y_data_7, color='y', label='Channel 7',
                                     linewidth=0.3)
        self.rawdata_8EEG_power.plot(list(range(0, len(y_data_8))), y_data_8, color='c', label='Channel 8',
                                     linewidth=0.3)

        self.rawdata_8EEG_power.set_title('1-8_channle')
        # Adjust the chart display range
        self.rawdata_8EEG_power.relim()
        self.rawdata_8EEG_power.autoscale_view()
        # Update the canvas
        self.visual_rawdata_8EEG_power.draw()

        # Manual page displays EEG signals
        # Clear the previous chart
        self.Signal_Attention_Meditation.clear()

        # Plot a new chart
        self.Signal_Attention_Meditation.plot(list(range(0, len(y_data_9))), y_data_9, color='b', label='Channel 9',
                                              linewidth=0.3)
        self.Signal_Attention_Meditation.plot(list(range(0, len(y_data_10))), y_data_10, color='r', label='Channel 10',
                                              linewidth=0.3)
        self.Signal_Attention_Meditation.plot(list(range(0, len(y_data_11))), y_data_11, color='k', label='Channel 11',
                                              linewidth=0.3)
        self.Signal_Attention_Meditation.plot(list(range(0, len(y_data_12))), y_data_12, color='g', label='Channel 12',
                                              linewidth=0.5)
        self.Signal_Attention_Meditation.plot(list(range(0, len(y_data_13))), y_data_13, color='b', label='Channel 13',
                                              linewidth=0.5)
        self.Signal_Attention_Meditation.plot(list(range(0, len(y_data_14))), y_data_14, color='r', label='Channel 14',
                                              linewidth=0.5)
        self.Signal_Attention_Meditation.plot(list(range(0, len(y_data_15))), y_data_15, color='y', label='Channel 15',
                                              linewidth=0.5)
        self.Signal_Attention_Meditation.plot(list(range(0, len(y_data_16))), y_data_16, color='c', label='Channel 16',
                                              linewidth=0.5)
        self.Signal_Attention_Meditation.set_title('9-16_channle')
        # Adjust the chart display range
        self.Signal_Attention_Meditation.relim()
        self.Signal_Attention_Meditation.autoscale_view()
        # Update the canvas
        self.visual_Signal_Attention_Meditation.draw()

        # Clear the previous plot, AI page
        self.data_content_com.clear()

        # Plot a new chart
        self.data_content_com.plot(list(range(0, len(y_data_1))), y_data_1, color='b', label='Channel 1', linewidth=0.3)
        self.data_content_com.plot(list(range(0, len(y_data_2))), y_data_2, color='r', label='Channel 2', linewidth=0.3)
        self.data_content_com.plot(list(range(0, len(y_data_3))), y_data_3, color='k', label='Channel 3', linewidth=0.3)
        self.data_content_com.plot(list(range(0, len(y_data_4))), y_data_4, color='g', label='Channel 4', linewidth=0.3)
        self.data_content_com.plot(list(range(0, len(y_data_5))), y_data_5, color='y', label='Channel 5', linewidth=0.3)
        self.data_content_com.plot(list(range(0, len(y_data_6))), y_data_6, color='c', label='Channel 6', linewidth=0.3)
        self.data_content_com.plot(list(range(0, len(y_data_7))), y_data_7, color='m', label='Channel 7', linewidth=0.3)
        self.data_content_com.plot(list(range(0, len(y_data_8))), y_data_8, color='lime', label='Channel 8',linewidth=0.3)

        self.data_content_com.set_title('ai_data_1-8_channle')
        # Adjust the chart display range
        self.data_content_com.relim()
        self.data_content_com.autoscale_view()
        # Update the canvas
        self.visual_data_com.draw()

        # Work page displays EEG signals
        # Clear the previous chart
        self.data_content_ActualTime.clear()
        # Plot a new chart
        self.data_content_ActualTime.plot(list(range(0, len(y_data_1))), y_data_1, color='b', label='Channel 1',linewidth=0.5)
        self.data_content_ActualTime.plot(list(range(0, len(y_data_2))), y_data_2, color='r', label='Channel 2',linewidth=0.5)
        self.data_content_ActualTime.plot(list(range(0, len(y_data_3))), y_data_3, color='k', label='Channel 3',linewidth=0.5)
        self.data_content_ActualTime.plot(list(range(0, len(y_data_4))), y_data_4, color='g', label='Channel 4',linewidth=0.5)
        self.data_content_ActualTime.plot(list(range(0, len(y_data_5))), y_data_5, color='y', label='Channel 5',linewidth=0.5)
        self.data_content_ActualTime.plot(list(range(0, len(y_data_6))), y_data_6, color='c', label='Channel 6',linewidth=0.5)
        self.data_content_ActualTime.plot(list(range(0, len(y_data_7))), y_data_7, color='m', label='Channel 7',linewidth=0.3)
        self.data_content_ActualTime.plot(list(range(0, len(y_data_8))), y_data_8, color='lime', label='Channel 8',linewidth=0.3)

        self.data_content_ActualTime.plot(list(range(0, len(y_data_9))), y_data_9, color='b', label='Channel 9',linewidth=0.3)
        self.data_content_ActualTime.plot(list(range(0, len(y_data_10))), y_data_10, color='r', label='Channel 10',linewidth=0.3)
        self.data_content_ActualTime.plot(list(range(0, len(y_data_11))), y_data_11, color='k', label='Channel 11',linewidth=0.3)
        self.data_content_ActualTime.plot(list(range(0, len(y_data_12))), y_data_12, color='g', label='Channel 12',linewidth=0.3)
        self.data_content_ActualTime.plot(list(range(0, len(y_data_13))), y_data_13, color='y', label='Channel 13',linewidth=0.3)
        self.data_content_ActualTime.plot(list(range(0, len(y_data_14))), y_data_14, color='c', label='Channel 14',linewidth=0.3)
        self.data_content_ActualTime.plot(list(range(0, len(y_data_15))), y_data_15, color='m', label='Channel 15',linewidth=0.3)
        self.data_content_ActualTime.plot(list(range(0, len(y_data_16))), y_data_16, color='lime', label='Channel 16',linewidth=0.3)
        self.data_content_ActualTime.set_title('work_data_1-8_channle')
        # Adjust the chart display range
        self.data_content_ActualTime.relim()
        self.data_content_ActualTime.autoscale_view()
        # Update the canvas
        self.visual_dataActualTime.draw()
        QApplication.processEvents()

    def on_ai_start(self):
        """Start the timer to acquire EEG data"""
        print('Startup time,on_ai_start，AI')
        self.close_all_plots()

        self.openBCI_get.is_openBCI_all = True
        self.on_eeg_start_brainflow()
        # if self.ui.comboBox_type.currentIndex() == 0:
        #     show_image.show_image_pyside2.show_key('ESC')
        return 0

    def on_manual_start(self):
        """Start the timer to acquire EEG data,Manual"""
        print('Startup time,on_auto_start')

        self.openBCI_get.is_openBCI_all = False
        return 0

    def on_work_start(self):
        """Start the timer to acquire EEG data, work page"""
        print('Startup time,on_auto_start')
        self.is_data_com_all = True
        self.openBCI_get.is_openBCI_all = False
        self.on_eeg_start_brainflow()
        return 0

    def on_auto_stop(self):
        """Stop the timer; stop acquiring EEG data"""
        print('Stop the timer,on_auto_stop')

        self.on_eeg_stop_brainflow()
        self.is_data_com_all = False
        self.openBCI_get.is_openBCI_all = False
        self.statusBar.showMessage(f'Stop acquiring data')

        # self.acquisition.close()

    def on_word_stop(self):
        """Work page stops running"""
        self.on_auto_stop()

    def on_auto_saveCVS(self):
        """Save as a csv file"""
        global data_acquisition
        print('Save as csv')
        # Use the zip function to transpose rows and columns
        # transposed_array = list(map(list, zip(*data_acquisition)))
        try:
            # Get the latest data
            channel_values = self.openBCI_get.openbci_allData
            if not channel_values or len(channel_values) == 0:
                raise Exception("No data available")

            transposed_array = list(map(list, zip(*channel_values)))
            # print('on_auto_saveCVS', transposed_array)
        except Exception as exc:
            print(exc, 'on_auto_saveCVS:Data error')
            self.statusBar.showMessage(f'saveCVS:Data error')
            return False

        # CSVFile path
        csv_file_path = './data/array_data.csv'
        # Use'w'mode opens the file: create it if it does not exist; overwrite its contents if it exists
        with open(csv_file_path, 'w', newline='') as csvfile:
            # Create the csv writer
            writer = csv.writer(csvfile)
            # Iterate over each row of the array and write it to the CSV file
            for row in transposed_array:
                writer.writerow(row)
        print(f"Array successfully saved as a CSV file: {csv_file_path}")
        str_cvs = csv_file_path + ',File generation'
        self.statusBar.showMessage(str_cvs)

    def on_auto_saveMAT(self):
        """Save as a .mat file (append special key mappings)"""
        print('Save as mat')
        type_str = self.ui.comboBox_type.currentText().strip().upper()  # Convert to uppercase for unified handling
        fileMAT = self.ui.lineEdit_fileMAT.text().strip()

        # Define the extended key mapping dictionary (letter keys+newly added special keys)
        KEY_MAPPING = {
            'ESC': 1,
            'Q': 2,
            'W': 3,
            'E': 4,
            'R': 5,
            'T': 6,
            'Y': 7,
            'U': 8,
            'I': 9,
            'O': 10,
            'P': 11,
            'A': 12,
            'S': 13,
            'D': 14,
            'F': 15,
            'G': 16,
            'H': 17,
            'J': 18,
            'K': 19,
            'L': 20,
            'Z': 21,
            'X': 22,
            'C': 23,
            'V': 24,
            'B': 25,
            'N': 26,
            'M': 27,
            'DELETE': 28,  # Newly added special keys
            'ENT': 29,  # Alias of the Enter key
            'ENTER': 29,  # Full name of the Enter key
            'SPACE': 30  # Space key
        }
        VALID_TYPES = list(KEY_MAPPING.keys()) + ["Integer"]

        # Get the type number (preferably from the mapping dictionary)
        if type_str in KEY_MAPPING:
            type_num = KEY_MAPPING[type_str]
        else:
            try:
                type_num = int(type_str)
            except ValueError:
                error_msg = f"Invalid type '{type_str}'（Valid values:{', '.join(VALID_TYPES)}）"
                print(error_msg)
                self.statusBar.showMessage(error_msg)
                return False

        # Basic file name validation
        if not fileMAT.endswith('.mat'):
            error_msg = 'Invalid file name format (must end with .mat, e.g. "data.mat")'
            print(error_msg)
            self.statusBar.showMessage(error_msg)
            return False

        # Generate a new file name (by directly appending a number)
        base_name = fileMAT[:-4] if fileMAT.endswith('.mat') else fileMAT
        new_filename = f"{base_name}{type_num}.mat"

        # Get the data and transpose it
        try:
            channel_values = self.openBCI_get.openbci_allData
            if not channel_values or len(channel_values) == 0:
                raise Exception("No data available")
            transposed_array_ = list(map(list, zip(*channel_values)))
        except Exception as exc:
            error_msg = f'saveMATData error: {str(exc)}'
            print(error_msg)
            self.statusBar.showMessage(error_msg)
            return False

        # Generate label data
        type_list = [[type_num] for _ in range(len(transposed_array_))]
        data_list_mat = {
            'emg': transposed_array_,
            'label': type_list
        }

        # Save the file
        save_path = './data/' + new_filename
        sio.savemat(save_path, data_list_mat)
        self.statusBar.showMessage(f'Successfully generated: {save_path} (Type{type_num})')
        return True

    def getdata_online(self, totol_num):
        """Acquire EEG data; totol_num is read num times"""
        # Get the latest data
        try:
            channel_values, avg_bands = self.openBCI_get.get_data()
            if not channel_values or len(channel_values) == 0:
                return []

            data_acquisitions = channel_values
        except Exception as exc:
            print(exc, 'getdata_online:Data acquisition error')
            return []

        if len(data_acquisitions) == 0 or len(data_acquisitions[0]) == 0:
            return []

        y_data_len = len(data_acquisitions[0])
        if y_data_len > totol_num:
            # print('getdata_online1')
            # print(len(data_acquisition[0]), 'data_acquisition')
            try:
                if len(data_acquisitions) >= 8:
                    y_data_1 = data_acquisitions[0][-totol_num:]
                    y_data_2 = data_acquisitions[1][-totol_num:]
                    y_data_3 = data_acquisitions[2][-totol_num:]
                    y_data_4 = data_acquisitions[3][-totol_num:]
                    y_data_5 = data_acquisitions[4][-totol_num:]
                    y_data_6 = data_acquisitions[5][-totol_num:]
                    y_data_7 = data_acquisitions[6][-totol_num:]
                    y_data_8 = data_acquisitions[7][-totol_num:]
                    data_EA = [y_data_1, y_data_2, y_data_3, y_data_4, y_data_5, y_data_6, y_data_7, y_data_8]
                    transposed_array = list(map(list, zip(*data_EA)))
                    return np.array(transposed_array)
                else:
                    # Not enough data channels
                    return []
            except Exception as exc:
                print(exc, 'getdata_online:Data processing error')
                return []
        else:
            # Not enough data
            return []

    @staticmethod
    def most_common_element(list_of_elements):
        # Use Counter for counting
        count_elements = Counter(list_of_elements)
        # Use the max function to find the most frequent element
        return max(count_elements, key=count_elements.get)

    def on_thread_pre_s(self):
        """Start keyboard prediction in a separate thread"""

        # Check the OpenBCI connection status
        if not self.openBCI_get.is_open:
            print('on_thread_pre_s,EEG acquisition data error')
            self.statusBar.showMessage('EEG acquisition data error; failed to run keyboard prediction')
            self.on_word_stop()
            return False

        self.statusBar.showMessage(f'')
        self.is_data_clear = True
        time.sleep(0.5)
        run_thread = threading.Thread(target=self.pre_s)
        run_thread.start()

    def pre_s(self):
        # After the model is trained

        EA_trigger_MAX = self.setting.value("setParameter/EA_trigger_MAX")
        forecast_accuracyMIN = self.setting.value("setParameter/forecast_accuracyMIN")
        print(self.openBCI_get.is_open, 'pre_s0')
        my_model = load_model('./my_model1.keras')  # Load the trained model
        # my_model = load_model('./my_model.keras', compile=False)  # Load the trained model
        print(self.openBCI_get.is_open, 'pre_s1')
        # self.is_data_com_all = True     # Must be disabled after testing
        totol = 200  # Total acquired data
        iemg = []
        while self.openBCI_get.is_streaming() and self.is_data_com_all:
            iemg = self.getdata_online(totol)
            if len(iemg) == 0:
                print("No data acquired")
                time.sleep(0.1)
                continue

            if np.max(np.max(iemg)) < int(EA_trigger_MAX):  #int(EA_trigger_MAX):
                print(np.max(np.max(iemg)), 'Maximum not reached')
                self.ui.lineEdit_workShow_posture.setText(str('Maximum not reached'))
                time.sleep(0.1)
                continue
            else:
                start_actor = 1

            imageData = []
            imageData.append(iemg)
            imageData = np.array(imageData)  # convert to an array
            imageData = imageData / 10000  # Scale down the value
            print(imageData.shape)
            print(imageData)
            imageData = np.expand_dims(imageData, axis=3)  # Increase data dimensions
            actor0 = my_model.predict(imageData)[0]  # Predict the action for each image
            print(actor0)
            actor = np.argmax(actor0)

            # actor = random.randint(0, 29)

            p = np.max(np.max(actor0))

            if p > float(forecast_accuracyMIN):  #float(forecast_accuracyMIN):
                print('Predicted action:', actor, p, forecast_accuracyMIN, EA_trigger_MAX)
                time.sleep(1)

                # Action mapping table (including original and newly added actions)
                action_mapping = {
                    0: 'on_key_ESC',
                    1: 'on_key_Q',
                    2: 'on_key_W',
                    3: 'on_key_E',
                    4: 'on_key_R',
                    5: 'on_key_T',
                    6: 'on_key_Y',
                    7: 'on_key_U',
                    8: 'on_key_I',
                    9: 'on_key_O',
                    10: 'on_key_P',
                    11: 'on_key_A',
                    12: 'on_key_S',
                    13: 'on_key_D',
                    14: 'on_key_F',
                    15: 'on_key_G',
                    16: 'on_key_H',
                    17: 'on_key_J',
                    18: 'on_key_K',
                    19: 'on_key_L',
                    20: 'on_key_Z',
                    21: 'on_key_X',
                    22: 'on_key_C',
                    23: 'on_key_V',
                    24: 'on_key_B',
                    25: 'on_key_N',
                    26: 'on_key_M',
                    27: 'on_key_DELETE',
                    28: 'on_key_ENTER',
                    29: 'on_key_SPACE',
                }

                print('Enable running, make_act', actor)
                actor_int = int(actor)
                if actor_int in action_mapping:
                    method_name = action_mapping[actor_int]
                    method = getattr(self.relaycontroller, method_name)
                    method()
                else:
                    print(f"Undefined action:{actor}")
                self.ui.lineEdit_workShow_posture.setText(str(int(actor) + 1))
            else:
                print('No response')
                self.ui.lineEdit_workShow_posture.setText(str('Unrecognized'))

                print('Unrecognized', actor, p, forecast_accuracyMIN, EA_trigger_MAX)
            # QApplication.processEvents()
            time.sleep(1)

    def on_data_pretreatment(self):
        """Call the data preprocessing function"""
        print('on_data_pretreatment,Data preprocessing')
        re_get = getDATA()
        re_get = 'Data preprocessing complete:' + str(re_get)
        self.statusBar.showMessage(re_get)

    def on_bci_wifi_start(self):
        """Start the BCI graph display"""
        print('Start the BCI graph display')
        try:
            # Check whether the device is connected
            if not hasattr(self.openBCI_get, 'board'):
                self.statusBar.showMessage('Cannot start the BCI graph display: device not connected')
                return

            # If the graph already exists, close it first
            if self.bci_wifi_graph is not None:
                self.bci_wifi_graph.close()
                self.bci_wifi_graph = None

            # Create the BCI WiFi graph display instance
            self.bci_wifi_graph = BCIWiFiGraph(self.openBCI_get.board, self.ui.widget_BCI_WIFI)
            self.statusBar.showMessage('BCI Graph display started')
        except Exception as e:
            print(f"Error while starting the BCI graph display: {e}")
            self.statusBar.showMessage(f'Failed to start the BCI graph display: {str(e)}')

    def on_bci_wifi_stop(self):
        """Stop the BCI WiFi graph display"""
        print('Stop the BCI graph display')
        try:
            if self.bci_wifi_graph is not None:
                self.bci_wifi_graph.close()
                self.bci_wifi_graph = None
                self.statusBar.showMessage('BCI Graph display stopped')
        except Exception as e:
            print(f"Error while stopping the BCI graph display: {e}")
            self.statusBar.showMessage(f'Failed to stop the BCI graph display: {str(e)}')

    # Add the following methods to the MainWindow class:

    def closeEvent(self, event):
        """Override the close event to ensure resources are released properly"""
        print("Closing window, releasing resources...")

        try:
            # Stop deep learning training
            if hasattr(self, 'deepLearning') and self.deepLearning is not None:
                self.deepLearning.models_stop()
                print("Deep learning training stopped")
        except Exception as e:
            print(f"Error while stopping deep learning training: {e}")

        try:
            # Stop the BCI WiFi graph display
            if self.bci_wifi_graph is not None:
                self.bci_wifi_graph.close()
                self.bci_wifi_graph = None
        except Exception as e:
            print(f"Error while closing the BCI WiFi graph: {e}")

        try:
            # Stop the OpenBCI data stream
            if hasattr(self, 'openBCI_get') and self.openBCI_get is not None:
                if hasattr(self.openBCI_get, 'is_streaming') and self.openBCI_get.is_streaming():
                    self.openBCI_get.stop_stream()
        except Exception as e:
            print(f"Error while stopping the OpenBCI data stream: {e}")

        try:
            # Stop all timers
            if hasattr(self, 'statusTimer') and self.statusTimer is not None:
                self.statusTimer.stop()
            if hasattr(self, 'statTimer_eeg_bf') and self.statTimer_eeg_bf is not None:
                self.statTimer_eeg_bf.stop()
        except Exception as e:
            print(f"Error while stopping the timer: {e}")

        try:
            # Close the serial connection
            if hasattr(self, 'relaycontroller') and self.relaycontroller is not None:
                self.relaycontroller.disconnect()
        except Exception as e:
            print(f"Error while closing the serial connection: {e}")


        try:
            # Close all matplotlib charts
            self.close_all_plots()
        except Exception as e:
            print(f"Error while closing the chart: {e}")

        # Call the parent class closeEvent
        super().closeEvent(event)

        # Ensure the application exits
        QApplication.quit()