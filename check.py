from pathlib import Path
from PIL import Image
import cv2
from format import cv2_pil, pil_cv2
import numpy as np


def check_gold():
    gold_path = Path('images/test/gold')
    succeed = set()
    failed = set()
    for img_path in gold_path.glob('成功/*.png'):
        index = img_path.stem.split('-')[0]
        succeed.add(index)
    for img_path in gold_path.glob('失败/*.png'):
        index = img_path.stem.split('-')[0]
        failed.add(index)
    print('成功')
    for index in succeed:
        diff = cv2.absdiff(
            pil_cv2(Image.open(gold_path / f'成功/{index}-前.png')),
            pil_cv2(Image.open(gold_path / f'成功/{index}-后.png'))
        )
        print(index, np.mean(diff))
        
    print('失败')
    for index in failed:
        diff = cv2.absdiff(
            pil_cv2(Image.open(gold_path / f'失败/{index}-前.png')),
            pil_cv2(Image.open(gold_path / f'失败/{index}-后.png'))
        )
        print(index, np.mean(diff))


if __name__ == '__main__':
    file1 = Path(r'images\test\icon\传送界面\1772714426.4229023-退出传送.png')
    file2 = Path(r'images\test\icon\传送界面\1772714478.8410912-退出传送.png')
    file3 = Path(r'images\test\icon\退出传送\0dd377def90e4514b99d92c9eac0f94c-截图.png')
    img1 = pil_cv2(Image.open(file1))
    img2 = pil_cv2(Image.open(file2))
    img3 = pil_cv2(Image.open(file3))
    diff = cv2.absdiff(img1, img2)
    print(np.mean(diff))
    diff = cv2.absdiff(img1, img3)
    print(np.mean(diff))