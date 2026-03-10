import cv2
from PIL import Image
import numpy as np


def pil_cv2(image):
    return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)

def cv2_pil(image):
    return Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))

def normalize(data, width, height):
    if isinstance(data, (tuple, list)):
        if all(type(x) in (int, float) for x in data):
            return type(data)(
                value / width if i % 2 == 0 else value / height
                for i, value in enumerate(data)
            )
        else:
            return type(data)(normalize(item, width, height) for item in data)
    elif isinstance(data, dict):
        return {key: normalize(value, width, height) for key, value in data.items()}
    else:
        return data

def denormalize(data, width, height):
    if isinstance(data, (tuple, list)):
        if all(type(x) in (int, float) for x in data):
            return type(data)(
                round(value * width) if i % 2 == 0 else round(value * height)
                for i, value in enumerate(data)
            )
        else:
            return type(data)(denormalize(item, width, height) for item in data)
    elif isinstance(data, dict):
        return {key: denormalize(value, width, height) for key, value in data.items()}
    else:
        return data