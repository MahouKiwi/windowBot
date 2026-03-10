from pathlib import Path
import threading
import uuid
import json
from format import normalize, denormalize
from bailian import BaiLian


def t1():
    characters_dir = Path(r'D:\file\code\python\百炼\images\抽卡\角色')
    for character_dir in characters_dir.iterdir():
        if character_dir.is_dir():
            for image_file in character_dir.iterdir():
                if image_file.is_file():
                    status = image_file.stem.split('-')[1]
                    if status == '等抽':
                        new_status = '待抽'
                    elif status == '没中':
                        new_status = '未中'
                    elif status == '抽中':
                        new_status = '已中'
                    new_path = character_dir / new_status / f'{uuid.uuid4().hex}.png'
                    new_path.parent.mkdir(parents=True, exist_ok=True)
                    image_file.rename(new_path)

def t2():
    rects = normalize({
        '左': (52, 324, 128, 440),
        '中': (162, 353, 238, 469),
        '右': (278, 324, 354, 440)
    }, 403, 784)
    save_path = Path('configs/pool_rects.json')
    save_path.parent.mkdir(parents=True, exist_ok=True)
    with save_path.open('w', encoding='utf-8') as f:
        json.dump(rects, f, ensure_ascii=False, indent=4)

def t3():
    save_path = Path('configs/pool_rects.json')
    rects = normalize({
        '左': [73, 420, 180, 577],
        '中': [228, 459, 335, 616],
        '右': [391, 420, 498, 577]
    }, 567, 1064)
    
    with save_path.open('w', encoding='utf-8') as f:
        json.dump(rects, f, ensure_ascii=False, indent=4)

def t4():
    cards = {}
    cards_dir = Path('images/招募')
    for card in cards_dir.iterdir():
        if card.is_dir():
            cards[card.name] = {'品质': '蓝', '优先级': 2}
    json.dump(cards, open('configs/cards.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=4)

def t5():
    stopped = threading.Event()
    stopped.set()
    bl = BaiLian(stopped)
    for i in range(10):
        if bl.match('金币抽卡(3倍)', threshold=i + 1):
            print(f'阈值{i + 1}：匹配成功')

if __name__ == '__main__':
    t5()