# Follow the woman on the right: pose landmarks on a moving crop centred on her.
import sys, subprocess, numpy as np, json
import mediapipe as mp
from mediapipe.tasks import python as mpt
from mediapipe.tasks.python import vision
src, model, out = sys.argv[1], sys.argv[2], sys.argv[3]
W, H = 720, 1280
HW, HH = 190, 300                 # crop half-width / half-height
cx, cy = float(sys.argv[4]), float(sys.argv[5])
opts = vision.PoseLandmarkerOptions(
    base_options=mpt.BaseOptions(model_asset_path=model),
    running_mode=vision.RunningMode.IMAGE, num_poses=1,
    min_pose_detection_confidence=0.3, min_pose_presence_confidence=0.3,
    output_segmentation_masks=True)
lmk = vision.PoseLandmarker.create_from_options(opts)
p = subprocess.Popen(["ffmpeg","-v","error","-i",src,"-f","rawvideo","-pix_fmt","rgb24","-"], stdout=subprocess.PIPE)
rec = []; masks = []; fr = 0
while True:
    buf = p.stdout.read(W*H*3)
    if len(buf) < W*H*3: break
    frame = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
    x0, y0 = int(round(cx-HW)), int(round(cy-HH))
    canvas = np.zeros((2*HH, 2*HW, 3), np.uint8)
    sx0, sy0 = max(0,x0), max(0,y0); sx1, sy1 = min(W,x0+2*HW), min(H,y0+2*HH)
    canvas[sy0-y0:sy1-y0, sx0-x0:sx1-x0] = frame[sy0:sy1, sx0:sx1]
    big = np.ascontiguousarray(np.repeat(np.repeat(canvas, 2, 0), 2, 1))   # 2x upscale helps small subjects
    res = lmk.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=big))
    if res.pose_landmarks:
        pl = res.pose_landmarks[0]
        pts = [[x0 + l.x*2*HW, y0 + l.y*2*HH, l.visibility] for l in pl]
        a = np.array(pts)
        ncx = (a[11,0]+a[12,0]+a[23,0]+a[24,0])/4; ncy = (a[11,1]+a[12,1]+a[23,1]+a[24,1])/4
        if abs(ncx-cx) < 60 and abs(ncy-cy) < 80:      # reject jumps to the other woman
            cx, cy = 0.7*ncx + 0.3*cx, 0.7*ncy + 0.3*cy
            m = res.segmentation_masks[0].numpy_view()[::2, ::2]; m = m.reshape(m.shape[0], m.shape[1])
            rec.append({"f": fr, "x0": x0, "y0": y0, "pts": pts}); masks.append((m*255).astype(np.uint8))
        else:
            rec.append({"f": fr, "x0": x0, "y0": y0, "pts": None, "jump": [ncx, ncy]}); masks.append(np.zeros((2*HH,2*HW),np.uint8))
    else:
        rec.append({"f": fr, "x0": x0, "y0": y0, "pts": None}); masks.append(np.zeros((2*HH,2*HW),np.uint8))
    fr += 1
json.dump(rec, open(out, "w"))
np.save(out.replace(".json", "_masks.npy"), np.stack(masks))
ok = sum(r["pts"] is not None for r in rec)
print("frames", fr, "tracked", ok, "missing", fr-ok, "jumps", sum("jump" in r for r in rec))
