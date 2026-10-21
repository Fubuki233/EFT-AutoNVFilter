# EFT 自动亮度调节系统

基于深度学习的《逃离塔科夫》自动亮度调节系统。

## 项目结构

```
EFT-AutoNVFilter/
├── NV-API/                      # NVIDIA API 和 Gamma 控制
│   ├── nvidia_color_control.py  # NVIDIA 数字振动控制
│   ├── gamma_control.py         # Gamma Ramp 亮度/对比度控制
│   └── unified_color_control.py # 统一颜色控制接口
│
├── auto-brightness/             # 自动亮度调节系统
│   ├── capture/                 # 数据采集
│   │   ├── screen_capture.py   # 屏幕截图工具
│   │   └── scene_detector.py   # 场景变化检测
│   │
│   ├── annotation/              # 数据标注
│   │   ├── scene_labeler.py    # Gradio 场景标注界面
│   │   └── brightness_labeler.py # Gradio 亮度参数标注界面
│   │
│   ├── data/                    # 数据存储
│   │   ├── raw_images/          # 原始截图
│   │   ├── processed/           # 伽马变换后的图片
│   │   ├── annotations.json     # 标注数据
│   │   └── dataset.csv          # 训练数据集
│   │
│   ├── models/                  # 模型训练
│   │   ├── brightness_model.py  # 亮度推荐模型
│   │   ├── train.py             # 训练脚本
│   │   └── inference.py         # 推理脚本
│   │
│   └── config.py                # 配置文件
│
└── README.md
```

## 功能模块

### 1. 数据采集 (capture/)
- **自动截图**: 定时捕获游戏画面
- **场景变化检测**: 基于直方图差异避免重复采样
- **智能采样**: 只在场景显著变化时保存

### 2. 数据标注 (annotation/)
- **场景分类**: Gradio 界面标注白天/黑夜/室内
- **亮度参数**: 对比5种gamma值，选择最佳参数

### 3. 模型训练 (models/)
- **特征提取**: CNN/ViT提取图像特征
- **场景分类**: 预测场景类型
- **参数回归**: 推荐最佳gamma值

### 4. 实时应用
- **场景识别**: 实时识别当前游戏场景
- **自动调整**: 根据预测结果自动调整显示参数

## 快速开始

### 安装依赖
```bash
pip install -r requirements.txt
```

### 1. 数据采集
```bash
python auto-brightness/capture/screen_capture.py
```

### 2. 场景标注
```bash
python auto-brightness/annotation/scene_labeler.py
```

### 3. 亮度参数标注
```bash
python auto-brightness/annotation/brightness_labeler.py
```

### 4. 模型训练
```bash
python auto-brightness/models/train.py
```

### 5. 实时应用
```bash
python auto-brightness/models/inference.py
```

## 技术栈

- **屏幕捕获**: mss, PIL
- **场景检测**: OpenCV, numpy
- **标注界面**: Gradio
- **深度学习**: PyTorch
- **图像处理**: OpenCV, PIL
- **显示控制**: Windows GDI (Gamma Ramp)

## 工作流程

1. **采集阶段** (1-2周)
   - 运行截图工具，采集1000+张不同场景的图片
   - 场景变化检测确保样本多样性

2. **标注阶段** (1周)
   - 场景分类标注 (白天/黑夜/室内)
   - 亮度参数标注 (选择最佳gamma值)

3. **训练阶段** (2-3天)
   - 数据预处理和增强
   - 模型训练和验证
   - 超参数调优

4. **部署阶段**
   - 实时场景识别
   - 自动调整显示参数
   - 性能优化

## 配置文件示例

```python
# config.py
CAPTURE_INTERVAL = 5  # 截图间隔（秒）
SCENE_THRESHOLD = 0.15  # 场景变化阈值
GAMMA_VALUES = [0.8, 1.0, 1.2, 1.5, 2.0]
SCENES = ['day', 'night', 'indoor']
```

## 数据格式

### annotations.json
```json
{
  "001": {
    "filename": "raw_20250101_120530.png",
    "scene": "day",
    "brightness_param": "gamma_1.2",
    "timestamp": "2025-01-01 12:05:30"
  }
}
```

## 注意事项

1. **管理员权限**: Gamma调整需要管理员权限
2. **游戏窗口**: 确保游戏在前台或使用窗口模式
3. **性能影响**: 实时推理保持60FPS需要优化
4. **数据隐私**: 不要分享包含个人信息的截图

## 未来扩展

- [ ] 支持更多场景类型（雨天、雾天等）
- [ ] 多显示器支持
- [ ] 自定义场景预设
- [ ] 云端标注平台
- [ ] 模型轻量化（移动端部署）