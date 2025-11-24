# core/augment.py

import os
import numpy as np
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from PIL import Image


def augment_images(original_folder, augmented_folder, num_augmented=50, prefix="aug"):
    """
    Augment all images in original_folder and save to augmented_folder.
    
    Args:
        original_folder (str): Path to original images.
        augmented_folder (str): Path to save augmented images.
        num_augmented (int): Total augmented images to generate.
        prefix (str): Prefix for saved augmented image filenames.
    """
    os.makedirs(augmented_folder, exist_ok=True)

    datagen = ImageDataGenerator(
        rotation_range=20,
        width_shift_range=0.1,
        height_shift_range=0.1,
        shear_range=0.2,
        zoom_range=0.2,
        horizontal_flip=True,
        brightness_range=[0.8, 1.2],
        fill_mode='nearest'
    )

    # Load and resize original images
    images = []
    for filename in os.listdir(original_folder):
        if not filename.lower().endswith(('.png', '.jpg', '.jpeg')):
            continue
        img_path = os.path.join(original_folder, filename)
        img = Image.open(img_path).convert('RGB')
        img = img.resize((160, 160))  # Match FaceNet input size
        img_array = np.array(img)
        images.append(img_array)

    if not images:
        raise ValueError(f"No valid images found in {original_folder}")

    images = np.array(images)

    # Generate augmentations
    count = 0
    for batch in datagen.flow(
        images,
        batch_size=1,
        save_to_dir=augmented_folder,
        save_prefix=prefix,
        save_format='jpg'
    ):
        count += 1
        if count >= num_augmented:
            break
