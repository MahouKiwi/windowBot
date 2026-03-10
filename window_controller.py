import win32gui
import win32api
import win32con
import win32ui
from PIL import Image, ImageGrab
import pyautogui
import random
import time
import numpy as np
import cv2
from functools import reduce
from skimage.metrics import structural_similarity as ssim
import ctypes
from format import denormalize, cv2_pil
from typing import Callable
import math
import uuid
from threading import Event


class TemplateCache:

    def __init__(self):
        self.cache = {}

    def get(self, template, width, height):
        key = (id(template), width, height)

        if key not in self.cache:
            resized = cv2.resize(
                template,
                (width, height),
                interpolation=cv2.INTER_AREA
            )
            self.cache[key] = resized

        return self.cache[key]


class WindowController:
    # -------------------------
    # 鼠标消息常量（PostMessage用）
    # -------------------------
    MOUSEMOVE = win32con.WM_MOUSEMOVE
    LBUTTONDOWN = win32con.WM_LBUTTONDOWN
    LBUTTONUP   = win32con.WM_LBUTTONUP

    # -------------------------
    # 鼠标按键状态
    # -------------------------
    NONE    = 0
    LBUTTON = win32con.MK_LBUTTON
    RBUTTON = win32con.MK_RBUTTON

    def __init__(self, stopped: Event,
                 header_height=0, random_offset=0.01, debug=False):
        self.hwnd = None
        self.stopped = stopped
        self.header_height = header_height
        self.random_offset = random_offset
        self.template_cache = TemplateCache()
        self.debug = debug
        self.is_visible = True

    # ------------------------
    # 基础窗口操作
    # ------------------------

    @staticmethod
    def get_hwnd(window_name: str):
        hwnd = win32gui.FindWindow(None, window_name)
        if not hwnd:
            print('找不到窗口')
            return None
        return hwnd

    def window_exists(self):
        return win32gui.IsWindow(self.hwnd)

    def get_window_rect(self) -> tuple[int, int, int, int]:
        if not self.window_exists():
            raise Exception("窗口不存在")
        return win32gui.GetWindowRect(self.hwnd)

    def sleep(self, t: float,
              random_delay: float = 0.01) -> bool:  # true 继续，false 停
        if t <= 0:
            return True
        if random_delay > 0:
            t += random.uniform(0, random_delay)
        return not self.stopped.wait(timeout=t)
    
    def hide_window(self):
        width, height = self.get_window_size()
        
        x = 1 - width
        y = 1 - height
        
        win32gui.SetWindowPos(
            self.hwnd,
            win32con.HWND_TOPMOST,
            x,
            y,
            width,
            height,
            win32con.SWP_NOACTIVATE
        )
        self.is_visible = False
    
    def restore_window(self):
        width, height = self.get_window_size()
        screen_w = win32api.GetSystemMetrics(0)
        screen_h = win32api.GetSystemMetrics(1)

        x = (screen_w - width) // 2
        y = screen_h - height - 100

        if win32gui.IsIconic(self.hwnd):
            win32gui.ShowWindow(self.hwnd, win32con.SW_RESTORE)

        win32gui.SetWindowPos(
            self.hwnd,
            win32con.HWND_NOTOPMOST,
            x,
            y,
            width,
            height,
            win32con.SWP_NOACTIVATE
        )
        self.is_visible = True
    
    def set_window_size(self, width, height):
        win32gui.SetWindowPos(
            self.hwnd,
            None,
            0,
            0,
            width,
            height,
            win32con.SWP_NOACTIVATE | win32con.SWP_NOMOVE | win32con.SWP_NOZORDER
        )
        
    
    # ------------------------
    # 截图
    # ------------------------

    def get_window_size(self) -> tuple[int, int]:
        left, top, right, bottom = self.get_window_rect()
        width = right - left
        height = bottom - top
        return width, height

    def denormalize(self, data):
        return denormalize(data, *self.get_window_size())

    def capture(self, region: tuple | list = None, as_numpy: bool = False):
        """
        截取窗口后台内容，并可选择裁剪指定区域或返回 numpy
        :param region: 可选，截取区域 (x1, y1, x2, y2)，相对窗口左上角
        :param as_numpy: True 返回 OpenCV numpy BGR 数组，False 返回 PIL.Image
        :return: PIL.Image.Image 或 numpy.ndarray
        """
        if not self.hwnd:
            raise Exception("hwnd 未设置")

        # 获取窗口矩形
        width, height = self.get_window_size()

        # 获取窗口DC
        hwndDC = win32gui.GetWindowDC(self.hwnd)
        mfcDC = win32ui.CreateDCFromHandle(hwndDC)
        saveDC = mfcDC.CreateCompatibleDC()

        # 创建位图
        saveBitMap = win32ui.CreateBitmap()
        saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
        saveDC.SelectObject(saveBitMap)

        # PrintWindow 截图
        result = ctypes.windll.user32.PrintWindow(
            self.hwnd,
            saveDC.GetSafeHdc(),
            2  # PW_RENDERFULLCONTENT
        )

        # 转 PIL Image
        bmpinfo = saveBitMap.GetInfo()
        bmpstr = saveBitMap.GetBitmapBits(True)
        img = Image.frombuffer(
            'RGB',
            (bmpinfo['bmWidth'], bmpinfo['bmHeight']),
            bmpstr,
            'raw',
            'BGRX',
            0,
            1
        )

        # 释放资源
        win32gui.DeleteObject(saveBitMap.GetHandle())
        saveDC.DeleteDC()
        mfcDC.DeleteDC()
        win32gui.ReleaseDC(self.hwnd, hwndDC)

        if result != 1:
            print("⚠️ PrintWindow 截图失败（窗口可能不支持后台截图）")

        # 裁剪
        if region:
            # 如果你有 denormalize 函数，可以先转换，否则默认就是像素坐标
            x1, y1, x2, y2 = region

        # 返回结果
        if as_numpy:
            img_np = np.array(img)                 # RGB -> numpy
            if region:
                img_np = img_np[y1:y2, x1:x2]     # numpy 切片裁剪
            img_cv = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)
            return img_cv
        else:
            if region:
                img = img.crop((x1, y1, x2, y2))  # PIL 裁剪
            return img
    
    def crop(self, img: Image.Image | np.ndarray, region: tuple | list) -> Image.Image | np.ndarray:
        """ 裁剪，返回 PIL.Image | np.ndarray """
        x1, y1, x2, y2 = region
        if isinstance(img, Image.Image):
            return img.crop((x1, y1, x2, y2))
        elif isinstance(img, np.ndarray):
            return img[y1:y2, x1:x2]
        else:
            raise TypeError("img 必须是 PIL.Image 或 numpy.ndarray")
    
    # ------------------------
    # 点击操作
    # ------------------------

    @staticmethod
    def make_lparam(coords, y=None):
        """
        打包坐标成 lParam
        :param coords: (x, y) 元组 或 x 整数
        :param y: y 坐标，可选，如果 coords 是元组则忽略
        :return: lParam 整数
        """
        if y is None:
            # 如果只传了一个参数，假设是元组或列表
            if isinstance(coords, (tuple, list)) and len(coords) == 2:
                x, y = coords
            else:
                raise TypeError("如果只传一个参数，必须是 (x, y) 元组或列表")
        else:
            x = coords
        return win32api.MAKELONG(int(x), int(y))

    def mouse(self, action, status, xy: tuple | int):
        """
        通用鼠标操作接口
        :param action: MOVE / DOWN / UP
        :param status: NONE / LBUTTON / RBUTTON
        :param xy: 单个坐标 tuple(x,y) / lParam(int)
        """
        # 如果 xy 是单个坐标或 lParam
        if isinstance(xy, tuple):
            # 坐标 tuple → 转 lParam
            x, y = xy
            lparam = self.make_lparam(x, y)
            win32gui.PostMessage(self.hwnd, action, status, lparam)
        elif isinstance(xy, int):
            # 已经是 lParam
            win32gui.PostMessage(self.hwnd, action, status, xy)
        else:
            raise TypeError("xy 必须是 tuple(x,y), int(lParam) ")
    
    def lbutton_down(self, coords: tuple | int, pre_move: bool = True):
        lparam = self.make_lparam(*coords) if isinstance(coords, tuple) else coords
        if pre_move:
            self.mouse(self.MOUSEMOVE, self.NONE, lparam)
        self.mouse(self.LBUTTONDOWN, self.LBUTTON, lparam)
        
    def lbutton_up(self, coords: tuple | int, pre_move: bool = False):
        lparam = self.make_lparam(*coords) if isinstance(coords, tuple) else coords
        if pre_move:
            self.mouse(self.MOUSEMOVE, self.NONE, lparam)
        self.mouse(self.LBUTTONUP, self.NONE, lparam)
    
    def lbutton_move(self, coords: tuple | int):
        lparam = self.make_lparam(*coords) if isinstance(coords, tuple) else coords
        self.mouse(self.MOUSEMOVE, self.LBUTTON, lparam)

    def click(self, xy: tuple[float, float],
              pre_delay: float = 0, post_delay: float = 0, hold_time: float = 0.01,
              double_up: bool = False, double_up_interval: float = 0.01) -> bool:
        """
        后台点击窗口内坐标 (x, y)
        不移动鼠标，不切前台
        """
        if not self.hwnd:
            raise Exception("hwnd 未设置")

        width, height = self.get_window_size()
        offset = int(self.random_offset * min(width, height))
        try:
            x, y = self.denormalize(xy)
        except ValueError:
            print(xy)
            print(self.denormalize(xy))
            exit()
        x += random.randint(-offset, offset)
        y += random.randint(-offset, offset)
        lParam = self.make_lparam(x, y)

        if not self.sleep(pre_delay):
            return False
        
        self.lbutton_down(lParam)
        self.sleep(hold_time, random_delay=0.005)
        self.lbutton_up(lParam)
        if double_up:
            self.sleep(double_up_interval)
            self.lbutton_up(lParam)

        return self.sleep(post_delay)

    def drag(
        self,
        start: tuple[float, float],  # 起始坐标
        actions: list[tuple[float, float, int, float, float]],
        pre_delay: float = 0,
        post_delay: float = 0
    ) -> bool:
        """
        拖拽\n
        actions: [(终点x, 终点y, steps, 滑动时间, 停留时间),]
        """
        if not self.hwnd:
            raise Exception("hwnd 未设置")

        sx, sy = self.denormalize(start)
        prev_x, prev_y = sx, sy
        
        if not self.sleep(pre_delay):
            return False

        self.lbutton_down((prev_x, prev_y))
        
        def safe_return(running: bool = False) -> bool:
            """停止前安全抬起鼠标"""
            self.lbutton_up((prev_x, prev_y))
            return running
        
        for ex, ey, steps, slice_time, hold_time in actions:
            prev = (prev_x, prev_y)
            end = self.denormalize((ex, ey))
            trajectory_points  = np.linspace(prev, end, steps + 1)[1:]
            end_time = time.perf_counter() + slice_time
            remain_slice_time = slice_time
            remain_steps = steps
            for xi, yi in trajectory_points:
                if remain_steps > 1:
                    interval = remain_slice_time / remain_steps
                    if not self.sleep(interval - interval * 0.1, random_delay = interval*0.2):
                        return safe_return()
                    remain_slice_time = end_time - time.perf_counter()
                    remain_steps -= 1
                else:
                    if not self.sleep(remain_slice_time, random_delay = 0):
                        return safe_return()
                self.lbutton_move((xi, yi))
            prev_x, prev_y = ex, ey
            if not self.sleep(hold_time, random_delay=0):
                return safe_return()
        
        if not self.sleep(post_delay):
            return False

        return safe_return(True)

    def drag_joystick(
        self,
        start: tuple[float, float],
        actions: list[tuple[float, float]],
        slice_distance: int = 50,
        slice_time: float = 0.1,
        steps: int = 10
    ) -> bool:
        """
        后台摇杆滑动（连续角度 + 保持时间）
        不切前台，不移动鼠标
        """
        if not self.hwnd:
            raise Exception("hwnd 未设置")

        sx, sy = self.denormalize(start)
        prev_x, prev_y = sx, sy

        # 按下起点
        lParam = self.make_lparam(prev_x, prev_y)
        self.mouse(self.MOUSEMOVE, self.NONE, lParam)
        self.mouse(self.LBUTTONDOWN, self.LBUTTON, lParam)

        def safe_return():
            """中途停止前安全抬起鼠标"""
            self.mouse(self.LBUTTONUP, self.NONE, (prev_x, prev_y))
            return False

        if not self.sleep(slice_time / steps, random_delay=0.002):
            return safe_return()
        
        for angle, move_time in actions:
            # 终点坐标
            angle_rad = math.radians(angle)
            ex = sx + math.cos(angle_rad) * slice_distance + random.uniform(-1, 1)
            ey = sy - math.sin(angle_rad) * slice_distance + random.uniform(-1, 1)

            # 分段滑动
            start_time = time.perf_counter()
            for i in range(1, steps + 1):
                xi = prev_x + (ex - prev_x) * i / steps
                yi = prev_y + (ey - prev_y) * i / steps

                self.mouse(self.MOUSEMOVE, self.LBUTTON, (xi, yi))
                if not self.sleep(slice_time / steps - 0.001, random_delay=0.002):
                    return safe_return()
            end_time = time.perf_counter()

            if not self.sleep(move_time - (end_time - start_time)):
                return safe_return()

            prev_x, prev_y = ex, ey

        # 最后松开鼠标
        self.mouse(self.LBUTTONUP, self.LBUTTON, (prev_x, prev_y))
        return True

    # ------------------------
    # 图像匹配
    # ------------------------
    
    def resize_for_match(self, target: np.ndarray, template: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """
        将 target 和 template 尺寸统一为最小尺寸
        template 会使用缓存加速重复缩放
        返回 (target_resized, template_resized)
        """
        if target.shape != template.shape:
            h = min(target.shape[0], template.shape[0])
            w = min(target.shape[1], template.shape[1])

            if target.shape[:2] != (h, w):
                target = cv2.resize(target, (w, h), interpolation=cv2.INTER_AREA)

            template = self.template_cache.get(template, w, h)
        
        return target, template

    def match_character(self, target: tuple | list | np.ndarray, template: np.ndarray) -> float:
        """
        在指定区域 rect 截图，并匹配单个模板
        返回相似度（0~1）
        """
        if isinstance(target, (tuple, list)):
            target = self.capture(self.denormalize(target), as_numpy=True)
        
        target, template = self.resize_for_match(target, template)
        
        res = cv2.matchTemplate(target, template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, _ = cv2.minMaxLoc(res)
        return max_val


    def recognize_character(self, target: tuple | list | np.ndarray, templates: dict[str, np.ndarray],
                            threshold: float = 0.6) -> tuple[str | None, float | None]:
        """ 识别指定区域 """
        if not templates:
            return None, None
        if isinstance(target, (tuple, list)):
            target = self.capture(self.denormalize(target), as_numpy=True)
        scores = [self.match_character(target, tpl) for tpl in templates.values()]
        best_index = np.argmax(scores)
        return (list(templates.keys())[best_index], scores[best_index]) if scores[best_index] > threshold else (None, None)

    def recognize_characters(self, targets: list[tuple | list | np.ndarray], templates: dict[str, np.ndarray],
                             threshold: float = 0.6) -> list[tuple[str | None, float | None]]:
        """ 批量识别多个区域 """
        if targets and isinstance(targets[0], (tuple, list)):
            screenshot = self.capture(as_numpy=True)
            targets = [self.crop(screenshot, target) for target in self.denormalize(targets)]
                
        return [
            self.recognize_character(target, templates, threshold=threshold)
            for target in targets
        ]
    
    def match_icon(self, target: tuple | list | np.ndarray, template: np.ndarray, threshold: float = 10.) -> bool:
        
        if isinstance(target, (tuple, list)):
            target = self.capture(target, as_numpy=True)

        target, template = self.resize_for_match(target, template)

        score = np.mean(cv2.absdiff(target, template))

        return score < threshold
    
    def match_icons(self, targets: list[tuple | list | np.ndarray], templates: list[np.ndarray], threshold: float = 10.) -> list[bool]:
        if targets and isinstance(targets[0], (tuple, list)):
            screenshot = self.capture(as_numpy=True)
            targets = [self.crop(screenshot, rect) for rect in targets]
        return [self.match_icon(target, template, threshold=threshold) for target, template in zip(targets, templates)]

    # ------------------------
    # 等
    # ------------------------

    def wait_icon(self, rect: tuple | list, template: np.ndarray, interval: float = 0.1, delay: float = 0, timeout: float = 10, threshold: float = 10) -> bool:
        start = time.perf_counter()
        while time.perf_counter() - start < timeout:
            if self.match_icon(rect, template, threshold=threshold):
                return self.sleep(delay, random_delay=0)
            if not self.sleep(interval):
                return False
        raise TimeoutError()
    
    def wait_icons(self, rects: list[tuple | list], templates: list[np.ndarray], interval: float = 0.1, delay: float = 0, timeout: float = 10, threshold: float = 10) -> tuple[bool, list[bool]]:
        start = time.perf_counter()
        while time.perf_counter() - start < timeout:
            results = self.match_icons(rects, templates, threshold=threshold)
            if any(results):
                return self.sleep(delay, random_delay=0), results
            if not self.sleep(interval):
                return False, results
        raise TimeoutError()

    # ------------------------
    # 图像 Hash 相似度
    # ------------------------

    @staticmethod
    def phash(img):
        img = img.resize((8, 8)).convert('L')
        avg = np.mean(np.array(img))
        bits = np.array(img).flatten() > avg
        return sum([1 << i for i, v in enumerate(bits) if v])

    @staticmethod
    def hamming_distance(a, b):
        return bin(a ^ b).count('1')

    def is_similar_phash(self, img1, img2, threshold=5):
        h1 = self.phash(img1)
        h2 = self.phash(img2)
        distance = self.hamming_distance(h1, h2)

        if self.debug:
            print("pHash distance:", distance)

        return distance <= threshold

    # ------------------------
    # SSIM 相似度
    # ------------------------

    def is_similar_ssim(self, img1, img2, threshold=0.9):
        img1 = cv2.cvtColor(np.array(img1), cv2.COLOR_BGR2GRAY)
        img2 = cv2.cvtColor(np.array(img2), cv2.COLOR_BGR2GRAY)

        score, _ = ssim(img1, img2, full=True)

        if self.debug:
            print("SSIM:", score)

        return score >= threshold
