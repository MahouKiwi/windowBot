from tkinter import simpledialog

from window_controller import WindowController
from format import normalize, pil_cv2, denormalize, cv2_pil
from typing import Callable
from PIL import Image, ImageTk, ImageGrab
import cv2
import time
from threading import Event
import random
import uuid
from pathlib import Path
import numpy as np
import tkinter as tk
from tkinter import messagebox, simpledialog
import threading
import json


class BaiLian(WindowController):
    window_name = '小游戏'
    tasks = []

    def __init__(self, stopped: Event):
        self.stopped = stopped
        super().__init__(self.stopped)
        self.set_hwnd()
        self.width, self.height = self.get_window_size()
        self.funcs = {
            '抢红包': self.hong_bao,
            '刷金币（有地图）': self.farm_gold_with_map,
            '刷金币（无地图）': self.farm_gold_without_map,
            '抽卡': self.pull,
            '测试': self.test,
            '设置图标': self.open_icon_manager,
            '隐藏/显示': self.set_window,
            '命名': self.image_namer,
        }
        self.tasks = list(self.funcs.keys())
        self.icons: dict[str, Image.Image] = {}
        self.buttons: dict = None
        self.configs_dir = Path('configs')
        self.buttons_config_path = self.configs_dir / 'buttons.json'
        self.icons_config_path = self.configs_dir / 'icons.json'
        self.pool_rects_config_path = self.configs_dir / 'pool_rects.json'
        self.card_config_path = self.configs_dir / 'cards.json'
        self.buttons = json.load(open(self.buttons_config_path, encoding='utf-8'))
        self.icons: dict[str, dict[str, tuple | str | Image.Image | np.ndarray]] = json.load(open(self.icons_config_path, encoding='utf-8'))
        for icon in self.icons:
            if not Path(self.icons[icon]['path']).exists():
                continue
            self.icons[icon]['img'] = Image.open(self.icons[icon]['path'])
            self.icons[icon]['cv'] = pil_cv2(self.icons[icon]['img'])
        
        self.pool_rects: dict[str, list[float, float, float, float]] = json.load(open(self.pool_rects_config_path, encoding='utf-8'))
        
        self.characters: dict[str, np.ndarray] = {}
        self.characters_dir = Path('images/招募')
        for character_dir in self.characters_dir.iterdir():
            if character_dir.is_dir():
                for status_dir in character_dir.iterdir():
                    if status_dir.is_dir():
                        for img_path in status_dir.iterdir():
                            if img_path.is_file():
                                key = f'{character_dir.stem}-{status_dir.stem}-{img_path.stem}'
                                self.characters[key] = pil_cv2(Image.open(img_path))
        
        self.card_detail = json.load(open(self.card_config_path, encoding='utf-8'))
    
    @staticmethod
    def rect_center(x1, y1, x2, y2):
        return (x1 + x2) / 2, (y1 + y2) / 2

    @staticmethod
    def rect_top(x1, y1, x2, y2):
        return (x1 + x2) / 2, y1
    
    @staticmethod
    def rect_bottom(x1, y1, x2, y2):
        return (x1 + x2) / 2, y2
    
    def hong_bao(self):
        buttons = normalize({
            '红包': (198, 550),
            '开': (203, 402),
            '新消息': (338, 590)
        }, self.width, self.height)

        operations = [('新消息', 0.1), ('红包', 0.3), ('开', 0.3)]

        while True:
            for button, delay in operations:
                self.click(buttons[button], pre_delay=delay)
                if self.stopped.is_set():
                    return

    
    def zoom_in_map(self) -> bool:
        self.wait('地图+')
        if not self.match('地图滑片'):
            start = normalize(self.rect_bottom(*self.icons['地图滑片']['rect']), self.width, self.height)
            end = normalize(self.rect_top(*self.icons['地图滑片']['rect']), self.width, self.height)
            if not self.drag(start, [(*end, 3, 0.05, 0.03)]):
                return False
            return self.click_button('地图+', pre_delay=0.05)
        else:
            return True

    def drag_map(self, length: int) -> bool:
        assert length in range(-3, 4) and length != 0
        if length < 0:  # 往右
            start = self.buttons['地图选择1']
            abs_length = abs(length)
            actions = [
                (*self.buttons[f'地图选择{abs_length + 1}'], abs_length * 10, abs_length * 0.1, 0.1),
            ]
        else:  # 往左
            start = self.buttons['地图选择5']
            actions = [
                (*self.buttons[f'地图选择{length}'], length * 10, length * 0.1, 0.1),
            ]
        return self.drag(start, actions)

    def tp_from_map(self, target: int) -> bool:
        # start_time = time.perf_counter()
        for wait_thing, action, args in [
            [0, self.zoom_in_map, ()],
            [0.05, self.drag_map, (target,)],
            [0.05, self.click_button, {'icon': '地图选择1', 'double_up': True}],
            ['地图传送底座', self.click_button, ('地图传送底座', 0.05)],
            [0.05, self.click_button, {'icon': '地图传送门', 'double_up': True}],
            ['确认传送', self.click_button, ('确认传送',)],
        ]:
            try:
                if not self.wait(wait_thing):
                    return False
            except TimeoutError as e:
                raise e
            if isinstance(args, tuple):
                if not action(*args):
                    return False
            else:
                if not action(**args):
                    return False
        # print(f'地图操作耗时：{round(time.perf_counter() - start_time, 1)}s')
        return True

    def gold_monitor(self, timeout: float = 10) -> bool:
        last_gold = self.capture(self.icons['金币（十位）']['rect'], as_numpy=True)
        end_time = time.perf_counter() + timeout
        while time.perf_counter() < end_time:
            if not self.match_icon(self.icons['金币（十位）']['rect'], last_gold, threshold=15):
                # index = uuid.uuid4().hex
                # save_dir = Path('images/test/gold/成功')
                # save_dir.mkdir(parents=True, exist_ok=True)
                # cv2_pil(last_gold).save(f'images/test/gold/成功/{index}-前.png')
                # self.capture(self.icons['金币（十位）']['rect']).save(f'images/test/gold/成功/{index}-后.png')
                return True
            if not self.sleep(0.1):
                return False
        index = uuid.uuid4().hex
        save_dir = Path('images/test/gold/失败')
        save_dir.mkdir(parents=True, exist_ok=True)
        window = self.capture()
        window.save(f'images/test/icon/失败/{index}-全图.png')
        cv2_pil(last_gold).save(f'images/test/gold/失败/{index}-前.png')
        
        window.crop(self.icons['金币（十位）']['rect']).save(f'images/test/gold/失败/{index}-后.png')
        raise TimeoutError('金币监控超时')
    
    def wait(self, x: float | int | str | list[str], timeout: float = 10, threshold: float = 10) -> bool | tuple[bool, list[str]]:
        """ 等待一个事件发生，可以是等待一段时间（x为数字），等待一个图标出现（x为字符串），或者等待多个图标出现（x为字符串列表，返回值会告诉你哪些图标出现了） """
        if isinstance(x, (float, int)):
            return self.sleep(x)
        elif isinstance(x, str):
            if x == '金币':
                try:
                    return self.gold_monitor(timeout=timeout)
                except TimeoutError as e:
                    raise e
            else:
                try:
                    return self.wait_icon(self.icons[x]['rect'], self.icons[x]['cv'], timeout=timeout, threshold=threshold)
                except TimeoutError as e:
                    index = uuid.uuid4().hex
                    save_dir = Path('images/test/icon/失败')
                    save_dir.mkdir(parents=True, exist_ok=True)
                    window = self.capture()
                    window.save(f'images/test/icon/失败/{index}-全图.png')
                    window.crop(self.icons[x]['rect']).save(f'images/test/icon/失败/{index}-截图.png')
                    self.icons[x]['img'].save(f'images/test/icon/失败/{index}-模板.png')
                    raise TimeoutError(f'没等到 {x}')
        elif isinstance(x, list):
            try:
                running, results = self.wait_icons([self.icons[i]['rect'] for i in x], [self.icons[i]['cv'] for i in x], timeout=timeout, threshold=threshold)
                return running, [i for i in x if results[x.index(i)]]
            except TimeoutError as e:
                index = uuid.uuid4().hex
                save_dir = Path('images/test/icon/失败')
                save_dir.mkdir(parents=True, exist_ok=True)
                window = self.capture()
                window.save(f'images/test/icon/失败/{index}-全图.png')
                for i in x:
                    window.crop(self.icons[i]['rect']).save(f'images/test/icon/失败/{index}-{i}-截图.png')
                    self.icons[i]['img'].save(f'images/test/icon/失败/{index}-{i}-模板.png')
                raise TimeoutError(f'没等到 {x}')
        else:
            raise ValueError()
    
    def click_button(self, icon: str,
                    pre_delay: float = 0, post_delay: float = 0,
                    hold_time: float = 0.01,
                    double_up: bool = False) -> bool:
        # print('点击', icon)
        return self.click(self.buttons[icon], pre_delay, post_delay, hold_time, double_up)
        
    
    def match(self, icon: str | list[str],
              target: np.ndarray | list[np.ndarray] | None = None,
              screenshot: np.ndarray | None = None,
              threshold: float = 10) -> bool | list[str]:
        """
        匹配图标，target 和 screenshot 都有的话优先使用 target，target 和 screenshot 都没有的话就截图
        icon: 图标名称
        target: 已经裁剪好的图标区域，如果提供了就用它来匹配
        screenshot: 整张截图，如果提供了就用它来裁剪出图标区域来匹配
        """
        if target is None:
            if screenshot is None:
                screenshot = self.capture(as_numpy=True)
            if isinstance(icon, str):
                target = self.crop(screenshot, self.icons[icon]['rect'])
            elif isinstance(icon, list):
                target = [self.crop(screenshot, self.icons[i]['rect']) for i in icon]
            else:
                raise ValueError(f'无效类型: icon({icon}) 应该是 str 或 list[str]')
        try:
            if isinstance(icon, str):
                return self.match_icon(target, self.icons[icon]['cv'], threshold=threshold)
            elif isinstance(icon, list):
                results = [
                    self.match_icon(t, self.icons[i]['cv'], threshold=threshold)
                    for t, i in zip(target, icon)
                ]
                return [icon[i] for i in range(len(icon)) if results[i]]
        except cv2.error as e:
            print(f'匹配图标失败: {icon}')
            raise e
        
    def teleport(self, left: int, right: int, wait_magnifier: bool = True,
                 timeout_magnifier: float = 10, timeout_operation: float = 3) -> bool:
        if wait_magnifier:
            if not self.wait('传送', timeout=timeout_magnifier):
                return False
            if not self.click_button('传送'):
                return False
        if not self.wait('退出传送', timeout=3, threshold=30):
            return False
        end_time = time.perf_counter() + timeout_operation
        while not self.match(f'左{left}', threshold=30):
            if not self.click_button(f'左{left}', post_delay=0.05):
                return False
            if time.perf_counter() > end_time:
                raise TimeoutError('传送超时（左）')
        # if not self.click_button(f'右{right}', post_delay=0.05):
        #     return False
        # self.sleep(1)
        # window = self.capture()
        # index = time.time()
        # save_dir = Path('images/test/icon/传送界面')
        # save_dir.mkdir(parents=True, exist_ok=True)
        # window.save(f'images/test/icon/传送界面/{index}-全图.png')
        # window.crop(self.icons['退出传送']['rect']).save(f'images/test/icon/传送界面/{index}-退出传送.png')
        # self.icons['退出传送']['img'].save(f'images/test/icon/传送界面/{index}-模板.png')
        
        while self.match('退出传送', threshold=30):
            if not self.click_button(f'右{right}', post_delay=0.05):
                return False
            if time.perf_counter() > end_time:
                raise TimeoutError('传送超时（右）')
        # if left == 5 and right == 1:
        #     window = self.capture()
        #     index = uuid.uuid4().hex
        #     save_dir = Path('images/test/icon/退出传送')
        #     save_dir.mkdir(parents=True, exist_ok=True)
        #     window.save(f'images/test/icon/退出传送/{index}-全图.png')
        #     window.crop(self.icons['退出传送']['rect']).save(f'images/test/icon/退出传送/{index}-截图.png')
        #     self.icons['退出传送']['img'].save(f'images/test/icon/退出传送/{index}-模板.png')
        return True
        
    def move(self, actions: list[tuple[float, float]]) -> bool:
        return self.drag_joystick(self.buttons['轮盘'], actions)
    
    def reset_state(self, timeout = 60) -> bool:
        popup_cases = [
            '退出英雄列表', '退出地图', '退出传送',
            '确认回城', '回城', '放弃',
            '退出训练营', '退出公告'
        ]

        def handle_popups(screenshot):
            for case in popup_cases:
                if self.match(case, screenshot=screenshot):
                    self.click_button(case)
                    return

            if self.match('充值', screenshot=screenshot):
                self.click(self.buttons['点击空白区域关闭界面'])
            elif self.match('充值2', screenshot=screenshot):
                self.click(self.buttons['点击空白区域关闭界面2'])
        
        def try_reset(t):
            end_time = time.perf_counter() + t
            while time.perf_counter() < end_time:
                screenshot = self.capture(as_numpy=True)
                if not self.match('回城', screenshot=screenshot):
                    if self.match('传送', screenshot=screenshot):
                        return self.teleport(5, 1)
                    elif self.match('初始传送', screenshot=screenshot):
                        self.click_button('初始传送')
                        return self.teleport(5, 1, wait_magnifier=False)
                
                handle_popups(screenshot)
                
                if not self.sleep(1):
                    return False
            raise TimeoutError('重置状态超时')
        
        for i in range(3):
            try:
                return try_reset(timeout + i * 60)
            except TimeoutError as e:
                print(f'重置状态超时：{e}，重启')
                if not self.restart():
                    return False
        raise TimeoutError('重置状态失败')
    
    def is_in_city(self) -> bool:
        return not self.match('回城')
    
    def farm_gold(self, actions: list[tuple[int | float | str, Callable, tuple]] = None):        
        self.reset_state()
        count = 0
        ok = 1
        while True:
            start = time.perf_counter()
            for wait_thing, action, args in actions:
                try:
                    if not self.wait(wait_thing):
                        return
                    if action is self.move and self.is_in_city():
                        ok = 0
                        break
                    if not action(*args):
                        return
                except TimeoutError as e:
                    print(f'执行任务时发生超时：{e}，重置状态')
                    self.reset_state()
                    ok = 0
                    break
                        
            if ok:
                count += 1
                print(f't{count}\t{round(time.perf_counter() - start, 1)}s')
            else:
                ok = 1
    
    def farm_gold_without_map(self):
        actions = [
            # [0, self.teleport, (3, 3)],
            # ['传送', self.move, ([(20, 3)],)],
            # ['金币', self.click_button, ('回城',)],
            
            [0, self.teleport, (3, 1)],
            ['传送', self.move, ([(340, 2), (235, 3.6)],)],
            ['金币', self.move, ([(275, 7.2)],)],
            ['金币', self.click_button, ('回城',)],

            [0, self.teleport, (2, 1)],
            ['传送', self.move, ([(10, 2)],)],
            ['金币', self.move, ([(190, 1.4)],)],
            [0, self.click_button, ('传送2', 0.05)],

            [0, self.teleport, (5, 1, False)],
        ]
        
        self.farm_gold(actions)
    
    def farm_gold_with_map(self):
        actions = [
            
            [0, self.teleport, (3, 3)],
            ['传送', self.move, ([(20, 3)],)],
            # ['金币', self.click_button, ('地图1', )],.
            [0, self.click_button, ('地图1', )],
            [0, self.tp_from_map, (-2,)],
            
            # [0, self.teleport, (3, 1)],
            ['传送', self.move, ([(340, 1.9), (235, 3.6)],)],
            ['金币', self.move, ([(275, 7.2)],)],
            
            # ['金币', self.click_button, ('地图1', )],
            [0, self.click_button, ('地图1', )],
            [0, self.tp_from_map, (-1,)],
            
            ['传送', self.move, ([(10, 2)],)],
            ['金币', self.move, ([(190, 1.4)],)],
            [0, self.click_button, ('传送2', 0.05)],
            [0, self.teleport, (5, 1, False)],
        ]

        self.farm_gold(actions)

    def restart(self, timeout: float = 20.) -> bool:
        start_time = time.perf_counter()
        while not self.match('重启'):
            if time.perf_counter() - start_time > timeout:
                raise TimeoutError('重启超时')
            if not self.click_button('选项', post_delay=1):
                return False
        while self.match('重启'):
            if time.perf_counter() - start_time > timeout:
                raise TimeoutError('重启超时')
            if not self.click_button('重启', post_delay=5):
                return False
        return True
        
        
    def triple_pull(self, characters: list[str]) -> bool:
        """ 有优先级0 或 优先级1抽中概率高于25% """
        card_weights = {
            '红': 1 / 10,
            '金': 1 / 9,
            '紫': 1 / 6,
            '蓝': 1 / 3,
            '白': 1
        }
        total_weight = 0
        target_weight = 0
        weights = []
        triple = False
        for character in characters:
            detail = self.card_detail.get(character)
            if not detail:
                print(f'未知角色：{character}')
                exit()

            # 优先级0直接三倍抽
            if detail['优先级'] == 0:
                if not triple:
                    triple = True

            weight = card_weights.get(detail['品质'], 0)
            weights.append((character, weight))
            total_weight += weight
            if detail['优先级'] <= 1:
                target_weight += weight

        probs = [(character, weight / total_weight if total_weight > 0 else 0) for character, weight in weights]
        print('\t'.join([f'{character}: {prob:.2%}' for character, prob in probs]))
        
        prob = target_weight / total_weight if total_weight > 0 else 0
        if prob >= 0.25:
            triple = True

        if triple:
            print('三倍抽')
        return triple
    
    def recognize_cards(self) -> list[str]:
        save_dir = Path('images/招募(待定)')
        save_dir.mkdir(parents=True, exist_ok=True)
        results = self.recognize_characters(list(self.pool_rects.values()), self.characters, threshold=0.6)
        cards = [card for card, confidence in results if card]
        for where, (card, confidence) in zip(list(self.pool_rects.keys()), results):
            if card:
                name, status = card.split('-')[:2]
                print(f'{name}({status})', end='\t')
                if confidence > 0.8:
                    pass
                else:
                    self.capture(self.denormalize(self.pool_rects[where])).save(save_dir / f'{name}-{status}-{uuid.uuid4().hex}.png')
            else:
                print('不认识', end='\t')
                self.capture(self.denormalize(self.pool_rects[where])).save(save_dir / f'未知-未知-{uuid.uuid4().hex}.png')
                exit()
        print()
        return cards
        
    
    def pull_once(self, threshold_icon: float = 5.0) -> bool:
        running, icons = self.wait(['金币抽卡(1倍)', '金币抽卡(2倍)', '金币抽卡(3倍)', '绿钻抽卡(1倍)', '绿钻抽卡(3倍)', '放弃抽卡确认'], threshold=threshold_icon)
        if not running:
            return False
        self.sleep(0.5)
        if '放弃抽卡确认' in icons:
            if self.match('今日不再弹框提示(未选)', threshold=threshold_icon):
                self.click_button('今日不再弹框提示(未选)', post_delay=0.1)
            self.click_button('放弃抽卡确认', post_delay=0.5)
            return True
        elif '绿钻抽卡(1倍)' in icons or '绿钻抽卡(3倍)' in icons:
            cards = self.recognize_cards()
            print('放弃抽卡')
            print()
            while any(self.match(['绿钻抽卡(1倍)', '绿钻抽卡(3倍)'], threshold=threshold_icon)):
                if not self.click_button('放弃抽卡', post_delay=0.5):
                    return False
            return True
        elif '金币抽卡(3倍)' in icons or '金币抽卡(2倍)' in icons:
            while not self.match('金币抽卡(1倍)', threshold=threshold_icon):
                if not self.click_button('抽卡倍率-', post_delay=0.5):
                    return False
        
        cards = self.recognize_cards()

        if self.triple_pull([card.split('-')[0] for card in cards]):
            while not self.match('金币抽卡(3倍)', threshold=threshold_icon):
                if not self.click_button('抽卡倍率++', post_delay=0.5):
                    return False
        
        print('抽卡')
        print()
        self.click_button('抽卡', post_delay=2)
        return True
        
    def pull(self, times: int = 10000):
        for _ in range(times):
            if not self.pull_once():
                return
            
    def set_window(self) -> str:
        if self.is_visible:
            self.hide_window()
            return '显示'
        else:
            self.restore_window()
            return '隐藏'
    
    # =============================
    # 图标管理窗口
    # =============================
    def open_icon_manager(self):
        manager = tk.Toplevel()
        manager.title("图标管理")
        manager.geometry("400x600")

        if not self.icons:
            self.icons = json.load(open(self.icons_config_path, encoding='utf-8'))

        # ===== Canvas + Scrollbar =====
        container = tk.Frame(manager)
        container.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(container)
        scrollbar = tk.Scrollbar(container, orient="vertical", command=canvas.yview)

        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-1*(e.delta/120)), "units"))

        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 真正放内容的 Frame
        self.icon_frame = tk.Frame(canvas)

        canvas.create_window((0, 0), window=self.icon_frame, anchor="nw")

        # 更新滚动区域
        def on_configure(event):
            canvas.configure(scrollregion=canvas.bbox("all"))

        self.icon_frame.bind("<Configure>", on_configure)

        # 加载图标列表
        self.refresh_icon_list(self.icon_frame)

        tk.Button(
            manager,
            text="添加新图标",
            bg="lightblue",
            command=lambda: self.open_capture_window(None)
        ).pack(pady=10)

    # =============================
    # 截图窗口
    # =============================
    def open_capture_window(self, icon_name=None):
        capture_win = tk.Toplevel()
        capture_win.title("框选目标图标")
        capture_win.geometry("900x1200")

        # 获取当前游戏截图
        screenshot = self.capture()
        screenshot_np = np.array(screenshot)

        img_tk = ImageTk.PhotoImage(screenshot)

        canvas = tk.Canvas(capture_win, width=screenshot.width, height=screenshot.height)
        canvas.pack()
        canvas.image = img_tk
        canvas.create_image(0, 0, anchor=tk.NW, image=img_tk)

        start_x = start_y = 0
        rect = None
        selected_region = {}

        def on_mouse_down(event):
            nonlocal start_x, start_y, rect
            start_x, start_y = event.x, event.y
            rect = canvas.create_rectangle(start_x, start_y, start_x, start_y, outline="red", width=2)

        def on_mouse_drag(event):
            canvas.coords(rect, start_x, start_y, event.x, event.y)

        def on_mouse_up(event):
            x1 = min(start_x, event.x)
            y1 = min(start_y, event.y)
            x2 = max(start_x, event.x)
            y2 = max(start_y, event.y)

            selected_region["bbox"] = (x1, y1, x2, y2)

        canvas.bind("<ButtonPress-1>", on_mouse_down)
        canvas.bind("<B1-Motion>", on_mouse_drag)
        canvas.bind("<ButtonRelease-1>", on_mouse_up)

        # 添加按钮
        def save_icon():
            if "bbox" not in selected_region:
                messagebox.showwarning("提示", "请先框选区域")
                return

            x1, y1, x2, y2 = selected_region["bbox"]
            cropped = screenshot.crop((x1, y1, x2, y2))

            icon_dir = Path("images/icon")
            icon_dir.mkdir(parents=True, exist_ok=True)

            if icon_name is None:
                name = simpledialog.askstring("输入名称", "请输入图标名称:")
            else:
                name = icon_name

            if not name:
                return

            save_path = icon_dir / f"{name}.png"
            self.icons[name] = {
                'rect': (x1, y1, x2, y2),
                'path': str(save_path),
                'img': cropped,
                'cv': pil_cv2(cropped),
            }
            self.buttons[name] = normalize(self.rect_center(x1, y1, x2, y2), self.width, self.height)
            cropped.save(save_path)
            json.dump({icon: {'rect': self.icons[icon]['rect'], 'path': self.icons[icon]['path']} for icon in self.icons}, open(self.icons_config_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=4)
            json.dump(self.buttons, open(self.buttons_config_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=4)
            messagebox.showinfo("成功", f"图标已保存：{save_path}")
            self.refresh_icon_list(self.icon_frame)
            capture_win.destroy()

        tk.Button(capture_win, text="添加", bg="lightgreen", command=save_icon).pack(pady=10)

    
    def refresh_icon_list(self, frame):
        for widget in frame.winfo_children():
            widget.destroy()

        for icon in self.icons:
            icon_path = Path(self.icons[icon]['path'])
            name = icon_path.stem

            row = tk.Frame(frame)
            row.pack(fill=tk.X, pady=5)

            tk.Label(row, text=name, width=15).pack(side=tk.LEFT)

            if icon_path.is_file():
                status = "可用"
                color = "green"
            else:
                status = "损坏"
                color = "red"

            tk.Label(row, text=status, fg=color, width=8).pack(side=tk.LEFT)

            tk.Button(
                row,
                text="重新截取",
                command=lambda n=name: self.open_capture_window(n)
            ).pack(side=tk.RIGHT)
    
    def set_hwnd(self):
        self.hwnd = self.get_hwnd(self.window_name)

    def do_task(self, task: str):
        if not self.window_exists():
            self.set_window()
        if self.get_window_size() != (567, 1064):
            self.set_window_size(567, 1064)
        if not self.window_exists():
            self.set_hwnd()
        return self.funcs[task]()

    def test(self):
        actions = [
            (*normalize((212, 627), self.width, self.height), 10, 0.1, 5),
        ]
        self.drag(self.buttons['轮盘'], actions)
        self.sleep(10)
    
    def image_namer(self):
        ImageNamer()

class ImageNamer:
    def __init__(self, debug=False):
        self.debug = debug
        self.root = tk.Toplevel()
        self.root.title("图片命名工具")
        self.root.geometry("300x300")

        self.image_dir = Path('images/招募(待定)')
        self.save_dir = Path('images/招募')
        self.files: list[Path] = []
        for file_path in self.image_dir.rglob('*'):
            if file_path.is_file() and len(file_path.stem) > 10:
                self.files.append(file_path)
        self.files = sorted(self.files, reverse=True)

        self.image_path: Path | None = None


        # ---------------- 图片显示 ----------------
        self.image_label = tk.Label(self.root)
        self.image_label.grid(row=0, column=0, columnspan=2, pady=10)

        # ---------------- 角色名 ----------------
        tk.Label(self.root, text="角色名:").grid(row=1, column=0, sticky="e")
        self.character_var = tk.StringVar()
        self.character_entry = tk.Entry(self.root, textvariable=self.character_var)
        self.character_entry.grid(row=1, column=0, columnspan=2)

        # ---------------- 状态 ----------------

        self.status_var = tk.StringVar(value="待抽")
        statuses = ["待抽", "未中", "已中"]

        status_frame = tk.Frame(self.root)
        status_frame.grid(row=2, column=0, columnspan=2, sticky="w")

        for st in statuses:
            tk.Radiobutton(
                status_frame,
                text=st,
                variable=self.status_var,
                value=st
            ).pack(side="left", padx=20)

        # ---------------- 按钮 ----------------

        tk.Button(self.root, text="保存", command=self.save_file).grid(row=3, column=0, columnspan=2, pady=10)

        # ---------------- 结果显示 ----------------
        self.result_label = tk.Label(self.root, text="", fg="blue")
        self.result_label.grid(row=4, column=0, columnspan=2)

        # 首次选中图片
        self.next_image()

    def next_image(self):
        if not self.files:
            self.result_label.config(text="已处理完所有图片")
            self.image_label.config(image="")
            self.image_path = None
            self.character_var.set('')
            self.status_var.set('')
            return

        self.image_path = self.files.pop()
        character, status, _ = self.image_path.stem.split('-')
        if character == '未知':
            self.character_var.set('')
            self.status_var.set('待抽')
        else:
            self.character_var.set(character)
            self.status_var.set(status)

        # 显示图片
        self.img = Image.open(self.image_path)
        # img.thumbnail(img.size)  # 限制显示尺寸
        self.tk_img = ImageTk.PhotoImage(self.img)

        # 关键：真正显示到Label
        self.image_label.config(image=self.tk_img)

    def save_file(self):
        if not self.image_path:
            self.result_label.config(text="没有图片！")
            return
        if not self.character_var.get():
            self.result_label.config(text="请输入名称！")
            return

        file_name = self.save_dir / self.character_var.get() / self.status_var.get() / f'{uuid.uuid4().hex}{self.image_path.suffix}'
        # print('保存路径：', file_name)
        file_name.parent.mkdir(parents=True, exist_ok=True)
        self.image_path.rename(file_name)
        self.next_image()