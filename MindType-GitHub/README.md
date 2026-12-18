# EEG-Based BCI Keyboard Control

A desktop prototype for hands-free keyboard control using EEG signals, steady-state visual evoked potential (SSVEP) stimuli, a trained neural network and a serial relay controller.

## Features

- Selectable flashing keyboard targets for collecting labeled signals.
- OpenBCI/BrainFlow EEG acquisition and real-time signal and band-power visualization.
- Signal recording, MAT-to-HDF5 preprocessing and a model-training interface.
- Online classification using `my_model1.keras`, with 200-sample windows from eight channels and configurable amplitude and confidence gates.
- Mapping of 30 output classes to A–Z, Escape, Delete, Enter and Space through the Modbus relay controller.

## Local data and login

The login screen is a demonstration and does not verify credentials. Do not enter real passwords. EEG recordings, derived HDF5 datasets and the standalone serial assistant are excluded. Collect your own labeled recordings before preprocessing and training.

## Setup and usage

The supplied environment targets Windows and Python 3.10. The compiled `AI/deep_learning.pyd` module requires a compatible Python and Windows environment. Review `environment.yml` before creating the environment; its package pins and channels are inherited from the original project.

```sh
conda env create -f environment.yml
conda activate bci-keyboard
python motorMain.py
```

Run from the project root. Configure the EEG and relay serial ports in `shatfDrive/setting.ini` or the settings interface. Connect compatible EEG and relay hardware before running live acquisition or keyboard control.

Use the manual page to monitor EEG, the AI page to collect labeled data and access preprocessing/training, and the work page to start or stop online prediction. The keyboard stimulus utility is in `show_image/show_image.py`.

## Project structure

| Path | Purpose |
| --- | --- |
| `motorMain.py` | Desktop application entry point |
| `shatfDrive/motorWin.py` | Main window, acquisition, training and prediction integration |
| `shatfDrive/` | OpenBCI/BrainFlow interfaces, signal processing and settings |
| `show_image/` | Keyboard visual stimulation |
| `AI/` | Data preprocessing, feature utilities and compiled training module |
| `modbus_relay/` | Serial keyboard relay communication |
| `ui/` | Qt interface and editable UI definition |
| `data/` | Keyboard image and local recording directory |
| `my_model1.keras` | Model loaded for online prediction |

The existing models, data formats and relay mapping are retained. The confidence threshold is not a measured accuracy. Hardware performance and model accuracy require separate validation. Flashing stimuli may be unsuitable for people with photosensitivity.
