import scipy.io as scio
import numpy as np
import matplotlib.pyplot as plt
import math
import h5py
import os


def getDATA():
    """Preprocess data: read 30 numbered MAT signal files, process them, and save as H5 format"""
    # Initialize empty lists to store all data
    all_emg = []
    all_label = []

    # Resolve the data directory path (the data folder in the parent directory)
    current_dir = os.path.dirname(os.path.abspath(__file__))
    parent_dir = os.path.dirname(current_dir)
    data_dir = os.path.join(parent_dir, 'data')

    print(f'Current script directory: {current_dir}')
    print(f'Parent directory: {parent_dir}')
    print(f'Data directory path: {data_dir}')

    # Check whether the data directory exists
    if not os.path.exists(data_dir):
        raise FileNotFoundError(f'Error: data directory {data_dir} does not exist. Please make sure the data folder is at the same level as the AI folder')

    # Loop through the 30 MAT files
    found_files = 0
    for i in range(1, 31):
        file_path = os.path.join(data_dir, f'EA_data{i}.mat')
        print(f'Trying to load file: {file_path}')

        if not os.path.exists(file_path):
            print(f'Warning: file {file_path} does not exist, skipping')
            continue

        try:
            # Load the MAT file
            data = scio.loadmat(file_path)
            print(f'Successfully loaded file: {file_path}，keys:', data.keys())

            # Check whether the required fields exist
            if 'emg' not in data or 'label' not in data:
                print(f'Warning: file {file_path} is missing the emg or label field, skipping')
                continue

            # Get the emg and label data
            emg = data['emg']
            label = data['label']

            # Keep only samples with non-zero labels
            valid_indices = [idx for idx in range(len(emg)) if label[idx] != 0]
            if not valid_indices:
                print(f'Warning: file {file_path} has no valid labeled data, skipping')
                continue

            filtered_emg = emg[valid_indices, :]
            filtered_label = label[valid_indices, :]

            # Append to the overall lists
            all_emg.append(filtered_emg)
            all_label.append(filtered_label)
            found_files += 1

        except Exception as e:
            print(f'while processing file {file_path} Error:', str(e))
            continue

    # Check whether any valid files were found
    if found_files == 0:
        raise ValueError('Error: no valid MAT files were found')

    # Check whether there is any data to merge
    if not all_emg or not all_label:
        raise ValueError('Error: no valid data to process')

    # Merge all data
    try:
        emg = np.vstack(all_emg)
        label = np.vstack(all_label)
        label = label - 1  # shift labels to start from 0
    except ValueError as e:
        raise ValueError('Error while merging data: ' + str(e))

    print('Merged emg shape:', emg.shape)
    print('Merged label shape:', label.shape)

    # Visual inspection
    plt.figure(figsize=(12, 6))
    plt.subplot(2, 1, 1)
    plt.plot(label)
    plt.title('Label Distribution')

    plt.subplot(2, 1, 2)
    plt.plot(emg)
    plt.title('Input Signals')
    plt.tight_layout()
    plt.show()

    # Build image data
    imageData = []
    imageLabel = []
    imageLength = 200
    classes = 30  # 30 keyboard classes

    for i in range(classes):
        # Find all indices of the current class
        indices = [idx for idx in range(label.shape[0]) if label[idx] == i]
        if not indices:  # skip if this class has no data
            print(f'Warning: Class {i} has no data')
            continue

        iemg = emg[indices, :]

        # Compute the number of slices
        length = math.floor((iemg.shape[0] - imageLength) / imageLength)
        print(f"Class {i} sample count: {iemg.shape[0]}, slice count: {length}")

        # Create the slices
        for j in range(length):
            subImage = iemg[imageLength * j:imageLength * (j + 1), :]
            imageData.append(subImage)
            imageLabel.append(i)

    # Check whether any image data was generated
    if not imageData:
        raise ValueError('Error: no image data was generated')

    # Convert to a numpy array
    imageData = np.array(imageData)
    print('Final image data shape:', imageData.shape)
    print('Number of labels:', len(imageLabel), 'data preprocessing complete')

    # Save as an H5 file (in the data directory)
    output_path = os.path.join(data_dir, 'DB3_S1_image_30classes.h5')
    try:
        with h5py.File(output_path, 'w') as file:
            file.create_dataset('imageData', data=imageData)
            file.create_dataset('imageLabel', data=imageLabel)
        print(f'Data saved to {output_path}')
    except Exception as e:
        raise IOError('Error while saving the H5 file: ' + str(e))

    return True


if __name__ == "__main__":
    try:
        getDATA()
    except Exception as e:
        print('Program error:', str(e))