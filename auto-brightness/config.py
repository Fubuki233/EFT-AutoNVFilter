"""
配置文件
"""

import os

# 项目根目录
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'auto-brightness', 'data')

# 数据采集配置
CAPTURE_INTERVAL = 5  # 截图间隔（秒）
SCENE_CHANGE_THRESHOLD = 0.15  # 场景变化阈值（0-1）
MIN_BRIGHTNESS_DIFF = 10  # 最小亮度差异
CAPTURE_QUALITY = 95  # JPEG质量

# 数据路径
RAW_IMAGES_DIR = os.path.join(DATA_DIR, 'raw_images')
PROCESSED_DIR = os.path.join(DATA_DIR, 'processed')
ANNOTATIONS_FILE = os.path.join(DATA_DIR, 'annotations.json')
DATASET_CSV = os.path.join(DATA_DIR, 'dataset.csv')

# 场景类型
SCENES = ['day', 'night', 'indoor']

# Gamma参数
GAMMA_VALUES = [0.8, 1.0, 1.2, 1.5, 2.0]

# 图像处理
IMAGE_SIZE = (224, 224)  # 模型输入尺寸
THUMBNAIL_SIZE = (400, 225)  # 缩略图尺寸

# 模型配置
MODEL_NAME = 'resnet50'  # resnet50, efficientnet, vit
BATCH_SIZE = 32
LEARNING_RATE = 0.001
NUM_EPOCHS = 50
TRAIN_SPLIT = 0.8
VAL_SPLIT = 0.1
TEST_SPLIT = 0.1

# Gradio配置
GRADIO_SERVER_NAME = "127.0.0.1"
GRADIO_SERVER_PORT = 7860
GRADIO_SHARE = False

# 游戏窗口名称（用于窗口捕获）
GAME_WINDOW_NAMES = [
    "EscapeFromTarkov",
    "Escape from Tarkov",
    "塔科夫"
]

# 确保目录存在
os.makedirs(RAW_IMAGES_DIR, exist_ok=True)
os.makedirs(PROCESSED_DIR, exist_ok=True)
