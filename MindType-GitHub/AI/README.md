# Signal Preprocessing and Classification

`getdata.py` reads numbered MAT files (`EA_data1.mat` through `EA_data30.mat`) from the project data directory and produces `DB3_S1_image_30classes.h5` for classification. Existing dataset field names are retained for compatibility.

`feature_utils.py` contains signal feature utilities. `deep_learning.pyd` is the supplied compiled training module; its internal implementation is not available as editable source in this archive. The main application loads `my_model1.keras` from the project root for online prediction. Model files are included. Generate local datasets before training.

The current application maps 30 predicted classes to keyboard commands. Refer to the root README for setup and usage.
