"""
Gamma Ramp 颜色控制
使用Windows GDI API调整亮度、对比度、Gamma值
这是Gamma Panel等软件使用的方法
"""

import ctypes
from ctypes import wintypes
import math


# Windows GDI32 常量
class RAMP:
    """Gamma Ramp数组大小"""
    SIZE = 256


class GammaControl:
    """通过Gamma Ramp控制屏幕亮度、对比度、Gamma"""
    
    def __init__(self):
        """初始化GDI32库"""
        self.gdi32 = ctypes.windll.gdi32
        self.user32 = ctypes.windll.user32
        
        # 获取主显示器的设备上下文
        self.hdc = self.user32.GetDC(None)
        if not self.hdc:
            raise Exception("无法获取显示器设备上下文")
        
        # 保存原始Gamma Ramp
        self.original_ramp = self.get_gamma_ramp()
    
    def __del__(self):
        """清理资源"""
        if hasattr(self, 'hdc') and self.hdc:
            self.user32.ReleaseDC(None, self.hdc)
    
    def get_gamma_ramp(self):
        """
        获取当前Gamma Ramp
        
        返回:
            dict: 包含red、green、blue三个通道的数组
        """
        # 创建Gamma Ramp数组 (每个通道256个值，每个值是16位)
        gamma_array = (wintypes.WORD * RAMP.SIZE * 3)()
        
        result = self.gdi32.GetDeviceGammaRamp(self.hdc, ctypes.byref(gamma_array))
        if not result:
            raise Exception("无法获取Gamma Ramp")
        
        # 分离RGB通道
        red = list(gamma_array[0])
        green = list(gamma_array[1])
        blue = list(gamma_array[2])
        
        return {
            'red': red,
            'green': green,
            'blue': blue
        }
    
    def set_gamma_ramp(self, red, green, blue):
        """
        设置Gamma Ramp
        
        参数:
            red: 红色通道数组 (256个值，范围0-65535)
            green: 绿色通道数组
            blue: 蓝色通道数组
        
        返回:
            bool: 是否成功
        """
        # 创建Gamma Ramp数组
        gamma_array = (wintypes.WORD * RAMP.SIZE * 3)()
        
        # 填充数据
        for i in range(RAMP.SIZE):
            gamma_array[0][i] = int(max(0, min(65535, red[i])))
            gamma_array[1][i] = int(max(0, min(65535, green[i])))
            gamma_array[2][i] = int(max(0, min(65535, blue[i])))
        
        result = self.gdi32.SetDeviceGammaRamp(self.hdc, ctypes.byref(gamma_array))
        if not result:
            error = ctypes.get_last_error()
            error_msg = f"无法设置Gamma Ramp，错误代码: {error}"
            if error == 0:
                error_msg += "\n可能原因：1) 需要管理员权限运行 2) 显示器不支持（HDR开启或特殊显示器）3) 显卡驱动限制"
            raise Exception(error_msg)
        
        return True
    
    def reset(self):
        """重置到原始Gamma Ramp"""
        if self.original_ramp:
            self.set_gamma_ramp(
                self.original_ramp['red'],
                self.original_ramp['green'],
                self.original_ramp['blue']
            )
            return True
        return False
    
    def create_ramp(self, brightness=0, contrast=0, gamma=1.0):
        """
        创建调整后的Gamma Ramp
        
        参数:
            brightness: 亮度调整 (-100 到 +100，0为默认)
            contrast: 对比度调整 (-100 到 +100，0为默认)
            gamma: Gamma值 (0.1 到 5.0，1.0为默认)
        
        返回:
            tuple: (red, green, blue) 三个通道的数组
        """
        # 参数验证和归一化
        brightness = max(-100, min(100, brightness))
        contrast = max(-100, min(100, contrast))
        gamma = max(0.1, min(5.0, gamma))
        
        # 转换为计算用的系数
        # 亮度: -100~100 -> -0.5~0.5
        brightness_factor = brightness / 200.0
        
        # 对比度: -100~100 -> 0.5~1.5
        contrast_factor = 1.0 + (contrast / 100.0)
        
        red = []
        green = []
        blue = []
        
        for i in range(RAMP.SIZE):
            # 归一化到0-1
            value = i / 255.0
            
            # 应用Gamma
            value = math.pow(value, 1.0 / gamma)
            
            # 应用对比度 (围绕中心点0.5缩放)
            value = (value - 0.5) * contrast_factor + 0.5
            
            # 应用亮度
            value = value + brightness_factor
            
            # 限制在0-1范围内
            value = max(0.0, min(1.0, value))
            
            # 转换为16位值 (0-65535)
            ramp_value = int(value * 65535)
            
            red.append(ramp_value)
            green.append(ramp_value)
            blue.append(ramp_value)
        
        return red, green, blue
    
    def set_brightness(self, brightness):
        """
        设置亮度
        
        参数:
            brightness: 亮度值 (-100 到 +100)
        """
        red, green, blue = self.create_ramp(brightness=brightness)
        self.set_gamma_ramp(red, green, blue)
    
    def set_contrast(self, contrast):
        """
        设置对比度
        
        参数:
            contrast: 对比度值 (-100 到 +100)
        """
        red, green, blue = self.create_ramp(contrast=contrast)
        self.set_gamma_ramp(red, green, blue)
    
    def set_gamma(self, gamma):
        """
        设置Gamma值
        
        参数:
            gamma: Gamma值 (0.1 到 5.0，建议0.5-2.0)
        """
        red, green, blue = self.create_ramp(gamma=gamma)
        self.set_gamma_ramp(red, green, blue)
    
    def set_all(self, brightness=0, contrast=0, gamma=1.0):
        """
        同时设置亮度、对比度、Gamma
        
        参数:
            brightness: 亮度 (-100 到 +100)
            contrast: 对比度 (-100 到 +100)
            gamma: Gamma值 (0.1 到 5.0)
        """
        red, green, blue = self.create_ramp(
            brightness=brightness,
            contrast=contrast,
            gamma=gamma
        )
        self.set_gamma_ramp(red, green, blue)
    
    def get_current_settings(self):
        """
        尝试从当前Gamma Ramp反推设置值
        这只是近似值，因为可能有多种组合产生相同的ramp
        
        返回:
            dict: 估算的brightness、contrast、gamma值
        """
        ramp = self.get_gamma_ramp()
        
        # 使用中间值来估算
        mid_index = 128
        mid_value = ramp['red'][mid_index] / 65535.0
        
        # 这是简化的估算，实际情况可能更复杂
        return {
            'brightness': 'N/A (需要记录)',
            'contrast': 'N/A (需要记录)',
            'gamma': 'N/A (需要记录)',
            'mid_value': mid_value
        }


# ============================================
# 便捷函数 - 用于简单调用
# ============================================

# 全局实例（单例模式）
_gamma_instance = None


def _get_instance():
    """获取或创建全局GammaControl实例"""
    global _gamma_instance
    if _gamma_instance is None:
        _gamma_instance = GammaControl()
    return _gamma_instance


def set_gamma(gamma_value):
    """
    设置Gamma值的便捷函数
    
    参数:
        gamma_value (float): Gamma值 (通常0.5-2.0，1.0为正常)
    """
    ctrl = _get_instance()
    ctrl.set_gamma(gamma_value)


def set_brightness(brightness_value):
    """
    设置亮度的便捷函数
    
    参数:
        brightness_value (int): 亮度调整值 (-100到+100，0为正常)
    """
    ctrl = _get_instance()
    ctrl.set_brightness(brightness_value)


def set_contrast(contrast_value):
    """
    设置对比度的便捷函数
    
    参数:
        contrast_value (int): 对比度调整值 (-100到+100，0为正常)
    """
    ctrl = _get_instance()
    ctrl.set_contrast(contrast_value)


def reset_gamma():
    """重置所有设置到默认值"""
    ctrl = _get_instance()
    ctrl.reset()


def set_all(brightness=0, contrast=0, gamma=1.0):
    """
    同时设置亮度、对比度和Gamma
    
    参数:
        brightness (int): 亮度调整值
        contrast (int): 对比度调整值
        gamma (float): Gamma值
    """
    ctrl = _get_instance()
    ctrl.set_all(brightness=brightness, contrast=contrast, gamma=gamma)


def main():
    """演示Gamma控制"""
    import time
    
    print("=== Gamma Panel 风格的颜色控制 ===\n")
    print("原理: 使用Windows GDI SetDeviceGammaRamp API")
    print("优点: 不依赖显卡厂商，支持所有显卡")
    print("缺点: 需要管理员权限，重启后失效\n")
    
    try:
        gamma_ctrl = GammaControl()
        
        print("1. 获取原始Gamma Ramp...")
        original = gamma_ctrl.get_gamma_ramp()
        print(f"   红色通道样本: [{original['red'][0]}, {original['red'][128]}, {original['red'][255]}]")
        print(f"   绿色通道样本: [{original['green'][0]}, {original['green'][128]}, {original['green'][255]}]")
        print(f"   蓝色通道样本: [{original['blue'][0]}, {original['blue'][128]}, {original['blue'][255]}]")
        print()
        
        # 测试亮度
        print("2. 测试亮度调整...")
        for brightness in [-30, 0, 30]:
            print(f"   设置亮度: {brightness:+d}")
            gamma_ctrl.set_brightness(brightness)
            time.sleep(1)
        
        print()
        
        # 测试对比度
        print("3. 测试对比度调整...")
        gamma_ctrl.reset()
        time.sleep(0.5)
        for contrast in [-30, 0, 30]:
            print(f"   设置对比度: {contrast:+d}")
            gamma_ctrl.set_contrast(contrast)
            time.sleep(1)
        
        print()
        
        # 测试Gamma
        print("4. 测试Gamma调整...")
        gamma_ctrl.reset()
        time.sleep(0.5)
        for gamma_val in [0.8, 1.0, 1.2]:
            print(f"   设置Gamma: {gamma_val:.1f}")
            gamma_ctrl.set_gamma(gamma_val)
            time.sleep(1)
        
        print()
        
        # 组合调整
        print("5. 组合调整 (游戏优化配置)...")
        print("   亮度: +10, 对比度: +15, Gamma: 1.1")
        gamma_ctrl.set_all(brightness=10, contrast=15, gamma=1.1)
        time.sleep(2)
        
        print()
        print("6. 恢复原始设置...")
        gamma_ctrl.reset()
        
        print("\n✓ 测试完成!")
        print("\n提示: 这些设置在重启后会失效")
        print("      可以创建开机自动运行脚本来保持设置")
        
    except Exception as e:
        print(f"错误: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
