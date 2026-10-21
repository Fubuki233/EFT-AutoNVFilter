"""
亮度推荐模型
基于CNN的场景分类和亮度参数预测模型
"""

import torch
import torch.nn as nn
import timm


class BrightnessRecommendationModel(nn.Module):
    """亮度推荐模型"""
    
    def __init__(
        self,
        num_scenes: int = 3,
        num_gamma_classes: int = 5,
        backbone: str = 'resnet50',
        pretrained: bool = True
    ):
        """
        初始化模型
        
        参数:
            num_scenes: 场景类别数（day/night/indoor）
            num_gamma_classes: gamma参数类别数
            backbone: 骨干网络
            pretrained: 是否使用预训练权重
        """
        super().__init__()
        
        # 加载骨干网络
        self.backbone = timm.create_model(
            backbone,
            pretrained=pretrained,
            num_classes=0,  # 移除分类头
            global_pool=''  # 移除全局池化
        )
        
        # 获取特征维度
        with torch.no_grad():
            dummy_input = torch.randn(1, 3, 224, 224)
            features = self.backbone(dummy_input)
            if len(features.shape) == 4:
                # [B, C, H, W] -> [B, C]
                self.feature_dim = features.shape[1]
            else:
                self.feature_dim = features.shape[-1]
        
        # 全局平均池化
        self.global_pool = nn.AdaptiveAvgPool2d(1)
        
        # 场景分类头
        self.scene_classifier = nn.Sequential(
            nn.Linear(self.feature_dim, 512),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(512, num_scenes)
        )
        
        # Gamma参数分类头
        self.gamma_classifier = nn.Sequential(
            nn.Linear(self.feature_dim, 512),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(512, num_gamma_classes)
        )
        
        # Gamma参数回归头（可选）
        self.gamma_regressor = nn.Sequential(
            nn.Linear(self.feature_dim, 256),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(256, 1),
            nn.Sigmoid()  # 输出0-1，然后映射到gamma范围
        )
    
    def forward(self, x):
        """
        前向传播
        
        参数:
            x: 输入图像 [B, 3, H, W]
        
        返回:
            scene_logits: 场景分类logits
            gamma_class_logits: gamma分类logits
            gamma_value: gamma回归值
        """
        # 提取特征
        features = self.backbone(x)
        
        # 池化
        if len(features.shape) == 4:
            features = self.global_pool(features)
            features = features.flatten(1)
        
        # 场景分类
        scene_logits = self.scene_classifier(features)
        
        # Gamma分类
        gamma_class_logits = self.gamma_classifier(features)
        
        # Gamma回归
        gamma_value = self.gamma_regressor(features)
        
        return scene_logits, gamma_class_logits, gamma_value
    
    def predict(self, x):
        """
        预测（推理模式）
        
        返回:
            scene: 场景类别索引
            gamma_class: gamma类别索引
            gamma_value: gamma回归值（0.8-2.0范围）
        """
        self.eval()
        with torch.no_grad():
            scene_logits, gamma_class_logits, gamma_value = self.forward(x)
            
            scene = torch.argmax(scene_logits, dim=1)
            gamma_class = torch.argmax(gamma_class_logits, dim=1)
            
            # 将0-1映射到0.8-2.0
            gamma_value = gamma_value * (2.0 - 0.8) + 0.8
            
            return scene, gamma_class, gamma_value


class MultiTaskLoss(nn.Module):
    """多任务损失函数"""
    
    def __init__(
        self,
        scene_weight: float = 1.0,
        gamma_class_weight: float = 1.0,
        gamma_reg_weight: float = 0.5
    ):
        """
        初始化
        
        参数:
            scene_weight: 场景分类损失权重
            gamma_class_weight: gamma分类损失权重
            gamma_reg_weight: gamma回归损失权重
        """
        super().__init__()
        
        self.scene_weight = scene_weight
        self.gamma_class_weight = gamma_class_weight
        self.gamma_reg_weight = gamma_reg_weight
        
        self.scene_loss_fn = nn.CrossEntropyLoss()
        self.gamma_class_loss_fn = nn.CrossEntropyLoss()
        self.gamma_reg_loss_fn = nn.MSELoss()
    
    def forward(
        self,
        scene_logits,
        gamma_class_logits,
        gamma_value,
        scene_labels,
        gamma_class_labels,
        gamma_value_labels
    ):
        """
        计算总损失
        
        参数:
            scene_logits: 场景预测logits
            gamma_class_logits: gamma分类预测logits
            gamma_value: gamma回归预测值
            scene_labels: 场景标签
            gamma_class_labels: gamma分类标签
            gamma_value_labels: gamma回归标签
        
        返回:
            total_loss, scene_loss, gamma_class_loss, gamma_reg_loss
        """
        # 场景分类损失
        scene_loss = self.scene_loss_fn(scene_logits, scene_labels)
        
        # Gamma分类损失
        gamma_class_loss = self.gamma_class_loss_fn(gamma_class_logits, gamma_class_labels)
        
        # Gamma回归损失
        gamma_reg_loss = self.gamma_reg_loss_fn(gamma_value.squeeze(), gamma_value_labels)
        
        # 总损失
        total_loss = (
            self.scene_weight * scene_loss +
            self.gamma_class_weight * gamma_class_loss +
            self.gamma_reg_weight * gamma_reg_loss
        )
        
        return total_loss, scene_loss, gamma_class_loss, gamma_reg_loss


def create_model(model_name='resnet50', pretrained=True):
    """
    创建模型
    
    参数:
        model_name: 模型名称
        pretrained: 是否使用预训练权重
    
    返回:
        model, criterion
    """
    model = BrightnessRecommendationModel(
        num_scenes=3,
        num_gamma_classes=5,
        backbone=model_name,
        pretrained=pretrained
    )
    
    criterion = MultiTaskLoss(
        scene_weight=1.0,
        gamma_class_weight=2.0,  # 更重视gamma预测
        gamma_reg_weight=1.0
    )
    
    return model, criterion


if __name__ == "__main__":
    # 测试模型
    print("创建模型...")
    model, criterion = create_model('resnet50', pretrained=False)
    
    print(f"模型参数数量: {sum(p.numel() for p in model.parameters()):,}")
    
    # 测试前向传播
    dummy_input = torch.randn(4, 3, 224, 224)
    scene_logits, gamma_class_logits, gamma_value = model(dummy_input)
    
    print(f"\n输入形状: {dummy_input.shape}")
    print(f"场景logits形状: {scene_logits.shape}")
    print(f"Gamma分类logits形状: {gamma_class_logits.shape}")
    print(f"Gamma回归值形状: {gamma_value.shape}")
    
    # 测试损失计算
    scene_labels = torch.randint(0, 3, (4,))
    gamma_class_labels = torch.randint(0, 5, (4,))
    gamma_value_labels = torch.rand(4)
    
    total_loss, scene_loss, gamma_class_loss, gamma_reg_loss = criterion(
        scene_logits, gamma_class_logits, gamma_value,
        scene_labels, gamma_class_labels, gamma_value_labels
    )
    
    print(f"\n总损失: {total_loss.item():.4f}")
    print(f"场景损失: {scene_loss.item():.4f}")
    print(f"Gamma分类损失: {gamma_class_loss.item():.4f}")
    print(f"Gamma回归损失: {gamma_reg_loss.item():.4f}")
    
    print("\n✓ 模型测试成功!")
