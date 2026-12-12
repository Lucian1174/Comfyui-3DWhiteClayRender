# Comfyui-3DWhiteClayRender

> **Tianchai 白模姿势编辑器** — 在 ComfyUI 里使用多种方式识别编辑任意组合姿势，生成干净的人物姿态白模参考图。
> 
## 项目简介

Comfyui-3DWhiteClayRender 是一个运行在 ComfyUI 内的 3D 白模姿势工作台。点击「编辑3D白模姿势」会打开完整的 3D 编辑器；摆好姿势后点击「应用」，节点输出一张 `IMAGE`，可直接接入 ControlNet、图生图、白模渲染等后续流程。

---
## 效果展示
https://github.com/user-attachments/assets/5e9b8ff1-543a-4a5a-9dde-8390227b6d26

## 功能
<img width="1700" height="863" alt="pose获" src="https://github.com/user-attachments/assets/25a86d51-ac7a-4047-8e3a-195789a164f8" />

- **完整 3D 白模编辑器**
  - 最多 4 个人偶同台
  - 摆姿势 / 关节 / 手部 / 体型 / 相机 / 光照 / 场景
  - FK 与 IK 拖拽，手腕、脚踝可自动解算手肘与膝盖
  - 23 项体型参数、五指手势、预设姿势与「我的姿势」库

- **3D 姿势识别**
  - 上传一张参考图
  - 使用 ComfyUI 原生 SAM3 跟踪 + SAM3D Body 重建

- **白模输出**
  - 支持自定义背景色、白模肤色、透明背景 PNG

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

下载后确认目录结构：
```text
ComfyUI/
└── models/
    ├── checkpoints/
    │   └── sam3.1_multiplex_fp16.safetensors
    └── detection/
        └── sam_3d_body_dinov3_bf16.safetensors
```

> 模型文件受各自许可证约束（SAM License）。本仓库不分发模型权重。

---
## 致谢

- **MakeHuman**：人体网格与形态基础
- **AHEKOT / ComfyUI_VNCCS_Utils**：MakeHuman 资产、Pose Studio 重定向与 IK 实现的参考  
  <https://github.com/AHEKOT/ComfyUI_VNCCS_Utils>
- **Meta SAM 3 / SAM 3D Body**：参考图人物检测与人体 3D 重建
- **Comfy-Org**：SAM3 / SAM3D Body 的 ComfyUI 模型与原生节点
- **Three.js / React / Vite / Tailwind CSS / Lucide**：编辑器技术栈

---
## 交流
- 哔哩哔哩：<https://space.bilibili.com/3546751587846390>
- 扣扣群（交流反馈）：**1034804613**

如果这个项目对你有帮助，欢迎在 GitHub 点一个 Star。

## Three.js

MIT License, https://threejs.org
