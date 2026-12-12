"""3DWhiteClayRender 姿势数据导出节点（tianchai）。

IMAGE → SAM3D pose_data（含 rest 旋转与拟合关节），供白模编辑器导入。

底层复用本机已安装的 SAM3D 推理后端（ComfyUI_VNCCS_Utils.vnccs_sam3d），
输出字段：
- ``joint_rotations`` / ``rest_joint_rotations``：posed + rest 双旋转；
- ``joint_coords`` / ``fitted_joint_coords``：关节点与拟合点；
- ``sam3d_pose_space = "mhr_forward_canonical"``。

编辑器读取该 JSON 后直接走旋转重定向通道。
"""

from __future__ import annotations

import json
import os
import re
import time

import numpy as np


class PoseExport:
    """把参考图转成编辑器可导入的 SAM3D pose_data JSON。"""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"image": ("IMAGE",)},
            "optional": {"keep_models_loaded": ("BOOLEAN", {"default": True})},
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("pose_data_path",)
    FUNCTION = "export"
    CATEGORY = "3DWhiteClayRender"

    def export(self, image, keep_models_loaded: bool = True):
        import folder_paths

        from ComfyUI_VNCCS_Utils.vnccs_sam3d import process_image_to_pose_json
        from ComfyUI_VNCCS_Utils.vnccs_sam3d.pose_import import (
            process_pose_json_to_overlay_mesh,
        )

        pose_json = process_image_to_pose_json(
            image[:1], keep_models_loaded=keep_models_loaded
        )
        payload = json.loads(pose_json)
        mesh = process_pose_json_to_overlay_mesh(
            payload, keep_models_loaded=keep_models_loaded
        )
        if isinstance(mesh, dict) and mesh.get("fitted_joint_coords") is not None:
            payload["fitted_joint_coords"] = mesh["fitted_joint_coords"]
        payload.setdefault("sam3d_pose_space", "mhr_forward_canonical")

        # 统一输出到 ComfyUI/output/3DWhiteClayRender/
        out_dir = os.path.join(folder_paths.get_output_directory(), "3DWhiteClayRender")
        os.makedirs(out_dir, exist_ok=True)
        name = f"tianchai_pose_data_{int(time.time())}.json"
        path = os.path.join(out_dir, name)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
        print(f"[3DWhiteClayRender] pose_data written to {path}")
        return (path,)


def _plain(value):
    """把 numpy / torch / 嵌套结构转成可 JSON 序列化的值。"""
    if hasattr(value, "detach"):
        value = value.detach().cpu().numpy()
    if hasattr(value, "tolist"):
        return value.tolist()
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    return value


class MultiPoseExport:
    """把 InstantHMR / SAM3D Body 的多人 MHR_POSE_DATA 导出为编辑器 bundle。

    输出结构：
      { "version": 1, "source": "sam3d-body", "image_size": [...],
        "persons": [ {pred_keypoints_2d, pred_keypoints_3d, bbox, ...}, ... ] }
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"mhr_pose_data": ("MHR_POSE_DATA",)},
            "optional": {"frame_index": ("INT", {"default": 0, "min": 0, "max": 4096})},
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("pose_bundle_path",)
    FUNCTION = "export"
    CATEGORY = "3DWhiteClayRender"

    def export(self, mhr_pose_data, frame_index: int = 0):
        import folder_paths

        frames = mhr_pose_data.get("frames") if isinstance(mhr_pose_data, dict) else None
        if not frames:
            raise RuntimeError("MHR_POSE_DATA 没有 frames")
        index = max(0, min(int(frame_index), len(frames) - 1))
        frame = frames[index]
        persons = list(frame) if isinstance(frame, (list, tuple)) else [frame]
        if not persons:
            raise RuntimeError(f"第 {index} 帧没有人物")
        # 去掉体积很大的网格/mask，编辑器只需要关键点与相机参数。
        drop_keys = {"pred_vertices", "mask", "faces", "canonical_colors", "mhr_model_params"}
        bundle_persons = []
        for person in persons:
            if not isinstance(person, dict):
                continue
            bundle_persons.append(
                {key: _plain(value) for key, value in person.items() if key not in drop_keys}
            )
        if not bundle_persons:
            raise RuntimeError("多人数据为空")

        out_dir = os.path.join(folder_paths.get_output_directory(), "3DWhiteClayRender")
        os.makedirs(out_dir, exist_ok=True)
        name = f"tianchai_pose_bundle_{int(time.time())}.json"
        path = os.path.join(out_dir, name)
        bundle = {
            "version": 1,
            "source": "sam3d-body",
            "image_size": _plain(mhr_pose_data.get("image_size")),
            "persons": bundle_persons,
            "pose_data": pose_data_list,
        }
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(bundle, handle, ensure_ascii=False, separators=(",", ":"))
        print(f"[3DWhiteClayRender] multi-person bundle written to {path} ({len(bundle_persons)} people)")
        return (path,)


NODE_ROOT = os.path.dirname(os.path.abspath(__file__))
WEB_ROOT = os.path.join(NODE_ROOT, "web")
DATA_ROOT = os.path.join(NODE_ROOT, "data")
DEFAULT_PRESET = os.path.join(WEB_ROOT, "editor", "poses", "presets", "node-default.png")


def _load_image_tensor(path: str):
    """把 PNG/JPG 读成 ComfyUI 的 IMAGE 张量 [1,H,W,C]。"""
    import numpy as np
    import torch
    from PIL import Image

    with Image.open(path) as image:
        rgb = image.convert("RGB")
        array = np.asarray(rgb, dtype=np.float32) / 255.0
    return torch.from_numpy(array)[None, ...]


class TianchaiClayEditor:
    """无输入节点的白模编辑器：输出当前应用的白模取景图。"""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "preview_file": ("STRING", {"default": ""}),
                "preview_type": ("STRING", {"default": "input"}),
                "editor_state": ("STRING", {"default": ""}),
                "aspect": (["1:1", "2:3", "3:2", "3:4", "4:3", "9:16", "16:9"], {"default": "2:3"}),
                "short_edge": ("INT", {"default": 1024, "min": 256, "max": 4096, "step": 1}),
            },
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "render"
    CATEGORY = "3DWhiteClayRender"

    def render(
        self,
        preview_file: str = "",
        preview_type: str = "input",
        editor_state: str = "",
        aspect: str = "2:3",
        short_edge: int = 1024,
    ):
        import folder_paths
        from PIL import Image, ImageOps

        ratios = {
            "1:1": 1.0,
            "2:3": 2 / 3,
            "3:2": 3 / 2,
            "3:4": 3 / 4,
            "4:3": 4 / 3,
            "9:16": 9 / 16,
            "16:9": 16 / 9,
        }
        ratio = ratios.get(str(aspect), 2 / 3)
        edge = max(256, min(4096, int(short_edge or 1024)))
        target_w = round(edge * ratio) if ratio >= 1 else edge
        target_h = edge if ratio >= 1 else round(edge / ratio)

        path = ""
        if preview_file:
            clean = str(preview_file).replace("\\", "/").lstrip("/")
            base = (
                folder_paths.get_input_directory()
                if preview_type != "output"
                else folder_paths.get_output_directory()
            )
            candidate = os.path.normpath(os.path.join(base, clean))
            if candidate.startswith(os.path.abspath(base)) and os.path.isfile(candidate):
                path = candidate
        if not path:
            path = DEFAULT_PRESET
        if not os.path.isfile(path):
            raise RuntimeError(f"找不到白模预览图：{path}")
        with Image.open(path) as source:
            rgb = source.convert("RGB")
            fitted = ImageOps.fit(
                rgb,
                (max(1, target_w), max(1, target_h)),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5),
            )
            array = np.asarray(fitted, dtype=np.float32) / 255.0
        import torch
        return (torch.from_numpy(array)[None, ...],)


def _data_dir(kind: str) -> str:
    path = os.path.join(DATA_ROOT, kind)
    os.makedirs(path, exist_ok=True)
    return path


def _safe_base(name: str) -> str:
    return (name or "未命名").strip().replace("/", "_").replace("\\", "_").replace(":", "_")


def _setup_library_routes() -> None:
    """给嵌入的 Web 编辑器提供“我的姿势/场景”本地文件接口。"""
    try:
        from aiohttp import web
        from server import PromptServer
    except Exception:
        return

    if not hasattr(PromptServer, "instance"):
        return
    routes = PromptServer.instance.routes

    async def send_file(request):
        kind = request.match_info.get("kind", "")
        filename = request.match_info.get("filename", "")
        if kind not in {"poses", "scenes"}:
            raise web.HTTPNotFound()
        base = _data_dir(kind)
        path = os.path.normpath(os.path.join(base, filename))
        if not path.startswith(os.path.abspath(base)) or not os.path.isfile(path):
            raise web.HTTPNotFound()
        return web.FileResponse(path)

    routes.get("/tianchai/data/{kind}/{filename}")(send_file)

    @routes.get("/tianchai/api/poses/custom")
    async def list_custom_poses(request):
        base = _data_dir("poses/custom")
        items = []
        for filename in sorted(os.listdir(base)):
            if not filename.endswith(".json"):
                continue
            stem = filename[:-5]
            try:
                data = json.loads(open(os.path.join(base, filename), encoding="utf-8").read())
            except Exception:
                continue
            image = next(
                (stem + ext for ext in (".png", ".jpg", ".jpeg", ".webp")
                 if os.path.isfile(os.path.join(base, stem + ext))),
                None,
            )
            items.append({
                "id": stem,
                "name": stem,
                "angles": data.get("angles", {}),
                "hands": data.get("hands", {}),
                "depth": data.get("depth", {}),
                "boneQuats": data.get("boneQuats"),
                "rawQuats": data.get("rawQuats") is True,
                "turn": data.get("turn"),
                "lean": data.get("lean"),
                "pitch": data.get("pitch"),
                "facing": data.get("facing"),
                "source": "folder",
                "imageUrl": f"/tianchai/data/poses/custom/{image}" if image else None,
            })
        return web.json_response(items)

    @routes.post("/tianchai/api/poses/custom")
    async def save_custom_pose(request):
        payload = await request.json()
        name = _safe_base(str(payload.get("name") or "我的姿势"))
        base = _data_dir("poses/custom")
        stem = name
        suffix = 1
        while os.path.isfile(os.path.join(base, stem + ".json")):
            suffix += 1
            stem = f"{name}-{suffix}"
        data = {
            "angles": payload.get("angles") or {},
            "hands": payload.get("hands") or {},
            "depth": payload.get("depth") or {},
            "boneQuats": payload.get("boneQuats"),
            "rawQuats": payload.get("rawQuats") is True,
            "turn": payload.get("turn"),
            "lean": payload.get("lean"),
            "pitch": payload.get("pitch"),
            "facing": payload.get("facing"),
        }
        with open(os.path.join(base, stem + ".json"), "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
        image = payload.get("image") or ""
        image_ext = ".png"
        match = re.match(r"^data:image/(png|jpeg|webp);base64,(.+)$", image)
        if match:
            import base64
            image_ext = ".jpg" if match.group(1) == "jpeg" else "." + match.group(1)
            with open(os.path.join(base, stem + image_ext), "wb") as handle:
                handle.write(base64.b64decode(match.group(2)))
        return web.json_response({
            "id": stem, "name": stem, "source": "folder",
            **data,
            "imageUrl": f"/tianchai/data/poses/custom/{stem}{image_ext}" if match else None,
        })

    @routes.delete("/tianchai/api/poses/custom")
    async def delete_custom_pose(request):
        stem = request.query.get("id", "")
        base = _data_dir("poses/custom")
        removed = False
        for ext in (".json", ".png", ".jpg", ".jpeg", ".webp"):
            path = os.path.join(base, stem + ext)
            if os.path.isfile(path):
                os.remove(path)
                removed = True
        return web.json_response({"ok": removed})

    @routes.get("/tianchai/api/scenes")
    async def list_scenes(request):
        base = _data_dir("scenes")
        items = []
        for filename in sorted(os.listdir(base)):
            if not filename.endswith(".json"):
                continue
            stem = filename[:-5]
            try:
                record = json.loads(open(os.path.join(base, filename), encoding="utf-8").read())
            except Exception:
                continue
            image = next(
                (stem + ext for ext in (".png", ".jpg", ".jpeg", ".webp")
                 if os.path.isfile(os.path.join(base, stem + ext))),
                None,
            )
            if isinstance(record.get("meta"), dict):
                record["meta"]["previewDataUrl"] = (
                    f"/tianchai/data/scenes/{image}" if image else None
                )
            record["file"] = stem
            items.append(record)
        items.sort(key=lambda r: (r.get("meta") or {}).get("createdAt", 0), reverse=True)
        return web.json_response(items)

    @routes.post("/tianchai/api/scenes")
    async def save_scene(request):
        payload = await request.json()
        record = payload.get("record") or {}
        if not isinstance(record, dict) or not isinstance(record.get("meta"), dict):
            raise web.HTTPBadRequest(text="invalid scene record")
        safe = _safe_base(str(record["meta"].get("name") or "场景"))
        base = _data_dir("scenes")
        stem = f"{safe}-{str(record.get('id') or int(time.time()))[:8]}"
        suffix = 1
        while os.path.isfile(os.path.join(base, stem + ".json")):
            suffix += 1
            stem = f"{safe}-{suffix}"
        record = dict(record)
        record.get("meta", {}).pop("previewDataUrl", None)
        with open(os.path.join(base, stem + ".json"), "w", encoding="utf-8") as handle:
            json.dump(record, handle, ensure_ascii=False, indent=2)
        image = payload.get("image") or ""
        preview_ext = None
        match = re.match(r"^data:image/(png|jpeg|webp);base64,(.+)$", image)
        if match:
            import base64
            preview_ext = ".jpg" if match.group(1) == "jpeg" else "." + match.group(1)
            with open(os.path.join(base, stem + preview_ext), "wb") as handle:
                handle.write(base64.b64decode(match.group(2)))

        # 卡片缩略图与舞台缩略图分开存储：卡片使用浅紫纸面 + 深灰泥模。
        card_image = payload.get("cardImage") or ""
        card_ext = ".jpg"
        card_match = re.match(r"^data:image/(png|jpeg|webp);base64,(.+)$", card_image)
        if card_match:
            import base64
            card_ext = ".jpg" if card_match.group(1) == "jpeg" else "." + card_match.group(1)
            with open(os.path.join(base, stem + ".card" + card_ext), "wb") as handle:
                handle.write(base64.b64decode(card_match.group(2)))
        saved = dict(record)
        saved["file"] = stem
        if match:
            saved["meta"] = {**record.get("meta", {}), "previewDataUrl": f"/tianchai/data/scenes/{stem}{preview_ext}"}
        return web.json_response(saved)

    @routes.delete("/tianchai/api/scenes")
    async def delete_scene(request):
        stem = request.query.get("file") or request.query.get("id", "")
        base = _data_dir("scenes")
        removed = False
        for ext in (".json", ".png", ".jpg", ".jpeg", ".webp"):
            path = os.path.join(base, stem + ext)
            if os.path.isfile(path):
                os.remove(path)
                removed = True
        return web.json_response({"ok": removed})


_setup_library_routes()


_RECOGNITION_JOBS: dict[str, dict] = {}


class RecognizeExport:
    """SAM3D Body 识别结果导出：每个 token 固定写入一个 bundle 文件。"""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "mhr_pose_data": ("MHR_POSE_DATA",),
                "token": ("STRING", {"default": ""}),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("bundle_path",)
    FUNCTION = "export"
    CATEGORY = "3DWhiteClayRender"
    OUTPUT_NODE = True

    def export(self, mhr_pose_data, token: str = ""):
        import folder_paths

        frames = mhr_pose_data.get("frames") if isinstance(mhr_pose_data, dict) else None
        if not frames:
            raise RuntimeError("SAM3D 识别结果没有 frames")
        frame = frames[0]
        persons = list(frame) if isinstance(frame, (list, tuple)) else [frame]
        drop_keys = {"pred_vertices", "mask", "faces", "canonical_colors", "mhr_model_params"}
        bundle_persons = []
        pose_data_list = []
        rest_path = os.path.join(WEB_ROOT, "editor", "models", "mhr_rest.json")
        rest = {}
        if os.path.isfile(rest_path):
            with open(rest_path, encoding="utf-8") as handle:
                rest = json.load(handle)
        for person in persons:
            if not isinstance(person, dict):
                continue
            clean = {key: _plain(value) for key, value in person.items() if key not in drop_keys}
            bundle_persons.append(clean)
            rotations = clean.get("pred_global_rots")
            coords = clean.get("pred_joint_coords")
            if rotations and coords and rest.get("rest_joint_rotations"):
                # Core SAM3D 的关节坐标是 Y-down/Z-forward；VNCCS pose_data 是 Y-up。
                # 不做 diag(1,-1,-1) 翻转会让编辑器长度拟合得到错误方向。
                def flip_yz(points):
                    return [[p[0], -p[1], -p[2]] for p in points]

                flipped = flip_yz(coords)
                pose_data_list.append({
                    **clean,
                    "joint_rotations": rotations,
                    "rest_joint_rotations": rest.get("rest_joint_rotations"),
                    "joint_coords": flipped,
                    "rest_joint_coords": rest.get("rest_joint_coords"),
                    "fitted_joint_coords": flipped,
                    "joint_names": rest.get("joint_names"),
                    "joint_parents": rest.get("joint_parents"),
                    "keypoints_3d": flip_yz(clean.get("pred_keypoints_3d") or []),
                    "camera": clean.get("pred_cam_t"),
                    "sam3d_pose_space": "mhr_forward_canonical",
                })
        if not bundle_persons:
            raise RuntimeError("SAM3D 识别结果为空")
        safe_token = "".join(ch for ch in str(token or "") if ch.isalnum() or ch in "-_")[:96]
        if not safe_token:
            safe_token = str(int(time.time()))
        out_dir = os.path.join(folder_paths.get_output_directory(), "3DWhiteClayRender")
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, f"recognize_{safe_token}.json")
        bundle = {
            "version": 1,
            "source": "sam3d-body",
            "image_size": _plain(mhr_pose_data.get("image_size")),
            "persons": bundle_persons,
            "pose_data": pose_data_list,
        }
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(bundle, handle, ensure_ascii=False, separators=(",", ":"))
        return (path,)


def _pick_detection_model() -> str:
    import folder_paths

    names = folder_paths.get_filename_list("detection")
    for wanted in ("sam_3d_body_dinov3_bf16.safetensors", "sam3d_body_dinov3.ckpt"):
        if wanted in names:
            return wanted
    for name in names:
        if "sam3d_body" in name or "sam_3d_body" in name:
            return name
    raise RuntimeError("没有找到 SAM3D Body 模型（models/detection）")


def _pick_sam3_checkpoint() -> str:
    import folder_paths

    names = folder_paths.get_filename_list("checkpoints")
    for wanted in ("sam3.1_multiplex_fp16.safetensors", "sam3_multiplex_fp16.safetensors"):
        if wanted in names:
            return wanted
    for name in names:
        if "sam3" in name.lower():
            return name
    raise RuntimeError("没有找到 SAM3 checkpoint（models/checkpoints）")


def _build_recognize_prompt(image_name: str, token: str) -> dict:
    ckpt = _pick_sam3_checkpoint()
    sam3d = _pick_detection_model()
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": "person", "clip": ["1", 1]}},
        "3": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "4": {
            "class_type": "SAM3_VideoTrack",
            "inputs": {
                "images": ["3", 0],
                "model": ["1", 0],
                "conditioning": ["2", 0],
                "detection_threshold": 0.5,
                "max_objects": 4,
                "detect_interval": 1,
            },
        },
        "5": {"class_type": "SAM3DBody_Loader", "inputs": {"model_file": sam3d}},
        "6": {
            "class_type": "SAM3DBody_Predict",
            "inputs": {
                "sam3d_body_model": ["5", 0],
                "image": ["3", 0],
                "track_data": ["4", 0],
                "run_hand_refinement": True,
                "fov": 0.0,
                "batch_size": 64,
            },
        },
        "7": {
            "class_type": "Tianchai-RecognizeExport",
            "inputs": {"mhr_pose_data": ["6", 0], "token": token},
        },
    }


def _setup_recognition_routes() -> None:
    """SAM3 视频跟踪 + SAM3D Body 识别 API，供节点内嵌编辑器调用。"""
    try:
        import asyncio
        import base64
        import uuid

        import execution
        import folder_paths
        from aiohttp import web
        from server import PromptServer
    except Exception:
        return
    if not hasattr(PromptServer, "instance"):
        return
    routes = PromptServer.instance.routes

    def _job(token: str) -> dict | None:
        return _RECOGNITION_JOBS.get(token)

    @routes.post("/tianchai/api/recognize")
    async def recognize(request):
        try:
            payload = await request.json()
            image_data = str(payload.get("image") or "")
            match = re.match(r"^data:image/(png|jpeg|webp);base64,(.+)$", image_data)
            if not match:
                raise web.HTTPBadRequest(text="缺少 image data URL")
            token = uuid.uuid4().hex
            ext = ".jpg" if match.group(1) == "jpeg" else "." + match.group(1)
            input_root = folder_paths.get_input_directory()
            sub = "tianchai_editor"
            os.makedirs(os.path.join(input_root, sub), exist_ok=True)
            image_name = f"{sub}/recognition_{token}{ext}"
            with open(os.path.join(input_root, image_name), "wb") as handle:
                handle.write(base64.b64decode(match.group(2)))

            prompt = _build_recognize_prompt(image_name, token)
            prompt_id = str(uuid.uuid4())
            valid = await execution.validate_prompt(prompt_id, prompt, None)
            if not valid[0]:
                return web.json_response(
                    {"error": "识别工作流校验失败", "details": valid[1], "node_errors": valid[3]},
                    status=400,
                )
            server = PromptServer.instance
            number = float(server.number)
            server.number += 1
            server.prompt_queue.put(
                (
                    number,
                    prompt_id,
                    prompt,
                    {"client_id": "tianchai-recognize", "create_time": int(time.time() * 1000)},
                    valid[2],
                    {},
                )
            )
            _RECOGNITION_JOBS[token] = {
                "status": "queued",
                "prompt_id": prompt_id,
                "image_name": image_name,
                "created": time.time(),
            }
            return web.json_response({"token": token, "status": "queued"})
        except web.HTTPException:
            raise
        except Exception as exc:
            return web.json_response({"error": str(exc)}, status=500)

    @routes.get("/tianchai/api/recognize/status")
    async def recognize_status(request):
        token = str(request.query.get("token") or "")
        job = _job(token)
        if not job:
            return web.json_response({"status": "error", "error": "unknown token"}, status=404)
        try:
            history = PromptServer.instance.prompt_queue.get_history(prompt_id=job["prompt_id"])
            entry = history.get(job["prompt_id"]) if isinstance(history, dict) else None
            if entry:
                state = (entry.get("status") or {}).get("status_str", "error")
                if state == "success":
                    import folder_paths as _fp

                    path = os.path.join(
                        _fp.get_output_directory(), "3DWhiteClayRender", f"recognize_{token}.json"
                    )
                    if not os.path.isfile(path):
                        return web.json_response(
                            {"status": "error", "error": "识别结果文件未生成"}, status=500
                        )
                    with open(path, encoding="utf-8") as handle:
                        bundle = json.load(handle)
                    job["status"] = "done"
                    return web.json_response(
                        {
                            "status": "done",
                            "persons": bundle.get("persons", []),
                            "pose_data": bundle.get("pose_data", []),
                            "image_size": bundle.get("image_size"),
                        }
                    )
                message = "SAM3D 识别失败"
                messages = (entry.get("status") or {}).get("messages") or []
                if messages:
                    try:
                        message = str(messages[-1][1].get("exception_message", message))
                    except Exception:
                        pass
                job["status"] = "error"
                return web.json_response({"status": "error", "error": message})
            running, queued = PromptServer.instance.prompt_queue.get_current_queue_volatile()
            running_ids = {item[1] for item in running}
            queued_ids = {item[1] for item in queued}
            if job["prompt_id"] in running_ids:
                job["status"] = "running"
                return web.json_response({"status": "running", "stage": "sam3d_body", "message": "SAM3 跟踪 / SAM3D Body 识别中…"})
            if job["prompt_id"] in queued_ids:
                return web.json_response({"status": "queued", "stage": "queued", "message": "识别任务排队中…"})
            return web.json_response({"status": "running", "stage": "sam3d_body", "message": "SAM3D 识别中…"})
        except Exception as exc:
            return web.json_response({"status": "error", "error": str(exc)}, status=500)


_setup_recognition_routes()


NODE_CLASS_MAPPINGS = {
    "Tianchai-Pose": PoseExport,
    "Tianchai-MultiPose": MultiPoseExport,
    "Tianchai-ClayEditor": TianchaiClayEditor,
    "Tianchai-RecognizeExport": RecognizeExport,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "Tianchai-Pose": "tianchai白模姿势数据导出",
    "Tianchai-MultiPose": "tianchai多人姿势数据导出",
    "Tianchai-ClayEditor": "Tianchai白模姿势编辑器",
    "Tianchai-RecognizeExport": "Tianchai识别结果导出",
}

WEB_DIRECTORY = "./web"
__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
