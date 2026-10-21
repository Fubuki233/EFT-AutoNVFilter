# EFT 自动亮度调节系统 - 快速开始指南

## 📋 准备工作

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 了解项目结构

```
auto-brightness/
├── capture/              # 数据采集
│   ├── screen_capture.py
│   └── scene_detector.py
├── annotation/           # 数据标注
│   ├── scene_labeler.py
│   └── brightness_labeler.py
├── models/               # 模型训练
│   └── brightness_model.py
└── data/                 # 数据存储
    ├── raw_images/       # 原始截图
    ├── processed/        # 处理后的图片
    └── annotations.json  # 标注数据
```

---

## 🎯 完整工作流程

### 第1步: 数据采集 (1-2周)

#### 方法1: 实时截图工具

```bash
cd auto-brightness
python capture/screen_capture.py --interval 5 --threshold 0.15
```

**参数说明:**
- `--interval`: 截图间隔（秒），默认5秒
- `--threshold`: 场景变化阈值（0-1），默认0.15
- `--duration`: 运行时长（秒），不指定则无限运行

**使用技巧:**
1. 启动《逃离塔科夫》游戏
2. 运行截图工具
3. 正常游玩，工具会自动检测场景变化并截图
4. 尽量覆盖不同时间段（白天/黑夜）和场景（室外/室内）
5. 目标：采集1000+张不同场景的图片

**停止采集:**
- 按 `Ctrl+C` 停止
- 统计信息会自动保存到 `data/raw_images/capture_stats.json`

#### 方法2: 从视频提取帧（推荐）

如果您已经录制了游戏视频，可以直接从视频中提取关键帧：

```bash
# 从单个视频提取
python capture/video_frame_extractor.py 游戏录像.mp4

# 从多个视频批量提取
python capture/video_frame_extractor.py video1.mp4 video2.mp4 video3.mp4

# 只提取前200帧（快速测试）
python capture/video_frame_extractor.py 游戏录像.mp4 --max-frames 200

# 提取特定时间段（从30秒到120秒）
python capture/video_frame_extractor.py 游戏录像.mp4 --start 30 --end 120

# 每5帧检查一次（加快速度）
python capture/video_frame_extractor.py 游戏录像.mp4 --skip 4
```

**参数说明:**
- `--output`: 输出目录
- `--threshold`: 场景变化阈值（0-1），默认0.15
- `--skip`: 跳帧数，每N帧检查一次（默认1）
- `--max-frames`: 最大提取帧数
- `--start`: 开始时间（秒）
- `--end`: 结束时间（秒）

**视频提取优势:**
- 📹 可以使用现有的游戏录像（OBS、ShadowPlay等）
- ⚡ 比实时截图快得多
- 🎯 可以精确控制提取的时间段
- 📊 批量处理多个视频

**使用技巧:**
1. 录制不同时段和地图的游戏视频
2. 使用视频提取工具批量提取关键帧
3. 自动过滤相似场景，只保留有变化的帧
4. 建议每个视频提取100-200帧

---

### 第2步: 场景标注（自动完成）

#### 整理图片到文件夹

将采集的图片按场景分类到对应文件夹：

```bash
data/raw_images/
├── day/       # 白天场景图片
├── night/     # 黑夜场景图片
└── indoor/    # 室内场景图片（或 room/）
```

#### 运行自动标注

```bash
python annotation/scene_labeler.py
```

- 点击"重新扫描文件夹"按钮
- 工具会自动根据文件夹名称标注场景
- 100%自动完成，无需手动标注！

---

### 第3步: 模型训练

#### 训练场景分类模型

```bash
cd auto-brightness
python models/train.py --epochs 30 --batch-size 32 --lr 0.001
```

**参数说明:**
- `--epochs`: 训练轮数（默认30）
- `--batch-size`: 批次大小（默认32）
- `--lr`: 学习率（默认0.001）
- `--backbone`: 骨干网络（默认resnet50，可选resnet18/resnet34/efficientnet_b0等）
- `--num-workers`: 数据加载线程数（默认4）

**训练过程:**
1. 自动划分训练集(80%)和验证集(20%)
2. 使用预训练的ResNet50骨干网络
3. 自动保存最佳模型到 `models/checkpoints/best_scene_classifier.pth`
4. 实时显示训练和验证准确率

**预期效果:**
- 训练时间: 约10-30分钟（取决于数据量和硬件）
- 验证准确率: 通常 > 95%（室内/白天场景区分）

---

### 第4步: 测试模型

#### 单张图片推理

```bash
python models/inference.py path/to/image.png
```

输出示例：
```
============================================================
预测结果
============================================================
场景: day
置信度: 98.45%

各场景概率:
  day: 98.45%
  indoor: 1.55%
============================================================
```

---

### 第5步: 实时应用（开发中）

使用训练好的模型实时调整游戏亮度参数。

```bash
python models/real_time_inference.py
```

---

### Q1.5: 视频提取支持哪些格式？
**A:** 支持所有OpenCV支持的格式，包括：
- MP4, AVI, MKV, MOV, WMV, FLV 等
- 建议使用 MP4 或 MKV 格式

**功能:**
1. 实时捕获游戏画面
2. 使用模型预测最佳场景和gamma值
3. 自动调整显示器gamma参数
4. 显示预测置信度和调整历史

**注意事项:**
- 需要管理员权限（调整gamma需要）
- 确保游戏在前台或窗口模式
- 可以按 `Ctrl+C` 停止

---

## 📊 查看标注进度

### 检查统计信息

```python
import json

# 加载标注数据
with open('data/annotations.json', 'r') as f:
    annotations = json.load(f)

# 统计
total = len(annotations)
scene_labeled = sum(1 for a in annotations.values() if 'scene' in a)
brightness_labeled = sum(1 for a in annotations.values() if 'brightness_param' in a)

print(f"总图片数: {total}")
print(f"已标注场景: {scene_labeled} ({scene_labeled/total*100:.1f}%)")
print(f"已标注亮度: {brightness_labeled} ({brightness_labeled/total*100:.1f}%)")
```

---

## 🔧 常见问题

### Q1: 截图工具没有保存图片
**A:** 检查场景变化阈值是否太高，尝试降低 `--threshold` 参数

### Q2: Gradio界面打不开
**A:** 
1. 确认已安装gradio: `pip install gradio`
2. 检查端口是否被占用
3. 尝试使用不同端口: 修改config.py中的`GRADIO_SERVER_PORT`

### Q3: 训练时显存不足
**A:**
1. 减小batch size: `--batch-size 16`
2. 使用更小的模型: `--model efficientnet_b0`
3. 减小图片尺寸（修改config.py中的IMAGE_SIZE）

### Q4: Gamma调整需要管理员权限
**A:** 右键点击命令提示符/PowerShell，选择"以管理员身份运行"

---

## 💡 最佳实践

### 数据采集
- **多样性**: 确保采集不同地图、时间、天气的场景
- **质量**: 避免截图菜单、死亡画面等无效场景
- **数量**: 建议至少1000张图片，每个场景类型至少300张

### 标注质量
- **一致性**: 使用相同的标准进行标注
- **专注度**: 避免疲劳标注，建议每次标注30分钟后休息
- **复查**: 标注完成后，抽查10%进行质量检查

### 模型训练
- **数据平衡**: 确保三种场景的数据量相近
- **超参数**: 初始使用默认参数，根据验证集调整
- **早停**: 使用early stopping避免过拟合

---

## 📈 预期时间表

| 阶段 | 任务 | 预计时间 | 输出 |
|------|------|----------|------|
| 1 | 数据采集 | 1-2周 | 1000+张截图 |
| 2 | 场景标注 | 3-5天 | 场景分类标签 |
| 3 | 亮度标注 | 3-5天 | Gamma参数标签 |
| 4 | 模型训练 | 2-3天 | 训练好的模型 |
| 5 | 测试部署 | 1天 | 可用的系统 |

**总计**: 约2-3周完成整个项目
选择一种方式开始第一步吧！

**选项A: 从视频提取（推荐，更快）**
```bash
# 如果有游戏录像
python auto-brightness/capture/video_frame_extractor.py 你的游戏录像.mp4
```

**选项B: 实时截图**
```bash
# 边玩边采集
现在你已经了解完整流程，开始第一步吧！

```bash
# 1. 启动游戏
# 2. 开始采集数据
python auto-brightness/capture/screen_capture.py
```

祝你好运，祝你在塔科夫中大杀四方！🎯
