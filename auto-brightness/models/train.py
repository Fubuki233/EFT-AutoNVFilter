"""
场景分类模型训练脚本
训练模型区分 indoor 和 day 场景
"""

import os
import sys
import json
from pathlib import Path
import argparse
from typing import Dict, List, Tuple

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms
from PIL import Image
import numpy as np
from tqdm import tqdm

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import ANNOTATIONS_FILE, IMAGE_SIZE
from models.brightness_model import BrightnessRecommendationModel


class SceneDataset(Dataset):
    """场景分类数据集"""
    
    def __init__(self, annotations: Dict, scene_to_idx: Dict, transform=None):
        """
        初始化数据集
        
        参数:
            annotations: 标注数据字典
            scene_to_idx: 场景到索引的映射
            transform: 数据增强
        """
        self.data = []
        self.scene_to_idx = scene_to_idx
        self.transform = transform
        
        # 过滤出有场景标注的数据
        for image_id, anno in annotations.items():
            if 'scene' in anno and 'filepath' in anno:
                scene = anno['scene']
                if scene in scene_to_idx:
                    filepath = anno['filepath']
                    if os.path.exists(filepath):
                        self.data.append({
                            'filepath': filepath,
                            'scene': scene,
                            'scene_idx': scene_to_idx[scene]
                        })
        
        print(f"数据集大小: {len(self.data)}")
    
    def __len__(self):
        return len(self.data)
    
    def __getitem__(self, idx):
        item = self.data[idx]
        
        # 加载图片
        image = Image.open(item['filepath']).convert('RGB')
        
        # 数据增强
        if self.transform:
            image = self.transform(image)
        
        return {
            'image': image,
            'scene': item['scene_idx']
        }


def create_dataloaders(
    annotations: Dict,
    scene_to_idx: Dict,
    batch_size: int = 32,
    train_ratio: float = 0.8,
    num_workers: int = 4
) -> Tuple[DataLoader, DataLoader]:
    """
    创建训练和验证数据加载器
    
    参数:
        annotations: 标注数据
        scene_to_idx: 场景索引映射
        batch_size: 批次大小
        train_ratio: 训练集比例
        num_workers: 数据加载线程数
    
    返回:
        train_loader, val_loader
    """
    # 训练集数据增强
    train_transform = transforms.Compose([
        transforms.Resize(IMAGE_SIZE),  # 修复: 使用单个值而不是元组
        transforms.RandomHorizontalFlip(),
        transforms.RandomRotation(10),
        transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])
    
    # 验证集不做数据增强
    val_transform = transforms.Compose([
        transforms.Resize(IMAGE_SIZE),  # 修复: 使用单个值而不是元组
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])
    
    # 创建完整数据集
    full_dataset = SceneDataset(annotations, scene_to_idx, train_transform)
    
    # 划分训练集和验证集
    total_size = len(full_dataset)
    train_size = int(total_size * train_ratio)
    val_size = total_size - train_size
    
    # 随机划分
    indices = torch.randperm(total_size).tolist()
    train_indices = indices[:train_size]
    val_indices = indices[train_size:]
    
    # 创建子集
    train_dataset = torch.utils.data.Subset(full_dataset, train_indices)
    val_dataset_temp = torch.utils.data.Subset(full_dataset, val_indices)
    
    # 验证集使用不同的transform
    val_dataset = SceneDataset(annotations, scene_to_idx, val_transform)
    val_dataset.data = [val_dataset.data[i] for i in val_indices]
    
    # 创建数据加载器
    train_loader = DataLoader(
        train_dataset,
        batch_size=batch_size,
        shuffle=True,
        num_workers=num_workers,
        pin_memory=True
    )
    
    val_loader = DataLoader(
        val_dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=True
    )
    
    print(f"训练集: {len(train_dataset)} 张")
    print(f"验证集: {len(val_dataset)} 张")
    
    return train_loader, val_loader


def train_epoch(model, dataloader, criterion, optimizer, device):
    """训练一个epoch"""
    model.train()
    
    total_loss = 0
    correct = 0
    total = 0
    
    pbar = tqdm(dataloader, desc="训练")
    for batch in pbar:
        images = batch['image'].to(device)
        labels = batch['scene'].to(device)
        
        # 前向传播
        optimizer.zero_grad()
        scene_logits, _, _ = model(images)
        
        # 计算损失
        loss = criterion(scene_logits, labels)
        
        # 反向传播
        loss.backward()
        optimizer.step()
        
        # 统计
        total_loss += loss.item()
        _, predicted = scene_logits.max(1)
        total += labels.size(0)
        correct += predicted.eq(labels).sum().item()
        
        # 更新进度条
        pbar.set_postfix({
            'loss': f'{loss.item():.4f}',
            'acc': f'{100.*correct/total:.2f}%'
        })
    
    avg_loss = total_loss / len(dataloader)
    accuracy = 100. * correct / total
    
    return avg_loss, accuracy


def validate(model, dataloader, criterion, device):
    """验证模型"""
    model.eval()
    
    total_loss = 0
    correct = 0
    total = 0
    
    with torch.no_grad():
        pbar = tqdm(dataloader, desc="验证")
        for batch in pbar:
            images = batch['image'].to(device)
            labels = batch['scene'].to(device)
            
            # 前向传播
            scene_logits, _, _ = model(images)
            
            # 计算损失
            loss = criterion(scene_logits, labels)
            
            # 统计
            total_loss += loss.item()
            _, predicted = scene_logits.max(1)
            total += labels.size(0)
            correct += predicted.eq(labels).sum().item()
            
            pbar.set_postfix({
                'loss': f'{loss.item():.4f}',
                'acc': f'{100.*correct/total:.2f}%'
            })
    
    avg_loss = total_loss / len(dataloader)
    accuracy = 100. * correct / total
    
    return avg_loss, accuracy


def main():
    parser = argparse.ArgumentParser(description='训练场景分类模型')
    parser.add_argument('--epochs', type=int, default=30, help='训练轮数')
    parser.add_argument('--batch-size', type=int, default=32, help='批次大小')
    parser.add_argument('--lr', type=float, default=0.001, help='学习率')
    parser.add_argument('--backbone', type=str, default='resnet50', help='骨干网络')
    parser.add_argument('--num-workers', type=int, default=4, help='数据加载线程数')
    args = parser.parse_args()
    
    # 设置设备 - 优先使用GPU
    if torch.cuda.is_available():
        device = torch.device('cuda')
        print(f"使用设备: cuda (GPU: {torch.cuda.get_device_name(0)})")
        print(f"CUDA版本: {torch.version.cuda}")
        print(f"可用显存: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.2f} GB")
    else:
        device = torch.device('cpu')
        print(f"使用设备: cpu")
        print("警告: 未检测到CUDA，将使用CPU训练（速度较慢）")
        print("请确保已安装支持CUDA的PyTorch版本")
    
    # 加载标注数据
    print(f"\n加载标注数据: {ANNOTATIONS_FILE}")
    with open(ANNOTATIONS_FILE, 'r', encoding='utf-8') as f:
        annotations = json.load(f)
    
    # 统计场景类别
    scenes = set()
    for anno in annotations.values():
        if 'scene' in anno:
            scenes.add(anno['scene'])
    
    scenes = sorted(list(scenes))
    scene_to_idx = {scene: idx for idx, scene in enumerate(scenes)}
    idx_to_scene = {idx: scene for scene, idx in scene_to_idx.items()}
    
    print(f"\n场景类别: {scenes}")
    print(f"类别数量: {len(scenes)}")
    print(f"场景映射: {scene_to_idx}")
    
    # 创建数据加载器
    print("\n创建数据加载器...")
    train_loader, val_loader = create_dataloaders(
        annotations,
        scene_to_idx,
        batch_size=args.batch_size,
        num_workers=args.num_workers
    )
    
    # 创建模型
    print(f"\n创建模型: {args.backbone}")
    model = BrightnessRecommendationModel(
        num_scenes=len(scenes),
        backbone=args.backbone,
        pretrained=True
    ).to(device)
    
    # 损失函数和优化器
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=args.lr)
    scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    
    # 训练
    print(f"\n开始训练 (共{args.epochs}轮)...")
    best_val_acc = 0
    
    for epoch in range(args.epochs):
        print(f"\n{'='*60}")
        print(f"Epoch {epoch+1}/{args.epochs}")
        print(f"{'='*60}")
        
        # 训练
        train_loss, train_acc = train_epoch(model, train_loader, criterion, optimizer, device)
        print(f"训练 - Loss: {train_loss:.4f}, Acc: {train_acc:.2f}%")
        
        # 验证
        val_loss, val_acc = validate(model, val_loader, criterion, device)
        print(f"验证 - Loss: {val_loss:.4f}, Acc: {val_acc:.2f}%")
        
        # 更新学习率
        scheduler.step()
        print(f"学习率: {optimizer.param_groups[0]['lr']:.6f}")
        
        # 保存最佳模型
        if val_acc > best_val_acc:
            best_val_acc = val_acc
            
            # 保存模型
            save_dir = os.path.join(os.path.dirname(__file__), 'checkpoints')
            os.makedirs(save_dir, exist_ok=True)
            
            checkpoint = {
                'epoch': epoch + 1,
                'model_state_dict': model.state_dict(),
                'optimizer_state_dict': optimizer.state_dict(),
                'val_acc': val_acc,
                'scene_to_idx': scene_to_idx,
                'idx_to_scene': idx_to_scene,
                'scenes': scenes
            }
            
            save_path = os.path.join(save_dir, 'best_scene_classifier.pth')
            torch.save(checkpoint, save_path)
            print(f"✓ 保存最佳模型: {save_path} (Acc: {val_acc:.2f}%)")
    
    print(f"\n{'='*60}")
    print(f"训练完成！")
    print(f"最佳验证准确率: {best_val_acc:.2f}%")
    print(f"模型已保存到: models/checkpoints/best_scene_classifier.pth")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
