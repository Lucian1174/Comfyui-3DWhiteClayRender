# 预设姿势（文件版）

每个预设由两个文件组成（同名）：

| 文件 | 作用 |
|---|---|
| `<key>.json` | 姿势数据：`angles` / `hands` / `depth` / `boneQuats` / `boneLengthParams` / `rawQuats` |
| `<key>.png` | 缩略图：从真实 3D 场景抓取，与实际套用后的姿势一致 |
| `<key>.pose_data.json` | 原始 SAM3D pose_data，便于重新生成缩略图/数据（存放在 `source/`） |

`index.json` 决定页面上的顺序与显示名称。

当前 6 个预设：

| key | 名称 | 来源图 |
|---|---|---|
| `01-lively` | 活力少女 | `预设姿势参考图/1.png` |
| `02-sport` | 运动少女 | `预设姿势参考图/2.png` |
| `03-yoga` | 瑜伽少女 | `预设姿势参考图/3.jpg` |
| `04-fitness` | 健美少女 | `预设姿势参考图/4.png` |
| `05-elegant` | 端庄少女 | `预设姿势参考图/5.png` |
| `06-lazy` | 慵懒少女 | `预设姿势参考图/6.jpeg` |

## 重新生成

```powershell
# 1) 参考图 → SAM3D pose_data（需要本机 SAM3D 后端环境）
H:\Stable-Diffusion\ComfyUI-aki-v2\python\python.exe scripts\sam3d_sample.py "预设姿势参考图\1.png" "public\poses\presets\01-lively.json"

# 2) 应用 pose_data → 导出姿势 JSON + 抓取 3D 缩略图 + 写 index.json
node --experimental-strip-types scripts\capture_preset_files.mjs
```

第 2 步会保留第一次生成的 pose_data 为 `<key>.pose_data.json`，重复运行不会丢原始数据。
