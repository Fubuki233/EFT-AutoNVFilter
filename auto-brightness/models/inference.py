"""
场景分类推理脚本
使用训练好的模型对新图片进行场景分类
"""

import os
import sys
import torch
from torchvision import transforms
from PIL import Image
import argparse

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import IMAGE_SIZE
from models.brightness_model import BrightnessRecommendationModel


def load_model(checkpoint_path: str, device):
    """加载训练好的模型"""
    checkpoint = torch.load(checkpoint_path, map_location=device)
    
    num_scenes = len(checkpoint['scenes'])
    model = BrightnessRecommendationModel(num_scenes=num_scenes, pretrained=False)
    model.load_state_dict(checkpoint['model_state_dict'])
    model.to(device)
    model.eval()
    
    return model, checkpoint['idx_to_scene'], checkpoint['scenes']


def predict_scene(model, image_path: str, idx_to_scene, device):
    """预测单张图片的场景"""
    # 加载图片
    image = Image.open(image_path).convert('RGB')
    
    # 预处理
    transform = transforms.Compose([
        transforms.Resize(IMAGE_SIZE),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])
    
    image_tensor = transform(image).unsqueeze(0).to(device)
    
    # 预测
    with torch.no_grad():
        scene_logits, _, _ = model(image_tensor)
        probs = torch.softmax(scene_logits, dim=1)
        confidence, predicted = probs.max(1)
    
    scene = idx_to_scene[predicted.item()]
    confidence_pct = confidence.item() * 100
    
    # 获取所有类别的概率
    all_probs = {}
    for idx, prob in enumerate(probs[0]):
        all_probs[idx_to_scene[idx]] = prob.item() * 100
    
    return scene, confidence_pct, all_probs


def main():
    parser = argparse.ArgumentParser(description='场景分类推理')
    parser.add_argument('image', type=str, help='图片路径')
    parser.add_argument('--checkpoint', type=str, 
                       default='models/checkpoints/best_scene_classifier.pth',
                       help='模型检查点路径')
    args = parser.parse_args()
    
    # 设置设备
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"使用设备: {device}")
    
    # 加载模型
    print(f"加载模型: {args.checkpoint}")
    model, idx_to_scene, scenes = load_model(args.checkpoint, device)
    print(f"支持的场景: {scenes}\n")
    
    # 预测
    print(f"预测图片: {args.image}")
    scene, confidence, all_probs = predict_scene(model, args.image, idx_to_scene, device)
    
    # 显示结果
    print(f"\n{'='*60}")
    print(f"预测结果")
    print(f"{'='*60}")
    print(f"场景: {scene}")
    print(f"置信度: {confidence:.2f}%")
    print(f"\n各场景概率:")
    for scene_name, prob in sorted(all_probs.items(), key=lambda x: x[1], reverse=True):
        print(f"  {scene_name}: {prob:.2f}%")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
