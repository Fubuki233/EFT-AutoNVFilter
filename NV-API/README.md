# NVIDIA API 颜色控制

使用NVIDIA API调整显示器颜色设置的Python实现。

## 功能

本模块提供了以下NVIDIA显示设置的控制：

### 1. **数字振动 (Digital Vibrance) - 饱和度**
   - 范围: 0-100
   - 相当于NVIDIA控制面板中的"数字振动"设置
   - 调整颜色饱和度

### 2. **其他颜色设置（需要扩展）**
   - 亮度 (Brightness)
   - 对比度 (Contrast)
   - 色调 (Hue)
   - Gamma

## 使用方法

### 基本用法

```python
from nvidia_color_control import NVIDIAColorControl

# 初始化控制器
nv = NVIDIAColorControl()

# 获取数字振动(饱和度)
info = nv.get_digital_vibrance(0)
print(f"当前饱和度: {info['current']}")

# 设置数字振动到70
nv.set_digital_vibrance(70, 0)
```

### 完整示例

```python
try:
    # 创建控制器
    nv_control = NVIDIAColorControl()
    
    # 列出所有GPU
    nv_control.print_gpu_info()
    
    # 获取当前设置
    dvc_info = nv_control.get_digital_vibrance(0)
    print(f"当前饱和度: {dvc_info['current']}")
    print(f"范围: {dvc_info['min']} - {dvc_info['max']}")
    
    # 设置新值
    nv_control.set_digital_vibrance(75, 0)
    
except Exception as e:
    print(f"错误: {e}")
```

## API 函数说明

### `NVIDIAColorControl()`
初始化NVIDIA API控制器。

**异常:**
- 如果未找到NVIDIA GPU
- 如果nvapi64.dll/nvapi.dll加载失败

### `get_digital_vibrance(gpu_index=0)`
获取数字振动(饱和度)值。

**参数:**
- `gpu_index` (int): GPU索引，默认0

**返回:**
```python
{
    'current': 50,    # 当前值
    'min': 0,         # 最小值
    'max': 100,       # 最大值
    'default': 50     # 默认值
}
```

### `set_digital_vibrance(level, gpu_index=0)`
设置数字振动(饱和度)值。

**参数:**
- `level` (int): 饱和度级别 (0-100)
- `gpu_index` (int): GPU索引，默认0

**返回:**
- `bool`: 成功返回True

## NVIDIA API 说明

### 可用的颜色设置

NVIDIA API支持以下颜色参数：

1. **Digital Vibrance (数字振动)** ✅ 已实现
   - 控制颜色饱和度
   - 范围: 0-100
   - 函数: `NvAPI_DISP_GetDVCInfo`, `NvAPI_DISP_SetDVCLevel`

2. **Brightness (亮度)** 🔨 待实现
   - 需要使用色彩数据API
   - 通常通过显示器OSD控制更常见

3. **Contrast (对比度)** 🔨 待实现
   - 需要使用色彩数据API
   - 通常通过显示器OSD控制更常见

4. **Hue (色调)** 🔨 待实现
   - 需要使用色彩数据API

5. **Gamma** 🔨 待实现
   - 使用 `NvAPI_DISP_GetGammaRamp`
   - 使用 `NvAPI_DISP_SetGammaRamp`

### NVAPI 函数ID

```python
# 已实现的函数
NvAPI_Initialize          = 0x0150E828
NvAPI_GetErrorMessage     = 0x6C2D048C
NvAPI_EnumPhysicalGPUs    = 0xE5AC921F
NvAPI_GPU_GetFullName     = 0xCEEE8E9F
NvAPI_DISP_GetDVCInfo     = 0x4085DE45
NvAPI_DISP_SetDVCLevel    = 0x172409B4

# 待实现的函数
NvAPI_DISP_GetGammaRamp   = 0x?
NvAPI_DISP_SetGammaRamp   = 0x?
```

## 注意事项

1. **需要NVIDIA驱动**: 确保安装了最新的NVIDIA显卡驱动
2. **管理员权限**: 某些设置可能需要管理员权限
3. **64位/32位**: 代码会自动检测并加载对应的nvapi.dll
4. **显示器兼容性**: 不是所有显示器都支持所有设置

## 系统要求

- Windows操作系统
- NVIDIA显卡
- NVIDIA驱动已安装
- Python 3.6+

## 常见问题

### Q: 为什么只能调整饱和度？
A: NVIDIA API的文档有限，亮度、对比度等设置通常由显示器本身控制（通过DDC/CI）。数字振动是NVIDIA驱动层面的设置，因此可以直接通过API控制。

### Q: 如何调整亮度和对比度？
A: 有两种方法：
1. 使用显示器的DDC/CI接口（需要额外的库如monitorcontrol）
2. 使用Gamma Ramp来模拟亮度/对比度调整

### Q: 设置后需要重启吗？
A: 不需要，设置会立即生效。

## 扩展开发

如果需要实现亮度、对比度等其他设置，可以：

1. **使用DDC/CI协议**（推荐）:
```python
# 使用monitorcontrol库
from monitorcontrol import get_monitors

for monitor in get_monitors():
    with monitor:
        monitor.set_luminance(70)  # 设置亮度
```

2. **使用Gamma Ramp模拟**:
   - 实现 `NvAPI_DISP_GetGammaRamp`
   - 实现 `NvAPI_DISP_SetGammaRamp`
   - 通过调整gamma曲线模拟亮度/对比度

## 参考资料

- [NVIDIA NVAPI Documentation](https://docs.nvidia.com/gameworks/content/gameworkslibrary/coresdk/nvapi/group__dx.html)
- [NVAPI R470 SDK](https://developer.nvidia.com/nvapi)
