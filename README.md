# Comfyui-3DWhiteClayRender

> **Tianchai 白模姿势编辑器** — 在 ComfyUI 里用 3D 素模快速摆姿势，识别参考图姿势，导出干净的白模参考图。

作者：**tianchai**

- 哔哩哔哩：<https://space.bilibili.com/3546751587846390>
- GitHub：<https://github.com/Lucian1174/Comfyui-3DWhiteClayRender>

---

## 项目简介

Comfyui-3DWhiteClayRender 是一个运行在 ComfyUI 内的 3D 白模姿势工作台。节点不接收图片输入，点击「编辑3D白模姿势」会打开完整的 3D 编辑器；摆好姿势后点击「应用」，节点输出一张 `IMAGE`，可直接接入 ControlNet、图生图、白模渲染等后续流程。

编辑器使用 MakeHuman 真实人体网格，不依赖浏览器端的 DWPose / InstantHMR / MediaPipe。参考图识别通过 ComfyUI 原生的 **SAM3 + SAM3D Body** 工作流完成。

---

## 功能

- **完整 3D 白模编辑器**
  - 最多 4 个人偶同台
  - 摆姿势 / 关节 / 手部 / 体型 / 相机 / 光照 / 场景
  - FK 与 IK 拖拽，手腕、脚踝可自动解算手肘与膝盖
  - 23 项体型参数、五指手势、预设姿势与「我的姿势」库

- **SAM3D 姿势识别**
  - 上传一张参考图
  - 使用 ComfyUI 原生 SAM3 跟踪 + SAM3D Body 重建
  - 多人场景按参考图从左到右导入
  - 识别结果只导入编辑器，不会自动保存为「我的姿势」

- **白模输出**
  - 输出比例：`1:1 / 2:3 / 3:2 / 3:4 / 4:3 / 9:16 / 16:9`
  - 短边：256–4096 px
  - 默认 `2:3`、短边 `1024 px`，即 `1024 × 1536`
  - 支持自定义背景、白模肤色、透明背景 PNG

- **本地资料库**
  - 预设姿势：`web/editor/poses/presets/`
  - 我的姿势：`data/poses/custom/`
  - 场景：`data/scenes/`
  - 保存后才写入本地；识别与临时摆姿不会自动保存

- **节点内预览**
  - 16:9 预览框
  - 预览图完整显示，不拉伸
  - 深色舞台背景与编辑区取景框一致
  - 应用后仍只显示一张预览图，节点保持 `320 × 360`

- **节点与编辑器设置互通**
  - 节点中的输出比例、短边会带入编辑器
  - 在编辑器中点「应用」后，编辑器设置同步回节点
  - 点「取消」不会修改节点原有设置
  - 多个编辑器节点各自独立

---

## 环境要求

- **ComfyUI 0.47.0 或更新版本**（需要包含原生 SAM3 / SAM3D 节点）
  - `comfy_extras/nodes_sam3.py`
  - `comfy_extras/nodes_sam3d_body.py`
- Python 3.10+（ComfyUI 自带环境）
- 推荐 NVIDIA GPU，显存建议 12 GB 以上
- 依赖：
  - `numpy`
  - `Pillow`
  - ComfyUI 已自带的 `torch`、`aiohttp`、`folder_paths`

如果 ComfyUI 中找不到 `SAM3_VideoTrack` 或 `SAM3DBody_Loader`，请先升级 ComfyUI，而不是安装本插件。

---

## 安装

### 方式一：直接放入 custom_nodes

1. 下载或克隆本仓库。
2. 将 `Comfyui-3DWhiteClayRender` 整个文件夹放入：

```text
ComfyUI/custom_nodes/Comfyui-3DWhiteClayRender
```

3. 安装 Python 依赖：

```bash
cd ComfyUI
python -m pip install -r custom_nodes/Comfyui-3DWhiteClayRender/requirements.txt
```

4. 重启 ComfyUI。
5. 刷新浏览器页面。
6. 在节点菜单 `3DWhiteClayRender` 分类中找到：

```text
Tianchai白模姿势编辑器
```

### 方式二：ComfyUI Manager

如果使用 ComfyUI Manager，可将本仓库作为自定义节点安装，或直接把完整文件夹放入 `custom_nodes`，然后通过 Manager 的「Install Missing Dependencies」安装依赖。

安装完成后建议执行一次：

```text
Ctrl + F5
```

避免浏览器继续使用旧版编辑器缓存。

---

## 模型下载

「Tianchai白模姿势编辑器」的参考图识别依赖两个 ComfyUI 模型。**编辑器本身摆姿势不需要下载这两个模型**；只有点击「识别姿势图并导入」时才需要。

| 文件 | 放置目录 | 大小 | 下载 |
|---|---|---:|---|
| `sam3.1_multiplex_fp16.safetensors` | `ComfyUI/models/checkpoints/` | 约 1.7 GB | [Comfy-Org/sam3.1](https://huggingface.co/Comfy-Org/sam3.1/blob/main/checkpoints/sam3.1_multiplex_fp16.safetensors) |
| `sam_3d_body_dinov3_bf16.safetensors` | `ComfyUI/models/detection/` | 约 2.8 GB | [Comfy-Org/sam-3d-body](https://huggingface.co/Comfy-Org/sam-3d-body/blob/main/detection/sam_3d_body_dinov3_bf16.safetensors) |

### 使用 Hugging Face CLI 下载

在 ComfyUI 根目录执行：

```bash
# 如未安装 CLI
pip install -U huggingface_hub

hf download Comfy-Org/sam3.1 checkpoints/sam3.1_multiplex_fp16.safetensors --local-dir models
hf download Comfy-Org/sam-3d-body detection/sam_3d_body_dinov3_bf16.safetensors --local-dir models
```

下载后确认目录结构：

```text
ComfyUI/
└── models/
    ├── checkpoints/
    │   └── sam3.1_multiplex_fp16.safetensors
    └── detection/
        └── sam_3d_body_dinov3_bf16.safetensors
```

也可以在 ComfyUI Manager 的模型管理器中按文件名搜索安装。

> 模型文件受各自许可证约束（SAM License）。本仓库不分发模型权重。

### 旧版导出节点（可选）

如果你还需要旧版 `tianchai白模姿势数据导出` 节点，它依赖：

- [ComfyUI_VNCCS_Utils](https://github.com/AHEKOT/ComfyUI_VNCCS_Utils)
- VNCCS 的 SAM3D Body 模型：`ComfyUI/models/sam3dbody/model.ckpt`
- BiRefNet 分割模型（VNCCS 首次运行时会自动下载）

当前新的白模编辑器流程**不需要** VNCCS。仅安装编辑器时可以不安装这些。

---

## 使用步骤

### 1. 添加节点

在 ComfyUI 节点菜单中搜索：

```text
Tianchai白模姿势编辑器
```

节点没有输入插槽，只有一个 `IMAGE` 输出。

### 2. 打开编辑器

点击节点中的：

```text
编辑3D白模姿势
```

编辑器支持：

- 左侧：姿势图、体型、相机、输出设置
- 中间：3D 舞台与紫色取景框
- 右侧：姿势库、关节、手部、光照、场景库

### 3. 摆姿势

- 拖动关节球或骨骼段摆姿
- 拖动手腕/脚踝启用 IK
- 使用右侧预设、我的姿势、场景库快速套用
- 在「输出」中调整比例、短边、背景和肤色

### 4. 应用或取消

- **应用**：将当前取景图写入节点，关闭编辑器
- **取消**：关闭编辑器，保留节点上一次应用的结果
- **导出**：在编辑器内直接下载 PNG

应用后节点显示：

```text
当前姿势
```

再次打开编辑器会恢复上次应用时的完整编辑状态，可继续编辑。

### 5. 识别参考图

1. 在「姿势库」上传参考图
2. 点击：

```text
识别姿势图并导入
```

3. ComfyUI 会在后台执行 SAM3 跟踪和 SAM3D Body 识别
4. 单人结果替换当前人偶；多人结果按参考图从左到右导入
5. 识别结果只进入编辑器，不会自动保存

识别期间可以继续操作 ComfyUI，任务在后台队列中执行。

---

## 节点设置

节点预览框下方提供：

| 设置 | 说明 |
|---|---|
| 比例 | 输出宽高比 |
| 短边 | 输出短边像素 |

规则：

- 打开编辑器时，节点设置带入编辑器
- 编辑器内修改设置并点击「应用」后，节点设置才更新
- 点击「取消」不会修改节点设置
- 多个节点各自保存自己的设置

节点默认：

```text
比例：2:3
短边：1024 px
输出：1024 × 1536
```

---

## 目录结构

```text
Comfyui-3DWhiteClayRender/
├── __init__.py                 # ComfyUI 节点与后端 API
├── requirements.txt            # Python 依赖
├── README.md                   # 本文件
├── NOTICE.md                   # 第三方资产许可
├── web/
│   ├── tianchai_editor.js      # ComfyUI 节点按钮/预览/设置同步
│   └── editor/                 # 已构建的 3D 编辑器
│       ├── index.html
│       ├── assets/
│       ├── faces/
│       ├── models/
│       └── poses/
│           ├── presets/        # 预设姿势与缩略图
│           ├── custom/         # 我的姿势
│           └── scene/          # 场景
└── data/
    ├── poses/custom/           # 运行时我的姿势（保存后写入）
    └── scenes/                 # 运行时场景（保存后写入）
```

---

## 常见问题

### 找不到节点

- 确认文件夹路径为 `custom_nodes/Comfyui-3DWhiteClayRender`
- 确认 `__init__.py` 存在
- 重启 ComfyUI，查看启动日志是否有导入错误
- 刷新浏览器缓存

### 点击编辑没有反应

- 使用 Chrome / Edge 最新版
- `Ctrl + F5` 后重试
- 查看浏览器 Console 是否有错误
- 确认 ComfyUI 已加载 `web/tianchai_editor.js`

### 识别失败

- 检查两个模型文件是否在正确目录
- 检查 ComfyUI 终端中的 SAM3/SAM3D 报错
- 确认 ComfyUI 版本包含原生 SAM3/SAM3D 节点
- 显存不足时先关闭其他大模型任务

### 预览图空白

- 刷新 ComfyUI 页面
- 清除浏览器缓存后重试
- 确认 `web/editor/poses/presets/` 资源完整

### 中文显示异常

- 使用支持中文的系统字体
- 编辑器已内置中文字体栈，不需要额外安装字体

---

## 致谢

- **MakeHuman**：人体网格与形态基础
- **AHEKOT / ComfyUI_VNCCS_Utils**：MakeHuman 资产、Pose Studio 重定向与 IK 实现的参考  
  <https://github.com/AHEKOT/ComfyUI_VNCCS_Utils>
- **Meta SAM 3 / SAM 3D Body**：参考图人物检测与人体 3D 重建
- **Comfy-Org**：SAM3 / SAM3D Body 的 ComfyUI 模型与原生节点
- **Three.js / React / Vite / Tailwind CSS / Lucide**：编辑器技术栈

第三方资产的完整许可与来源见 [NOTICE.md](NOTICE.md)。

---

## 交流

- 哔哩哔哩：<https://space.bilibili.com/3546751587846390>
- GitHub Issues：<https://github.com/Lucian1174/Comfyui-3DWhiteClayRender/issues>

如果这个项目对你有帮助，欢迎在 GitHub 点一个 Star。

## Three.js

MIT License, https://threejs.org