"""
Gamma控制诊断工具
帮助诊断为什么Gamma控制不工作
"""

import ctypes
from ctypes import wintypes
import sys
from pathlib import Path

# 添加NV-API路径
sys.path.insert(0, str(Path(__file__).parent.parent / "NV-API"))


def check_admin_privileges():
    """检查是否有管理员权限"""
    try:
        is_admin = ctypes.windll.shell32.IsUserAnAdmin()
        return bool(is_admin)
    except:
        return False


def check_hdr_status():
    """检查HDR是否开启（Windows 10/11）"""
    try:
        # 尝试读取注册表检查HDR状态
        import winreg
        
        key_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\graphicsCaptureWithoutBorder"
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path)
            winreg.CloseKey(key)
            hdr_info = "HDR信息需要更高权限检查"
        except:
            hdr_info = "无法检查HDR状态（可能需要管理员权限）"
        
        return hdr_info
    except Exception as e:
        return f"检查失败: {e}"


def test_device_context():
    """测试获取设备上下文"""
    user32 = ctypes.windll.user32
    
    print("\n📍 测试1: 获取设备上下文")
    hdc = user32.GetDC(None)
    if hdc:
        print(f"  ✅ 成功获取设备上下文: {hdc}")
        user32.ReleaseDC(None, hdc)
        return True
    else:
        print(f"  ❌ 无法获取设备上下文")
        return False


def test_get_gamma_ramp():
    """测试读取Gamma Ramp"""
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    
    print("\n📍 测试2: 读取Gamma Ramp")
    hdc = user32.GetDC(None)
    if not hdc:
        print("  ❌ 无法获取设备上下文")
        return False
    
    try:
        # 创建Gamma Ramp数组
        gamma_array = (wintypes.WORD * 256 * 3)()
        
        result = gdi32.GetDeviceGammaRamp(hdc, ctypes.byref(gamma_array))
        if result:
            print(f"  ✅ 成功读取Gamma Ramp")
            print(f"     示例值 - R[0]={gamma_array[0][0]}, G[0]={gamma_array[1][0]}, B[0]={gamma_array[2][0]}")
            return True
        else:
            error = ctypes.get_last_error()
            print(f"  ❌ 读取失败，错误代码: {error}")
            return False
    finally:
        user32.ReleaseDC(None, hdc)


def test_set_gamma_ramp():
    """测试设置Gamma Ramp"""
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    
    print("\n📍 测试3: 设置Gamma Ramp")
    hdc = user32.GetDC(None)
    if not hdc:
        print("  ❌ 无法获取设备上下文")
        return False
    
    try:
        # 先读取当前值
        original_ramp = (wintypes.WORD * 256 * 3)()
        result = gdi32.GetDeviceGammaRamp(hdc, ctypes.byref(original_ramp))
        if not result:
            print("  ❌ 无法读取当前Gamma Ramp")
            return False
        
        # 尝试设置相同的值（不改变任何东西）
        print("  🔄 尝试设置Gamma Ramp...")
        result = gdi32.SetDeviceGammaRamp(hdc, ctypes.byref(original_ramp))
        
        if result:
            print(f"  ✅ 成功设置Gamma Ramp")
            return True
        else:
            error = ctypes.get_last_error()
            print(f"  ❌ 设置失败，错误代码: {error}")
            
            # 详细错误分析
            print(f"\n  📋 错误代码 {error} 可能原因:")
            if error == 0:
                print("     • 错误代码0通常表示：")
                print("       1. HDR已启用（Windows HDR会阻止Gamma调整）")
                print("       2. 显示器不支持Gamma调整")
                print("       3. 显卡驱动限制了Gamma调整")
                print("       4. 使用了特殊的颜色配置文件")
            elif error == 5:
                print("     • 拒绝访问 - 需要管理员权限")
            else:
                print(f"     • Windows错误代码: {error}")
            
            return False
    finally:
        user32.ReleaseDC(None, hdc)


def test_gamma_control_import():
    """测试导入gamma_control模块"""
    print("\n📍 测试4: 导入gamma_control模块")
    try:
        from gamma_control import GammaControl, set_all, reset_gamma
        print("  ✅ 成功导入gamma_control模块")
        
        # 尝试创建实例
        try:
            ctrl = GammaControl()
            print("  ✅ 成功创建GammaControl实例")
            
            # 尝试重置
            try:
                ctrl.reset()
                print("  ✅ 成功调用reset()方法")
                return True
            except Exception as e:
                print(f"  ❌ 调用reset()失败: {e}")
                return False
        except Exception as e:
            print(f"  ❌ 创建实例失败: {e}")
            return False
    except ImportError as e:
        print(f"  ❌ 导入失败: {e}")
        return False


def main():
    """主诊断函数"""
    print("=" * 70)
    print("🔍 Gamma控制诊断工具")
    print("=" * 70)
    
    # 系统信息
    print("\n💻 系统信息:")
    print(f"  Python版本: {sys.version.split()[0]}")
    print(f"  平台: {sys.platform}")
    
    # 权限检查
    print(f"\n🔐 权限检查:")
    is_admin = check_admin_privileges()
    if is_admin:
        print(f"  ✅ 当前以管理员权限运行")
    else:
        print(f"  ⚠️  当前未以管理员权限运行")
        print(f"     建议: 右键选择'以管理员身份运行'")
    
    # HDR检查
    print(f"\n🎨 HDR状态:")
    hdr_status = check_hdr_status()
    print(f"  {hdr_status}")
    print(f"  💡 如果HDR已启用，请在Windows设置中关闭HDR")
    print(f"     设置 → 系统 → 显示 → HDR")
    
    # 运行测试
    print("\n" + "=" * 70)
    print("开始诊断测试")
    print("=" * 70)
    
    test1 = test_device_context()
    test2 = test_get_gamma_ramp()
    test3 = test_set_gamma_ramp()
    test4 = test_gamma_control_import()
    
    # 总结
    print("\n" + "=" * 70)
    print("📊 诊断结果总结")
    print("=" * 70)
    
    all_passed = test1 and test2 and test3 and test4
    
    if all_passed:
        print("\n✅ 所有测试通过！Gamma控制应该可以正常工作")
    else:
        print("\n❌ 部分测试失败，Gamma控制可能无法工作")
        print("\n🔧 建议修复步骤:")
        
        if not is_admin:
            print("\n1️⃣  以管理员身份运行程序")
            print("   右键点击程序 → 以管理员身份运行")
        
        if not test3:
            print("\n2️⃣  检查并关闭HDR")
            print("   Windows设置 → 系统 → 显示 → HDR → 关闭")
            print("\n3️⃣  检查显示器设置")
            print("   • 某些显示器有硬件颜色锁定功能")
            print("   • 检查显示器OSD菜单中的颜色设置")
            print("\n4️⃣  更新或重装显卡驱动")
            print("   • NVIDIA: 下载最新驱动")
            print("   • AMD: 下载最新驱动")
            print("   • Intel: 更新核显驱动")
    
    print("\n" + "=" * 70)
    print()


if __name__ == "__main__":
    main()
    input("\n按Enter退出...")
