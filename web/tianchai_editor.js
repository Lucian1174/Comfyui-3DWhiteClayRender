import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

const NODE_TYPE = "Tianchai-ClayEditor";
const EDITOR_VERSION = "20261212-1";
const EDITOR_URL = new URL("./editor/index.html", import.meta.url);
const PRESET_IMAGE = new URL("./editor/poses/presets/node-default.png", import.meta.url);
const PRESET_LABEL = "活力少女";
const ASPECTS = ["1:1", "2:3", "3:2", "3:4", "4:3", "9:16", "16:9"];

function widget(node, name) {
  return node.widgets?.find((item) => item.name === name);
}

function toast(message, severity = "info") {
  const detail = String(message ?? "");
  try {
    app.extensionManager?.toast?.add?.({
      severity,
      summary: "Tianchai白模编辑器",
      detail,
      life: severity === "error" ? 7000 : 3500,
    });
  } catch {
    // 老版 ComfyUI 没有 extensionManager.toast 时至少给出可读提示。
    if (severity === "error") console.error("[Tianchai]", detail);
  }
}

async function uploadPng(dataUrl) {
  const response = await fetch(dataUrl);
  if (!response.ok) throw new Error("无法读取应用图像");
  const blob = await response.blob();
  const form = new FormData();
  form.append("image", blob, `tianchai_editor_${Date.now()}.png`);
  form.append("type", "input");
  form.append("subfolder", "tianchai_editor");
  form.append("overwrite", "true");
  const uploaded = await api.fetchApi("/upload/image", { method: "POST", body: form });
  if (!uploaded.ok) throw new Error(`上传图像失败：HTTP ${uploaded.status}`);
  const data = await uploaded.json();
  return {
    filename: data.name,
    subfolder: data.subfolder ?? "tianchai_editor",
    type: data.type ?? "input",
  };
}

function imageQuery(image) {
  const params = new URLSearchParams({
    filename: image.filename,
    subfolder: image.subfolder ?? "",
    type: image.type ?? "input",
    t: String(Date.now()),
  });
  return `/view?${params.toString()}`;
}

function readEditorState(node) {
  const raw = widget(node, "editor_state")?.value;
  if (!raw) return null;
  try {
    const parsed = JSON.parse(String(raw));
    return parsed && Array.isArray(parsed.figures) ? parsed : null;
  } catch {
    return null;
  }
}

function writeEditorState(node, state) {
  const item = widget(node, "editor_state");
  if (item) item.value = JSON.stringify(state);
}

function readSettings(node) {
  const aspect = String(widget(node, "aspect")?.value ?? "2:3");
  const rawEdge = Number(widget(node, "short_edge")?.value ?? 1024);
  return {
    aspect: ASPECTS.includes(aspect) ? aspect : "2:3",
    shortEdge: Number.isFinite(rawEdge) ? Math.max(256, Math.min(4096, Math.round(rawEdge))) : 1024,
  };
}

function syncSettingsControls(node) {
  const settings = readSettings(node);
  if (node.__tianchaiAspectSelect) node.__tianchaiAspectSelect.value = settings.aspect;
  if (node.__tianchaiShortEdgeInput) node.__tianchaiShortEdgeInput.value = String(settings.shortEdge);
}

function setNodeSettings(node, patch, notify = true) {
  const current = readSettings(node);
  const next = {
    aspect: ASPECTS.includes(patch.aspect) ? patch.aspect : current.aspect,
    shortEdge:
      patch.shortEdge === undefined
        ? current.shortEdge
        : Math.max(256, Math.min(4096, Math.round(Number(patch.shortEdge) || current.shortEdge))),
  };
  const aspectWidget = widget(node, "aspect");
  const edgeWidget = widget(node, "short_edge");
  if (aspectWidget) aspectWidget.value = next.aspect;
  if (edgeWidget) edgeWidget.value = next.shortEdge;
  syncSettingsControls(node);
  if (notify) {
    node.__tianchaiFrame?.contentWindow?.postMessage(
      { type: "tianchai-settings", aspect: next.aspect, shortEdge: next.shortEdge },
      location.origin,
    );
  }
  try {
    node.graph?.change?.();
  } catch {
    // ignore
  }
}

function syncSettingsFromState(node, state) {
  const output = state?.output;
  if (!output) return;
  setNodeSettings(
    node,
    {
      aspect: output.aspect,
      shortEdge: output.shortEdge,
    },
    false,
  );
}

function showNodePreview(node, image) {
  if (!image?.filename) return;
  // 只使用节点内的单张预览 DOM，不写入原生 images，避免出现第二张图。
  const preview = node.__tianchaiPreviewImg;
  if (preview) {
    const query = imageQuery(image);
    preview.src =
      typeof api.apiURL === "function" ? api.apiURL(query) : `/api${query}`;
    preview.alt = "当前应用的取景图";
  }
  const label = node.__tianchaiPreviewLabel;
  if (label) label.textContent = "当前姿势";
  try {
    if (node.size?.[0] !== 320 || node.size?.[1] !== 360) node.setSize([320, 360]);
  } catch {
    // ignore
  }
  app.graph?.setDirtyCanvas?.(true, true);
}

function hiddenWidget(node, name) {
  const item = widget(node, name);
  if (!item) return null;
  item.type = "tianchai_hidden";
  item.computeSize = () => [0, -4];
  item.serialize = true;
  if (item.element) item.element.style.display = "none";
  return item;
}

async function openEditor(node) {
  const dialog = document.createElement("dialog");
  dialog.style.cssText =
    "width:96vw;max-width:1700px;height:94vh;max-height:1100px;padding:0;" +
    "border:1px solid #dce3ed;border-radius:12px;background:#f4f6f8;" +
    "box-shadow:0 20px 90px #0007;overflow:hidden;";
  const frame = document.createElement("iframe");
  frame.title = "Tianchai 3D 白模编辑器";
  frame.style.cssText = "border:0;width:100%;height:100%;display:block";
  frame.src = `${EDITOR_URL.href}?embedded=1&v=${encodeURIComponent(EDITOR_VERSION)}`;
  dialog.append(frame);

  node.__tianchaiFrame = frame;
  let applied = false;
  let closed = false;
  let settingsArmed = false;
  const close = () => {
    if (closed) return;
    closed = true;
    window.removeEventListener("message", onMessage);
    try {
      frame.contentWindow?.postMessage({ type: "tianchai-dispose" }, location.origin);
    } catch {
      // ignore
    }
    if (node.__tianchaiFrame === frame) delete node.__tianchaiFrame;
    if (dialog.open) dialog.close();
    dialog.remove();
  };

  const onMessage = async (event) => {
    if (event.origin !== location.origin || event.source !== frame.contentWindow) return;
    const data = event.data ?? {};
    if (data.type === "tianchai-ready") {
      settingsArmed = true;
      const state = readEditorState(node);
      const settings = readSettings(node);
      frame.contentWindow?.postMessage(
        state
          ? { type: "tianchai-load", state, settings }
          : { type: "tianchai-load", preset: "01-lively", settings },
        location.origin,
      );
      return;
    }
    if (data.type === "tianchai-close") {
      close();
      return;
    }
    if (data.type === "tianchai-error") {
      toast(data.message || "编辑器发生错误", "error");
      return;
    }
    if (data.type !== "tianchai-apply" || applied) return;
    applied = true;
    try {
      const image = await uploadPng(data.payload?.image);
      const state = data.payload?.state;
      if (state) {
        writeEditorState(node, state);
        syncSettingsFromState(node, state);
      }
      const fileWidget = hiddenWidget(node, "preview_file");
      const typeWidget = hiddenWidget(node, "preview_type");
      if (!fileWidget || !typeWidget) throw new Error("节点缺少 preview_file 控件");
      fileWidget.value = image.subfolder ? `${image.subfolder}/${image.filename}` : image.filename;
      typeWidget.value = image.type;
      showNodePreview(node, image);
      try {
        node.graph?.change?.();
      } catch {
        // 序列化失败也不能让编辑弹窗卡住。
      }
      close();
      toast("已应用白模取景图");
    } catch (error) {
      applied = false;
      toast(error instanceof Error ? error.message : String(error), "error");
    }
  };

  window.addEventListener("message", onMessage);
  document.body.append(dialog);
  dialog.addEventListener("close", () => close());
  dialog.showModal();
}

app.registerExtension({
  name: "Tianchai.ClayEditor",
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== NODE_TYPE) return;
    const created = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      const result = created?.apply(this, arguments);
      const node = this;

      hiddenWidget(this, "preview_file");
      hiddenWidget(this, "preview_type");
      hiddenWidget(this, "editor_state");
      hiddenWidget(this, "aspect");
      hiddenWidget(this, "short_edge");

      const wrap = document.createElement("div");
      wrap.className = "tianchai-preview-wrap";
      wrap.style.cssText =
        "display:flex;flex-direction:column;align-items:stretch;width:100%;" +
        "padding:0;border:0;background:transparent;";

      wrap.style.pointerEvents = "none";
      const editButton = document.createElement("button");
      editButton.type = "button";
      editButton.style.pointerEvents = "auto";
      editButton.textContent = "编辑3D白模姿势";
      editButton.style.cssText =
        "width:100%;height:60px;flex:none;margin:0 0 24px 0;border:2px solid #a468eb;" +
        "border-radius:6px;background:#8d49fd;color:#fff;font-size:15px;" +
        "font-weight:700;cursor:pointer;";
      editButton.addEventListener("click", () => {
        void openEditor(this).catch((error) => toast(error.message, "error"));
      });

      const frame = document.createElement("div");
      frame.style.cssText =
        "width:100%;aspect-ratio:16 / 9;flex:none;overflow:hidden;border:1px solid #4b5563;" +
        "border-radius:6px;background:#252a2d;pointer-events:auto;cursor:grab;";
      const image = document.createElement("img");
      image.src = PRESET_IMAGE.href;
      image.draggable = false;
      image.addEventListener("dragstart", (event) => event.preventDefault());
      image.alt = PRESET_LABEL;
      image.style.cssText =
        "width:100%;height:100%;object-fit:contain;object-position:center;display:block;" +
        "pointer-events:none;-webkit-user-drag:none;user-select:none;";
      frame.addEventListener("dragstart", (event) => event.preventDefault());
      frame.append(image);

      // DOM 预览区不把拖动交给浏览器（否则会拖出图片），而是直接移动节点。
      let dragState = null;
      frame.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        event.preventDefault();
        event.stopPropagation();
        try { frame.setPointerCapture(event.pointerId); } catch { /* ignore */ }
        dragState = {
          startX: event.clientX,
          startY: event.clientY,
          nodeX: node.pos[0],
          nodeY: node.pos[1],
        };
        frame.style.cursor = "grabbing";
      });
      frame.addEventListener("pointermove", (event) => {
        if (!dragState) return;
        event.preventDefault();
        const scale = app.canvas?.ds?.scale || 1;
        node.pos[0] = dragState.nodeX + (event.clientX - dragState.startX) / scale;
        node.pos[1] = dragState.nodeY + (event.clientY - dragState.startY) / scale;
        app.canvas?.setDirty?.(true, true);
      });
      const endDrag = (event) => {
        if (!dragState) return;
        dragState = null;
        frame.style.cursor = "grab";
        try { frame.releasePointerCapture(event.pointerId); } catch { /* ignore */ }
        try { node.graph?.change?.(); } catch { /* ignore */ }
      };
      frame.addEventListener("pointerup", endDrag);
      frame.addEventListener("pointercancel", endDrag);

      const label = document.createElement("div");
      label.textContent = `预设：${PRESET_LABEL}`;
      label.style.cssText =
        "font-size:12px;font-weight:700;line-height:1.45;color:#ffffff;" +
        "text-align:center;padding:0 2px;margin-top:5px;";

      const settingsRow = document.createElement("div");
      settingsRow.style.pointerEvents = "auto";
      settingsRow.style.cssText =
        "display:flex;align-items:center;justify-content:space-between;gap:8px;" +
        "margin-top:5px;color:#ffffff;font-size:11px;font-weight:700;";
      const aspectLabel = document.createElement("label");
      aspectLabel.textContent = "比例";
      aspectLabel.style.cssText = "display:flex;align-items:center;gap:4px;";
      const aspectSelect = document.createElement("select");
      aspectSelect.style.cssText =
        "height:26px;border:1px solid #6b7280;border-radius:4px;background:#111827;" +
        "color:#ffffff;font-size:11px;font-weight:700;padding:0 4px;";
      for (const aspect of ASPECTS) {
        const option = document.createElement("option");
        option.value = aspect;
        option.textContent = aspect;
        aspectSelect.append(option);
      }
      aspectLabel.append(aspectSelect);
      const edgeLabel = document.createElement("label");
      edgeLabel.textContent = "短边";
      edgeLabel.style.cssText = "display:flex;align-items:center;gap:4px;";
      const edgeInput = document.createElement("input");
      edgeInput.type = "number";
      edgeInput.min = "256";
      edgeInput.max = "4096";
      edgeInput.step = "1";
      edgeInput.style.cssText =
        "width:64px;height:26px;border:1px solid #6b7280;border-radius:4px;" +
        "background:#111827;color:#ffffff;font-size:11px;font-weight:700;padding:0 4px;";
      edgeLabel.append(edgeInput);
      settingsRow.append(aspectLabel, edgeLabel);

      aspectSelect.addEventListener("change", () => {
        setNodeSettings(this, { aspect: aspectSelect.value }, true);
      });
      edgeInput.addEventListener("change", () => {
        setNodeSettings(this, { shortEdge: Number(edgeInput.value) }, true);
      });
      edgeInput.addEventListener("blur", () => {
        syncSettingsControls(this);
      });

      wrap.append(editButton, frame, label, settingsRow);
      this.addDOMWidget("tianchai_editor_ui", "editor", wrap, {
        serialize: false,
        getMinHeight: () => 330,
        getMaxHeight: () => 330,
      });
      // 预览图片区域不拦截鼠标：拖动预览框等同于拖动节点，而不是拖出图片。
      const detachPreviewPointer = () => {
        const host = wrap.closest(".dom-widget");
        if (host) host.style.pointerEvents = "none";
      };
      detachPreviewPointer();
      window.setTimeout(detachPreviewPointer, 0);
      if (!document.getElementById("tianchai-preview-pointer-css")) {
        const style = document.createElement("style");
        style.id = "tianchai-preview-pointer-css";
        style.textContent =
          ".dom-widget:has(.tianchai-preview-wrap){pointer-events:none !important;}" +
          ".tianchai-preview-wrap{pointer-events:none !important;}" +
          ".tianchai-preview-wrap button,.tianchai-preview-wrap select,.tianchai-preview-wrap input{pointer-events:auto !important;}";
        document.head.append(style);
      }
      this.__tianchaiPreviewImg = image;
      this.__tianchaiPreviewLabel = label;
      this.__tianchaiAspectSelect = aspectSelect;
      this.__tianchaiShortEdgeInput = edgeInput;
      syncSettingsControls(this);
      this.size = [320, 360];

      const configure = this.onConfigure;
      this.onConfigure = function (info) {
        const configured = configure?.apply(this, arguments);
        syncSettingsControls(this);
        const file = widget(this, "preview_file")?.value;
        if (file) {
          const slash = String(file).lastIndexOf("/");
          const subfolder = slash >= 0 ? String(file).slice(0, slash) : "";
          const filename = slash >= 0 ? String(file).slice(slash + 1) : String(file);
          showNodePreview(this, { filename, subfolder, type: "input" });
        }
        try {
          this.setSize([320, 360]);
        } catch {
          // ignore
        }
        return configured;
      };
      return result;
    };
  },
});
