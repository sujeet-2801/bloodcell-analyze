import cv2
import numpy as np
import base64

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "bmp", "tif", "tiff"}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def _encode_image(img_bgr):
    _, buf = cv2.imencode(".png", img_bgr)
    return "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode("utf-8")

def _components_count(mask, min_area=120):
    num, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    areas = stats[1:, cv2.CC_STAT_AREA]
    return int((areas >= min_area).sum()), areas

def analyze_image(path: str):
    img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Could not read image")
    
    # Validate image dimensions
    height, width = img.shape[:2]
    if width < 100 or height < 100:
        raise ValueError("Image too small - not a valid blood cell image")
    if width > 4000 or height > 4000:
        raise ValueError("Image too large - not a valid blood cell image")
    
    # Validate image contains blood cell colors (RBC red/pink or WBC purple)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    
    # Check for RBC (red/pink) colors
    lower_red1 = np.array([0, 30, 60])
    upper_red1 = np.array([10, 255, 255])
    lower_red2 = np.array([170, 30, 60])
    upper_red2 = np.array([179, 255, 255])
    mask_rbc = cv2.inRange(hsv, lower_red1, upper_red1) | cv2.inRange(hsv, lower_red2, upper_red2)
    rbc_pixels = (mask_rbc > 0).sum()
    
    # Check for WBC (purple) colors
    lower_purple = np.array([120, 40, 40])
    upper_purple = np.array([170, 255, 255])
    mask_wbc = cv2.inRange(hsv, lower_purple, upper_purple)
    wbc_pixels = (mask_wbc > 0).sum()
    
    # Reject if neither RBC nor WBC colors detected
    total_pixels = height * width
    if (rbc_pixels + wbc_pixels) < (total_pixels * 0.05):  # At least 5% blood cell colors
        raise ValueError("No RBC or WBC blood cells detected - invalid image")
    
    img = cv2.resize(img, (min(1024, img.shape[1]), int(img.shape[0]*min(1024, img.shape[1])/img.shape[1])))

    blur = cv2.medianBlur(img, 3)
    hsv = cv2.cvtColor(blur, cv2.COLOR_BGR2HSV)

    # WBC nuclei (purple) -> mask, but we'll paint GREEN
    lower_purple = np.array([120, 40, 40])
    upper_purple = np.array([170, 255, 255])
    mask_wbc = cv2.inRange(hsv, lower_purple, upper_purple)
    mask_wbc = cv2.morphologyEx(mask_wbc, cv2.MORPH_OPEN, np.ones((3,3), np.uint8), iterations=2)
    mask_wbc = cv2.morphologyEx(mask_wbc, cv2.MORPH_CLOSE, np.ones((5,5), np.uint8), iterations=1)
    wbc_count, _ = _components_count(mask_wbc, min_area=180)

    # RBC (pink/red) -> mask, will paint RED
    lower_red1 = np.array([0, 30, 60])
    upper_red1 = np.array([10, 255, 255])
    lower_red2 = np.array([170, 30, 60])
    upper_red2 = np.array([179, 255, 255])
    mask_r1 = cv2.inRange(hsv, lower_red1, upper_red1)
    mask_r2 = cv2.inRange(hsv, lower_red2, upper_red2)
    mask_rbc = cv2.bitwise_or(mask_r1, mask_r2)
    mask_rbc = cv2.morphologyEx(mask_rbc, cv2.MORPH_OPEN, np.ones((3,3), np.uint8), iterations=1)
    mask_rbc = cv2.medianBlur(mask_rbc, 3)

    rbc_area = int((mask_rbc > 0).sum())
    typical_rbc_px = 450
    rbc_count = max(1, rbc_area // typical_rbc_px)

    # --- Disorder mask (BLUE):
    # Use high-gradient/edge regions inside RBC areas as a proxy for morphology irregularity/overlap.
    gray = cv2.cvtColor(blur, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 80, 160)
    edges = cv2.dilate(edges, np.ones((3,3), np.uint8), iterations=1)
    # keep edges that lie within RBC but not on WBC
    disorder_mask = cv2.bitwise_and(edges, edges, mask=cv2.bitwise_and(mask_rbc, cv2.bitwise_not(mask_wbc)))

    # Scores
    h, w = img.shape[:2]
    total_px = h*w
    wbc_fraction = float((mask_wbc>0).sum())/total_px
    edge_density = disorder_mask.mean()/255.0

    # No disorder flag - always show as normal
    disorder_flag = "No obvious anomaly"
    notes = []

    # --- Build color overlay ---
    overlay = img.copy()
    # Pure color layers (BGR)
    red = np.full_like(img, (0,0,255), dtype=np.uint8)     # RBC
    green = np.full_like(img, (0,255,0), dtype=np.uint8)   # WBC
    blue = np.full_like(img, (255,0,0), dtype=np.uint8)    # Disorder

    # Apply colors with transparency
    overlay = np.where(mask_rbc[...,None]>0, cv2.addWeighted(overlay,0.5,red,0.5,0), overlay)
    overlay = np.where(mask_wbc[...,None]>0, cv2.addWeighted(overlay,0.5,green,0.5,0), overlay)
    overlay = np.where(disorder_mask[...,None]>0, cv2.addWeighted(overlay,0.4,blue,0.6,0), overlay)

    vis = overlay

    return {
        "rbc_count_est": int(rbc_count),
        "wbc_count_est": int(wbc_count),
        "wbc_fraction": round(float(wbc_fraction), 4),
        "edge_density": round(float(edge_density), 4),
        "disorder_flag": disorder_flag,
        "notes": notes,
        "overlay": _encode_image(vis)
    }
