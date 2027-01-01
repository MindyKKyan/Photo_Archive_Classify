"""Optional local vision backends. Photos are never uploaded."""

from __future__ import annotations

import os
import urllib.request
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image

from .constants import DEFAULT_CONTENT_LABELS

CACHE_DIR = Path(os.environ.get("PHOTO_ARCHIVE_CACHE", Path.home() / ".cache" / "photo_archive"))

YUNET_NAME = "face_detection_yunet_2023mar.onnx"
SFACE_NAME = "face_recognition_sface_2021dec.onnx"
YUNET_URL = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
SFACE_URL = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx"

CLIP_REPO = "https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/main"
CLIP_FILES = {
    "vision": "onnx/vision_model_quantized.onnx",
    "text": "onnx/text_model_quantized.onnx",
    "tokenizer": "tokenizer.json",
}

INSTALL_HINT = (
    "Install the local vision extra first: pip install -r requirements-vision.txt. "
    "The first content or face run may download model weights. Photos stay on this computer."
)

# Test hooks. When set, classify uses these instead of downloading models.
FACE_COUNTER: Callable[[Image.Image], int] | None = None
FACE_EMBEDDER: Callable[[Image.Image], list[np.ndarray]] | None = None
CONTENT_CLASSIFIER: Callable[[Image.Image, list[str]], str] | None = None


class VisionUnavailable(RuntimeError):
    pass


def vision_packages_status() -> dict[str, bool]:
    status = {"opencv": False, "onnxruntime": False, "tokenizers": False}
    try:
        import cv2  # noqa: F401

        status["opencv"] = True
    except Exception:
        pass
    try:
        import onnxruntime  # noqa: F401

        status["onnxruntime"] = True
    except Exception:
        pass
    try:
        import tokenizers  # noqa: F401

        status["tokenizers"] = True
    except Exception:
        pass
    return status


def require_vision(mode: str) -> None:
    if mode == "content" and CONTENT_CLASSIFIER is not None:
        return
    if mode == "faces" and FACE_COUNTER is not None:
        return
    if mode == "people" and FACE_EMBEDDER is not None:
        return

    status = vision_packages_status()
    missing = [name for name, ready in status.items() if not ready]
    if mode in {"faces", "people"}:
        missing = [name for name in missing if name == "opencv"]
    if missing:
        raise VisionUnavailable(f"{mode} needs local vision packages ({', '.join(missing)} missing). {INSTALL_HINT}")


def _download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size > 0:
        return dest
    tmp = dest.with_suffix(dest.suffix + ".part")
    try:
        urllib.request.urlretrieve(url, tmp)
        tmp.replace(dest)
    except Exception as exc:
        if tmp.exists():
            tmp.unlink()
        raise VisionUnavailable(f"Could not download local model from {url}: {exc}") from exc
    return dest


def model_path(name: str) -> Path:
    return CACHE_DIR / "models" / name


def ensure_face_models() -> tuple[Path, Path]:
    require_vision("faces")
    yunet = _download(YUNET_URL, model_path(YUNET_NAME))
    sface = _download(SFACE_URL, model_path(SFACE_NAME))
    return yunet, sface


def ensure_clip_models() -> dict[str, Path]:
    require_vision("content")
    paths = {}
    for key, relative in CLIP_FILES.items():
        filename = relative.replace("/", "_")
        paths[key] = _download(f"{CLIP_REPO}/{relative}", model_path(f"clip_{filename}"))
    return paths


def _bgr(image: Image.Image) -> np.ndarray:
    rgb = np.asarray(image.convert("RGB"))
    return rgb[:, :, ::-1].copy()


def detect_faces(image: Image.Image) -> list[np.ndarray]:
    if FACE_COUNTER is not None and FACE_EMBEDDER is None:
        # Count-only stub used by tests; return dummy boxes.
        return [np.zeros(15, dtype=np.float32) for _ in range(int(FACE_COUNTER(image)))]

    import cv2

    yunet, _ = ensure_face_models()
    frame = _bgr(image)
    height, width = frame.shape[:2]
    detector = cv2.FaceDetectorYN.create(str(yunet), "", (width, height), 0.7, 0.3, 5000)
    detector.setInputSize((width, height))
    _, faces = detector.detect(frame)
    if faces is None:
        return []
    return [face for face in faces]


def count_faces(image: Image.Image) -> int:
    if FACE_COUNTER is not None:
        return int(FACE_COUNTER(image))
    return len(detect_faces(image))


def face_count_label(count: int) -> str:
    if count <= 0:
        return "no-face"
    if count == 1:
        return "single"
    return "multiple"


def embed_faces(image: Image.Image) -> list[np.ndarray]:
    if FACE_EMBEDDER is not None:
        return list(FACE_EMBEDDER(image))

    import cv2

    _, sface = ensure_face_models()
    faces = detect_faces(image)
    if not faces:
        return []
    recognizer = cv2.FaceRecognizerSF.create(str(sface), "")
    frame = _bgr(image)
    embeddings = []
    for face in faces:
        aligned = recognizer.alignCrop(frame, face)
        feature = recognizer.feature(aligned)
        embeddings.append(np.asarray(feature).reshape(-1))
    return embeddings


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0:
        return 0.0
    return float(np.dot(a, b) / denom)


def cluster_embeddings(embeddings: list[np.ndarray], threshold: float = 0.363) -> list[int]:
    """Greedy clustering. Returns a cluster index for each embedding."""
    centers: list[np.ndarray] = []
    members: list[list[np.ndarray]] = []
    labels: list[int] = []
    for embedding in embeddings:
        best_index = -1
        best_score = threshold
        for index, center in enumerate(centers):
            score = cosine_similarity(embedding, center)
            if score >= best_score:
                best_score = score
                best_index = index
        if best_index < 0:
            centers.append(embedding.copy())
            members.append([embedding])
            labels.append(len(centers) - 1)
            continue
        members[best_index].append(embedding)
        stacked = np.stack(members[best_index], axis=0)
        centers[best_index] = stacked.mean(axis=0)
        labels.append(best_index)
    return labels


class ClipContentModel:
    def __init__(self) -> None:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        paths = ensure_clip_models()
        self.vision = ort.InferenceSession(str(paths["vision"]), providers=["CPUExecutionProvider"])
        self.text = ort.InferenceSession(str(paths["text"]), providers=["CPUExecutionProvider"])
        self.tokenizer = Tokenizer.from_file(str(paths["tokenizer"]))
        self.tokenizer.enable_truncation(max_length=77)
        self.tokenizer.enable_padding(length=77)

    def _image_tensor(self, image: Image.Image) -> np.ndarray:
        rgb = image.convert("RGB").resize((224, 224), Image.Resampling.BICUBIC)
        arr = np.asarray(rgb).astype(np.float32) / 255.0
        mean = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
        std = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)
        arr = (arr - mean) / std
        return np.transpose(arr, (2, 0, 1))[None, ...]

    def _embed_image(self, image: Image.Image) -> np.ndarray:
        inputs = {self.vision.get_inputs()[0].name: self._image_tensor(image)}
        outputs = self.vision.run(None, inputs)
        vector = np.asarray(outputs[0]).reshape(-1)
        # Some exports return pooled output as the second tensor.
        if vector.size > 1024 and len(outputs) > 1:
            vector = np.asarray(outputs[1]).reshape(-1)
        norm = np.linalg.norm(vector)
        return vector / norm if norm else vector

    def _embed_text(self, label: str) -> np.ndarray:
        encoded = self.tokenizer.encode(f"a photo of {label}")
        ids = np.array([encoded.ids], dtype=np.int64)
        feed = {self.text.get_inputs()[0].name: ids}
        outputs = self.text.run(None, feed)
        vector = np.asarray(outputs[0]).reshape(-1)
        if vector.size > 1024 and len(outputs) > 1:
            vector = np.asarray(outputs[1]).reshape(-1)
        norm = np.linalg.norm(vector)
        return vector / norm if norm else vector

    def classify(self, image: Image.Image, labels: list[str]) -> str:
        image_vec = self._embed_image(image)
        scores = [cosine_similarity(image_vec, self._embed_text(label)) for label in labels]
        return labels[int(np.argmax(scores))]


_CLIP: ClipContentModel | None = None


def classify_content(image: Image.Image, labels: list[str] | None = None) -> str:
    chosen = list(labels or DEFAULT_CONTENT_LABELS)
    if CONTENT_CLASSIFIER is not None:
        return CONTENT_CLASSIFIER(image, chosen)
    global _CLIP
    require_vision("content")
    if _CLIP is None:
        _CLIP = ClipContentModel()
    return _CLIP.classify(image, chosen)
