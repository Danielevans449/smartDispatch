import cv2
import numpy as np
from datetime import datetime
from PIL import Image, ImageOps

CONF_MIN = 0.65        # model sudah memfilter di 0.5, jadi 0.5-0.65 dianggap ragu
REVIEW_RATIO = 0.20    # >20% objek ragu -> wajib review manual
MEAN_CONF_MIN = 0.70   # rata-rata confidence rendah -> wajib review
BIG_OVERRIDE = 0.10    # koreksi petugas >10% dari hasil AI -> ditandai

_face = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)

def sanitize_image(pil_img):
    """Privasi: buang EXIF (GPS dll) dan blur wajah sebelum foto disimpan."""
    img = ImageOps.exif_transpose(pil_img).convert("RGB")
    arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY)
    faces = _face.detectMultiScale(gray, 1.1, 5)
    for (x, y, w, h) in faces:
        arr[y:y+h, x:x+w] = cv2.GaussianBlur(arr[y:y+h, x:x+w], (51, 51), 0)
    return Image.fromarray(cv2.cvtColor(arr, cv2.COLOR_BGR2RGB)), len(faces)

def assess(confidences):
    n = len(confidences)
    if n == 0:
        return {"count": 0, "mean_conf": 0.0, "low_conf": 0,
                "needs_review": True, "reason": "tidak ada objek terdeteksi"}
    mean_conf = float(np.mean(confidences))
    low = int(sum(c < CONF_MIN for c in confidences))
    reasons = []
    if low / n > REVIEW_RATIO:
        reasons.append(f"{low}/{n} objek confidence rendah")
    if mean_conf < MEAN_CONF_MIN:
        reasons.append(f"rata-rata confidence {mean_conf:.2f}")
    return {"count": n, "mean_conf": round(mean_conf, 3), "low_conf": low,
            "needs_review": bool(reasons), "reason": "; ".join(reasons)}

def can_confirm(assessment, reviewed_by_human):
    return (not assessment["needs_review"]) or reviewed_by_human

def audit_entry(user, do_id, ai_count, final_count, assessment, faces_blurred):
    diff = abs(final_count - ai_count)
    return {
        "waktu": datetime.now().isoformat(timespec="seconds"),
        "user": user, "do_id": do_id,
        "ai_count": ai_count, "final_count": final_count,
        "dikoreksi": diff > 0,
        "koreksi_besar": diff / max(ai_count, 1) > BIG_OVERRIDE,
        "mean_conf": assessment["mean_conf"],
        "perlu_review": assessment["needs_review"],
        "wajah_diblur": faces_blurred,
    }