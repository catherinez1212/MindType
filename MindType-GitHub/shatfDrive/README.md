# EEG Acquisition and Keyboard Integration

- `motorWin.py`: main window, EEG monitoring, recording, training interface and online keyboard classification.
- `BrainFlow.py`, `openBCI.py`, `openBCI1.py`, `openBCI_wifi.py`, `openBCI_wifi_adapter.py`: EEG acquisition and streaming interfaces.
- `eeg_processor.py`, `plot_real_time.py`, `BF_EEG_QT.py`: signal processing and visualization utilities.
- `setting.ini`: EEG and relay serial ports, amplitude gate and confidence threshold.

Start the main application from the project root with `python motorMain.py`. Keyboard output is handled by `modbus_relay/relay_module.py`.
