"""
Gamma控制演示
展示如何使用gamma_control调整亮度、对比度、Gamma
"""

import sys
import os
import time

# 添加NV-API到路径
sys.path.append(os.path.join(os.path.dirname(__file__), 'NV-API'))

from gamma_control import GammaControl


def demo_basic_controls():
    """演示基本控制"""
    print("=" * 60)
    print("Gamma控制演示 - 基本控制")
    print("=" * 60)
    print()
    
    try:
        # 创建控制器
        gamma = GammaControl()
        print("✓ Gamma控制器初始化成功")
        print()
        
        # 获取原始设置
        original = gamma.get_gamma_ramp()
        print(f"原始Gamma Ramp:")
        print(f"  红色通道中值: {original['red'][128]}")
        print()
        
        # 测试亮度
        print("【测试亮度调整】")
        print("提高亮度到 +30...")
        gamma.set_brightness(30)
        input("  按回车继续...")
        
        print("降低亮度到 -30...")
        gamma.set_brightness(-30)
        input("  按回车继续...")
        
        print("恢复默认亮度...")
        gamma.set_brightness(0)
        time.sleep(1)
        print()
        
        # 测试对比度
        print("【测试对比度调整】")
        print("提高对比度到 +30...")
        gamma.set_contrast(30)
        input("  按回车继续...")
        
        print("降低对比度到 -30...")
        gamma.set_contrast(-30)
        input("  按回车继续...")
        
        print("恢复默认对比度...")
        gamma.set_contrast(0)
        time.sleep(1)
        print()
        
        # 测试Gamma
        print("【测试Gamma调整】")
        print("降低Gamma到 0.8 (变亮)...")
        gamma.set_gamma(0.8)
        input("  按回车继续...")
        
        print("提高Gamma到 1.5 (变暗)...")
        gamma.set_gamma(1.5)
        input("  按回车继续...")
        
        print("恢复默认Gamma (1.0)...")
        gamma.set_gamma(1.0)
        time.sleep(1)
        print()
        
        # 组合调整
        print("【组合调整 - 游戏优化配置】")
        print("应用配置: 亮度+10, 对比度+15, Gamma 1.1")
        gamma.set_all(brightness=10, contrast=15, gamma=1.1)
        input("  按回车恢复原始设置...")
        
        # 恢复
        print()
        print("恢复原始设置...")
        gamma.reset()
        
        print()
        print("✓ 演示完成!")
        
    except Exception as e:
        print(f"✗ 错误: {e}")
        import traceback
        traceback.print_exc()


def demo_presets():
    """演示预设配置"""
    print("=" * 60)
    print("Gamma控制演示 - 预设配置")
    print("=" * 60)
    print()
    
    # 定义预设
    presets = {
        '1': {
            'name': '默认',
            'brightness': 0,
            'contrast': 0,
            'gamma': 1.0
        },
        '2': {
            'name': 'EFT白天',
            'brightness': 5,
            'contrast': 10,
            'gamma': 1.0
        },
        '3': {
            'name': 'EFT黑夜',
            'brightness': 15,
            'contrast': 20,
            'gamma': 1.3
        },
        '4': {
            'name': 'EFT室内',
            'brightness': 10,
            'contrast': 15,
            'gamma': 1.1
        },
        '5': {
            'name': '高对比度（竞技）',
            'brightness': 10,
            'contrast': 25,
            'gamma': 1.2
        }
    }
    
    try:
        gamma = GammaControl()
        
        while True:
            print("\n可用预设:")
            for key, preset in presets.items():
                print(f"  {key}. {preset['name']}")
                print(f"     亮度: {preset['brightness']:+d}, "
                      f"对比度: {preset['contrast']:+d}, "
                      f"Gamma: {preset['gamma']:.1f}")
            print("  0. 退出")
            
            choice = input("\n选择预设 (0-5): ").strip()
            
            if choice == '0':
                print("\n恢复默认设置...")
                gamma.reset()
                break
            
            if choice in presets:
                preset = presets[choice]
                print(f"\n应用预设: {preset['name']}")
                gamma.set_all(
                    brightness=preset['brightness'],
                    contrast=preset['contrast'],
                    gamma=preset['gamma']
                )
                print("✓ 已应用")
            else:
                print("无效选项")
        
        print("\n✓ 演示完成!")
        
    except Exception as e:
        print(f"✗ 错误: {e}")


def demo_interactive():
    """交互式调整"""
    print("=" * 60)
    print("Gamma控制演示 - 交互式调整")
    print("=" * 60)
    print()
    
    try:
        gamma = GammaControl()
        
        # 当前设置
        settings = {
            'brightness': 0,
            'contrast': 0,
            'gamma': 1.0
        }
        
        while True:
            print("\n当前设置:")
            print(f"  亮度: {settings['brightness']:+d}")
            print(f"  对比度: {settings['contrast']:+d}")
            print(f"  Gamma: {settings['gamma']:.2f}")
            print()
            print("调整:")
            print("  1. 亮度 ±10")
            print("  2. 对比度 ±10")
            print("  3. Gamma ±0.1")
            print("  4. 重置")
            print("  0. 退出")
            
            choice = input("\n选择操作: ").strip()
            
            if choice == '0':
                print("\n恢复默认设置...")
                gamma.reset()
                break
            elif choice == '1':
                delta = input("亮度调整 (例如: +10, -10): ").strip()
                try:
                    settings['brightness'] += int(delta)
                    settings['brightness'] = max(-100, min(100, settings['brightness']))
                except:
                    print("无效输入")
                    continue
            elif choice == '2':
                delta = input("对比度调整 (例如: +10, -10): ").strip()
                try:
                    settings['contrast'] += int(delta)
                    settings['contrast'] = max(-100, min(100, settings['contrast']))
                except:
                    print("无效输入")
                    continue
            elif choice == '3':
                delta = input("Gamma调整 (例如: +0.1, -0.1): ").strip()
                try:
                    settings['gamma'] += float(delta)
                    settings['gamma'] = max(0.1, min(5.0, settings['gamma']))
                except:
                    print("无效输入")
                    continue
            elif choice == '4':
                settings = {'brightness': 0, 'contrast': 0, 'gamma': 1.0}
                print("已重置到默认值")
            else:
                print("无效选项")
                continue
            
            # 应用设置
            gamma.set_all(
                brightness=settings['brightness'],
                contrast=settings['contrast'],
                gamma=settings['gamma']
            )
            print("✓ 已应用")
        
        print("\n✓ 演示完成!")
        
    except Exception as e:
        print(f"✗ 错误: {e}")


def main():
    """主函数"""
    print("""
╔════════════════════════════════════════════════════════════╗
║           EFT 自动亮度调节系统 - Gamma控制演示             ║
╚════════════════════════════════════════════════════════════╝

这个演示展示如何使用Gamma Ramp API调整显示器参数。
这是与Gamma Panel相同的技术。

选择演示模式:
  1. 基本控制（自动演示）
  2. 预设配置（选择预设）
  3. 交互式调整（手动调整）
  0. 退出
""")
    
    choice = input("请选择 (0-3): ").strip()
    
    if choice == '1':
        demo_basic_controls()
    elif choice == '2':
        demo_presets()
    elif choice == '3':
        demo_interactive()
    elif choice == '0':
        print("再见！")
    else:
        print("无效选项")


if __name__ == "__main__":
    main()
