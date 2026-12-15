#!/usr/bin/env python3
"""Wan 2.2 video generation through fal.ai.

Modes (picked from the inputs):
  text-to-video   prompt only
  image-to-video  prompt + --image (local file or URL), optional --end-image
  video-to-video  prompt + --video (pro preset only)

Presets:
  fast   Wan 2.2 5B FastWan          text-to-video only, cheapest, for drafts
  turbo  Wan 2.2 A14B turbo           text/image-to-video, fixed settings
  pro    Wan 2.2 A14B (full control)  text/image/video-to-video, length, fps, steps

Safety: without --yes nothing is sent for generation. The script prints the
endpoint, the request and a price estimate (live fal.ai pricing). With --yes it
submits, records the job in output/wan22/jobs.jsonl before waiting, polls the
queue and downloads the MP4. If waiting is interrupted, --resume fetches the
same job again instead of paying for a new one.

Auth: FAL_KEY environment variable if set ("Authorization: Key ..."). In the
Claude cloud session the network proxy adds the key for fal.ai hosts.
Standard library only.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import mimetypes
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

QUEUE_BASE = "https://queue.fal.run"
API_BASE = "https://api.fal.ai/v1"
REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO_ROOT / "output" / "wan22"
JOBS_FILE = "jobs.jsonl"
USER_AGENT = "claude-montage-wan22/1.0"
MAX_INLINE_BYTES = 20 * 1024 * 1024  # our own cap for files sent inline as data URIs
CACHE_TTL = 24 * 3600  # fal model metadata (prices, schemas) is cached for a day
RETRY_WAITS = (2, 5, 10)  # seconds between retries of GET requests (429 / 5xx)

PRESETS: dict[str, dict] = {
    "fast": {
        "about": "Wan 2.2 5B FastWan: cheapest drafts, text-to-video only",
        "t2v": "fal-ai/wan/v2.2-5b/text-to-video/fast-wan",
    },
    "turbo": {
        "about": "Wan 2.2 A14B turbo: good quality, flat price per video, few settings",
        "t2v": "fal-ai/wan/v2.2-a14b/text-to-video/turbo",
        "i2v": "fal-ai/wan/v2.2-a14b/image-to-video/turbo",
    },
    "pro": {
        "about": "Wan 2.2 A14B: full control (length, fps, steps), priced per second",
        "t2v": "fal-ai/wan/v2.2-a14b/text-to-video",
        "i2v": "fal-ai/wan/v2.2-a14b/image-to-video",
        "v2v": "fal-ai/wan/v2.2-a14b/video-to-video",
    },
}
MODE_NAMES = {"t2v": "text-to-video", "i2v": "image-to-video", "v2v": "video-to-video"}

# Read from the fal.ai pricing API on 2026-12-15; used only when the live call fails.
FALLBACK_PRICES = {
    "fal-ai/wan/v2.2-5b/text-to-video/fast-wan": (0.025, "videos"),
    "fal-ai/wan/v2.2-a14b/text-to-video/turbo": (0.10, "videos"),
    "fal-ai/wan/v2.2-a14b/image-to-video/turbo": (0.10, "videos"),
    "fal-ai/wan/v2.2-a14b/text-to-video": (0.08, "seconds"),
    "fal-ai/wan/v2.2-a14b/image-to-video": (0.08, "seconds"),
    "fal-ai/wan/v2.2-a14b/video-to-video": (0.08, "seconds"),
    "fal-ai/wan/v2.2-5b/text-to-video": (0.15, "videos"),
    "fal-ai/wan/v2.2-5b/image-to-video": (0.15, "videos"),
}

# CLI option -> fal input field
OPTION_FIELDS = {
    "negative": "negative_prompt",
    "image": "image_url",
    "end_image": "end_image_url",
    "video": "video_url",
    "aspect": "aspect_ratio",
    "resolution": "resolution",
    "seed": "seed",
    "fps": "frames_per_second",
    "steps": "num_inference_steps",
    "strength": "strength",
    "expand_prompt": "enable_prompt_expansion",
}


class WanError(Exception):
    pass


# ---------------------------------------------------------------- HTTP helpers

def _fal_headers() -> dict:
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    key = os.environ.get("FAL_KEY")
    if key:
        headers["Authorization"] = f"Key {key}"
    return headers


def fal_request(method: str, url: str, body: dict | None = None, timeout: int = 60) -> dict:
    """JSON request to a fal.ai host (queue.fal.run / api.fal.ai)."""
    host = urllib.parse.urlparse(url).hostname or ""
    if not (host == "fal.run" or host.endswith(".fal.run") or host.endswith(".fal.ai")):
        raise WanError(f"refusing to send fal credentials to {host}")
    headers = _fal_headers()
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    # Only reads are retried: a repeated POST could start (and charge) a second job.
    waits = RETRY_WAITS if method == "GET" else ()
    for attempt in range(len(waits) + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
            return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            if exc.code in (429, 502, 503, 504) and attempt < len(waits):
                time.sleep(waits[attempt])
                continue
            raise WanError(f"HTTP {exc.code} from {url}: {detail[:2000]}") from None
        except urllib.error.URLError as exc:
            if attempt < len(waits):
                time.sleep(waits[attempt])
                continue
            raise WanError(f"cannot reach {url}: {exc.reason}") from None
    raise WanError(f"no answer from {url}")


def download(url: str, dest: Path, timeout: int = 300) -> None:
    """Plain download (no credentials sent)."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=timeout) as resp, open(tmp, "wb") as fh:
        shutil.copyfileobj(resp, fh)
    tmp.replace(dest)


# ------------------------------------------------------------ fal metadata

class MetaCache:
    """Small on-disk cache for fal model metadata, to stay under fal's rate limit."""

    def __init__(self, path: Path | None):
        self.path = path
        self.data: dict = {}
        if path and path.exists():
            try:
                self.data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.data = {}

    def get(self, kind: str, key: str):
        entry = self.data.get(kind, {}).get(key)
        if entry and time.time() - entry.get("at", 0) < CACHE_TTL:
            return entry["value"]
        return None

    def put(self, kind: str, key: str, value) -> None:
        self.data.setdefault(kind, {})[key] = {"at": time.time(), "value": value}
        if not self.path:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.data), encoding="utf-8")
        except OSError:
            pass


CACHE = MetaCache(DEFAULT_OUT / ".cache" / "fal_meta.json")


def fetch_prices(endpoints: list[str]) -> dict[str, tuple[float | None, str | None, str]]:
    """{endpoint: (unit_price, unit, source)}; one API call for all uncached endpoints."""
    result: dict = {}
    missing = []
    for ep in endpoints:
        cached = CACHE.get("price", ep)
        if cached:
            result[ep] = (cached[0], cached[1], "fal.ai pricing, cached today")
        else:
            missing.append(ep)
    if missing:
        try:
            q = urllib.parse.urlencode([("endpoint_id", ep) for ep in missing])
            data = fal_request("GET", f"{API_BASE}/models/pricing?{q}", timeout=30)
            for item in data.get("prices", []):
                ep = item.get("endpoint_id")
                if ep in missing:
                    price, unit = float(item["unit_price"]), str(item["unit"])
                    CACHE.put("price", ep, [price, unit])
                    result[ep] = (price, unit, "live fal.ai pricing")
        except (WanError, KeyError, ValueError, TypeError):
            pass
    for ep in endpoints:
        if ep in result:
            continue
        if ep in FALLBACK_PRICES:
            price, unit = FALLBACK_PRICES[ep]
            result[ep] = (price, unit, "price saved on 2026-12-15 (live pricing unavailable)")
        else:
            result[ep] = (None, None, "price unknown: check the model page on fal.ai")
    return result


def fetch_price(endpoint: str) -> tuple[float | None, str | None, str]:
    return fetch_prices([endpoint])[endpoint]


def fetch_input_schema(endpoint: str) -> dict | None:
    """The endpoint's input JSON schema from fal's model API, or None."""
    cached = CACHE.get("schema", endpoint)
    if cached:
        return cached
    try:
        q = urllib.parse.urlencode({"endpoint_id": endpoint, "expand": "openapi-3.0"})
        data = fal_request("GET", f"{API_BASE}/models?{q}", timeout=60)
    except WanError:
        return None
    for model in data.get("models", []):
        if model.get("endpoint_id") != endpoint:
            continue
        spec = model.get("openapi") or {}
        schemas = spec.get("components", {}).get("schemas", {})
        post = spec.get("paths", {}).get(f"/{endpoint}", {}).get("post", {})
        ref = (
            post.get("requestBody", {}).get("content", {}).get("application/json", {})
            .get("schema", {}).get("$ref", "")
        )
        name = ref.rsplit("/", 1)[-1]
        schema = schemas.get(name)
        if schema is None:
            inputs = [s for n, s in schemas.items() if n.endswith("Input")]
            schema = inputs[0] if len(inputs) == 1 else None
        if schema is not None:
            CACHE.put("schema", endpoint, schema)
        return schema
    return None


def _prop_types(prop: dict) -> list[dict]:
    """Flatten a property's type alternatives (anyOf) without the null option."""
    options = prop.get("anyOf") or [prop]
    return [o for o in options if o.get("type") != "null"]


def coerce(value: str, prop: dict):
    """Turn a CLI string into the type the schema asks for."""
    for opt in _prop_types(prop):
        kind = opt.get("type")
        try:
            if kind == "integer":
                return int(value)
            if kind == "number":
                return float(value)
            if kind == "boolean":
                low = value.strip().lower()
                if low in ("true", "1", "yes", "on"):
                    return True
                if low in ("false", "0", "no", "off"):
                    return False
                continue
            if kind == "string":
                return value
        except ValueError:
            continue
    return value


def validate(payload: dict, schema: dict | None, endpoint: str) -> list[str]:
    """Errors for fields the endpoint does not take or values out of range."""
    if not schema:
        return []
    props = schema.get("properties", {})
    errors = []
    for key in schema.get("required", []):
        if key not in payload:
            errors.append(f"{endpoint} needs '{key}'")
    for key, value in payload.items():
        if key not in props:
            errors.append(f"{endpoint} does not take '{key}'")
            continue
        prop = props[key]
        for opt in _prop_types(prop) + [prop]:
            if "enum" in opt and value not in opt["enum"]:
                errors.append(f"{key}={value!r}: allowed {opt['enum']}")
                break
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                lo, hi = opt.get("minimum"), opt.get("maximum")
                if lo is not None and value < lo or hi is not None and value > hi:
                    errors.append(f"{key}={value}: allowed range {lo}..{hi}")
                    break
    return errors


def schema_default(schema: dict | None, key: str):
    if not schema:
        return None
    prop = schema.get("properties", {}).get(key, {})
    return prop.get("default")


# ------------------------------------------------------------------ inputs

def as_url(value: str) -> tuple[str, str]:
    """(url_or_data_uri, description). Local files become data URIs."""
    if value.startswith(("http://", "https://", "data:")):
        return value, value if not value.startswith("data:") else "data URI"
    path = Path(value).expanduser()
    if not path.is_file():
        raise WanError(f"file not found: {value}")
    size = path.stat().st_size
    if size > MAX_INLINE_BYTES:
        raise WanError(
            f"{path.name} is {size / 1e6:.1f} MB; files over "
            f"{MAX_INLINE_BYTES // 1024 // 1024} MB must be given as an https URL"
        )
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}", f"{path.name} ({size / 1e6:.2f} MB, sent inline)"


def frames_for_seconds(seconds: float, fps: int) -> int:
    """Wan frame counts are 4n+1 (81 = 5 s at 16 fps)."""
    n = max(1, round(seconds * fps / 4))
    return 4 * n + 1


def pick_mode(args) -> str:
    if args.video:
        return "v2v"
    if args.image:
        return "i2v"
    if args.end_image:
        raise WanError("--end-image needs --image (the first frame)")
    return "t2v"


def build_request(args, schema_loader=None) -> dict:
    """Endpoint, payload and notes for the request, validated against fal's schema."""
    schema_loader = schema_loader or fetch_input_schema
    mode = pick_mode(args)
    if args.endpoint:
        endpoint = args.endpoint
    else:
        preset = PRESETS[args.preset]
        if mode not in preset:
            have = ", ".join(MODE_NAMES[m] for m in ("t2v", "i2v", "v2v") if m in preset)
            others = [p for p, v in PRESETS.items() if mode in v]
            raise WanError(
                f"preset '{args.preset}' has no {MODE_NAMES[mode]} (it has: {have}); "
                f"use --preset {' or '.join(others)}"
            )
        endpoint = preset[mode]

    schema = schema_loader(endpoint)
    notes = []
    if schema is None:
        notes.append("could not load the endpoint's schema from fal.ai; request is not pre-checked")
    props = (schema or {}).get("properties", {})

    payload: dict = {"prompt": args.prompt}
    sources = {}
    for opt, field in OPTION_FIELDS.items():
        value = getattr(args, opt, None)
        if value is None or value is False:
            continue
        if field in ("image_url", "end_image_url", "video_url"):
            value, desc = as_url(value)
            sources[field] = desc
        payload[field] = value

    if args.seconds is not None:
        if schema is not None and "num_frames" not in props:
            raise WanError(
                f"{endpoint} has a fixed length (no num_frames); "
                "use --preset pro (or fast) to set --seconds"
            )
        fps = args.fps or schema_default(schema, "frames_per_second") or 16
        payload["num_frames"] = frames_for_seconds(args.seconds, fps)

    for item in args.param or []:
        if "=" not in item:
            raise WanError(f"--param needs key=value, got {item!r}")
        key, raw = item.split("=", 1)
        payload[key] = coerce(raw, props.get(key, {"type": "string"}))

    errors = validate(payload, schema, endpoint)
    if errors:
        raise WanError("request does not fit the endpoint:\n  - " + "\n  - ".join(errors))

    return {"endpoint": endpoint, "mode": mode, "payload": payload,
            "schema": schema, "sources": sources, "notes": notes}


def estimate_seconds(payload: dict, schema: dict | None) -> float | None:
    """Clip length in seconds (frames / fps). Interpolation keeps the length
    when adjust_fps_for_interpolation is on (fal's default)."""
    frames = payload.get("num_frames", schema_default(schema, "num_frames"))
    fps = payload.get("frames_per_second", schema_default(schema, "frames_per_second"))
    if not frames or not fps:
        return None
    adjust = payload.get("adjust_fps_for_interpolation",
                         schema_default(schema, "adjust_fps_for_interpolation"))
    interp = payload.get("num_interpolated_frames",
                         schema_default(schema, "num_interpolated_frames")) or 0
    if adjust is False and interp:
        frames = frames + (frames - 1) * interp
    return frames / fps


def estimate_cost(unit_price: float | None, unit: str | None, seconds: float | None) -> float | None:
    if unit_price is None:
        return None
    if unit == "videos":
        return unit_price
    if unit == "seconds" and seconds:
        return unit_price * seconds
    return None


# ------------------------------------------------------------- jobs & queue

def short(value):
    """Hide base64 bodies of inline files; keep everything else as is."""
    if isinstance(value, str) and value.startswith("data:"):
        return value.split(",", 1)[0] + ",<base64 omitted>"
    return value


def printable(payload: dict) -> dict:
    return {k: short(v) for k, v in payload.items()}


def record_job(out_dir: Path, entry: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / JOBS_FILE, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def find_job(out_dir: Path, request_id: str) -> dict:
    path = out_dir / JOBS_FILE
    if not path.exists():
        raise WanError(f"no job log at {path}")
    jobs: dict[str, dict] = {}
    order = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        rid = entry["request_id"]
        if rid not in jobs:
            order.append(rid)
        jobs.setdefault(rid, {}).update(entry)
    if request_id == "last":
        if not order:
            raise WanError("job log is empty")
        request_id = order[-1]
    if request_id not in jobs:
        raise WanError(f"request {request_id} is not in {path}")
    return jobs[request_id]


def submit(endpoint: str, payload: dict) -> dict:
    return fal_request("POST", f"{QUEUE_BASE}/{endpoint}", payload, timeout=120)


def wait_for(job: dict, poll: float, timeout: float) -> None:
    status_url = job["status_url"]
    sep = "&" if "?" in status_url else "?"
    started = time.monotonic()
    seen_logs = 0
    last = None
    while True:
        status = fal_request("GET", f"{status_url}{sep}logs=1", timeout=60)
        state = status.get("status")
        logs = status.get("logs") or []
        for log in logs[seen_logs:]:
            msg = log.get("message") if isinstance(log, dict) else str(log)
            if msg:
                print(f"    log: {msg}")
        seen_logs = max(seen_logs, len(logs))
        label = state
        if state == "IN_QUEUE" and status.get("queue_position") is not None:
            label = f"IN_QUEUE (position {status['queue_position']})"
        if label != last:
            print(f"  [{time.monotonic() - started:5.0f}s] {label}")
            last = label
        if state == "COMPLETED":
            if status.get("error"):
                raise WanError(f"fal reports an error: {status['error']}")
            return
        if state not in ("IN_QUEUE", "IN_PROGRESS"):
            raise WanError(f"unexpected status: {json.dumps(status)[:500]}")
        if time.monotonic() - started > timeout:
            raise TimeoutError
        time.sleep(poll)


def probe(path: Path) -> str:
    if not shutil.which("ffprobe"):
        return ""
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height,r_frame_rate,nb_frames:format=duration",
             "-of", "json", str(path)],
            capture_output=True, text=True, timeout=30, check=True,
        ).stdout
        info = json.loads(out)
        st = (info.get("streams") or [{}])[0]
        dur = float(info.get("format", {}).get("duration", 0))
        num, _, den = str(st.get("r_frame_rate", "0/1")).partition("/")
        fps = float(num) / float(den or 1) if float(den or 1) else 0
        return f"{st.get('width')}x{st.get('height')}, {dur:.2f} s, {fps:.0f} fps"
    except (subprocess.SubprocessError, ValueError, OSError):
        return ""


def fetch_result(job: dict, out_dir: Path, name: str | None = None) -> Path:
    result = fal_request("GET", job["response_url"], timeout=120)
    video = result.get("video") or {}
    url = video.get("url")
    if not url:
        raise WanError(f"no video in result: {json.dumps(result)[:800]}")
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    base = name or f"{stamp}_{job.get('preset') or 'custom'}_{job.get('mode', 'video')}_{job['request_id'][:8]}"
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"{base}.mp4"
    download(url, dest)
    sidecar = {
        "request_id": job["request_id"],
        "endpoint": job.get("endpoint"),
        "preset": job.get("preset"),
        "mode": job.get("mode"),
        "input": job.get("payload"),
        "seed": result.get("seed"),
        "fal_prompt": result.get("prompt"),
        "video_url": url,
        "estimated_cost_usd": job.get("estimated_cost_usd"),
        "saved_at": dt.datetime.now().isoformat(timespec="seconds"),
    }
    dest.with_suffix(".json").write_text(json.dumps(sidecar, ensure_ascii=False, indent=2), encoding="utf-8")
    record_job(out_dir, {"request_id": job["request_id"], "state": "downloaded", "file": str(dest)})
    print(f"Saved: {dest}")
    info = probe(dest)
    if info:
        print(f"Video: {info}")
    print(f"Seed: {result.get('seed')}  (reuse with --seed to repeat the look)")
    return dest


# --------------------------------------------------------------------- CLI

def describe_price(price: float | None, unit: str | None) -> str:
    if price is None:
        return "price unknown"
    per = "per video" if unit == "videos" else "per second of video" if unit == "seconds" else f"per {unit}"
    return f"${price:.3f} {per}"


def list_presets() -> None:
    endpoints = [p[m] for p in PRESETS.values() for m in ("t2v", "i2v", "v2v") if m in p]
    prices = fetch_prices(endpoints)
    sources = sorted({src for _, _, src in prices.values()})
    print(f"Wan 2.2 presets ({'; '.join(sources)}):\n")
    for name, preset in PRESETS.items():
        print(f"{name:6} {preset['about']}")
        for mode in ("t2v", "i2v", "v2v"):
            if mode in preset:
                price, unit, _ = prices[preset[mode]]
                print(f"         {MODE_NAMES[mode]:15} {describe_price(price, unit):28} {preset[mode]}")
        print()
    print("Other Wan 2.2 endpoints on fal (speech-to-video, animate, VACE, LoRA) can be "
          "used with --endpoint and --param key=value.")


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="Generate a video with Wan 2.2 on fal.ai. Without --yes it only shows the request and price.")
    p.add_argument("prompt", nargs="?", help="what the video shows (English works best)")
    p.add_argument("--preset", choices=sorted(PRESETS), default="turbo", help="default: turbo")
    p.add_argument("--image", help="first frame: local file or https URL (image-to-video)")
    p.add_argument("--end-image", dest="end_image", help="last frame: local file or https URL")
    p.add_argument("--video", help="source video for video-to-video (pro): local file or https URL")
    p.add_argument("--aspect", help="16:9, 9:16, 1:1 (image/video input also: auto)")
    p.add_argument("--resolution", help="480p, 580p or 720p")
    p.add_argument("--seconds", type=float, help="clip length (pro and fast only)")
    p.add_argument("--fps", type=int, help="frames per second before interpolation")
    p.add_argument("--steps", type=int, help="inference steps (pro only)")
    p.add_argument("--seed", type=int)
    p.add_argument("--negative", help="what to avoid")
    p.add_argument("--strength", type=float, help="video-to-video change strength 0..1 (default 0.9)")
    p.add_argument("--expand-prompt", dest="expand_prompt", action="store_true",
                   help="let fal's LLM expand the prompt")
    p.add_argument("--param", action="append", metavar="KEY=VALUE",
                   help="any other field of the endpoint, checked against its schema")
    p.add_argument("--endpoint", help="raw fal endpoint id instead of a preset")
    p.add_argument("--name", help="output file name without extension")
    p.add_argument("--out", type=Path, default=DEFAULT_OUT, help=f"output folder (default {DEFAULT_OUT})")
    p.add_argument("--yes", action="store_true", help="really submit (costs money)")
    p.add_argument("--resume", metavar="REQUEST_ID", help="wait for / download an earlier job ('last' = newest)")
    p.add_argument("--list", action="store_true", help="show presets and live prices")
    p.add_argument("--poll", type=float, default=5.0, help="seconds between status checks")
    p.add_argument("--timeout", type=float, default=1800, help="max seconds to wait")
    return p.parse_args(argv)


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    args = parse_args(argv)
    try:
        if args.list:
            list_presets()
            return 0

        if args.resume:
            job = find_job(args.out, args.resume)
            if job.get("state") == "downloaded" and job.get("file") and Path(job["file"]).exists():
                print(f"Already downloaded: {job['file']}")
                return 0
            print(f"Resuming {job['request_id']} on {job.get('endpoint')}")
            wait_for(job, args.poll, args.timeout)
            fetch_result(job, args.out, args.name)
            return 0

        if not args.prompt:
            print("error: a prompt is needed (or --list / --resume)", file=sys.stderr)
            return 2

        req = build_request(args)
        endpoint, payload, schema = req["endpoint"], req["payload"], req["schema"]
        price, unit, price_src = fetch_price(endpoint)
        seconds = estimate_seconds(payload, schema)
        cost = estimate_cost(price, unit, seconds)

        print(f"Endpoint : {endpoint}  ({MODE_NAMES[req['mode']]})")
        for field, desc in req["sources"].items():
            print(f"Input    : {field} = {desc}")
        print("Request  : " + json.dumps(printable(payload), ensure_ascii=False))
        if seconds:
            print(f"Length   : ~{seconds:.1f} s")
        cost_txt = f"~${cost:.3f}" if cost is not None else "unknown"
        print(f"Price    : {describe_price(price, unit)} ({price_src}) -> estimate {cost_txt}")
        for note in req["notes"]:
            print(f"Note     : {note}")

        if not args.yes:
            print("\nNothing was sent. Add --yes to generate (this is charged to the fal.ai account).")
            return 0

        queued = submit(endpoint, payload)
        job = {
            "request_id": queued["request_id"],
            "status_url": queued["status_url"],
            "response_url": queued["response_url"],
            "endpoint": endpoint,
            "preset": None if args.endpoint else args.preset,
            "mode": req["mode"],
            "payload": printable(payload),
            "estimated_cost_usd": round(cost, 4) if cost is not None else None,
            "submitted_at": dt.datetime.now().isoformat(timespec="seconds"),
            "state": "submitted",
        }
        record_job(args.out, job)
        print(f"\nSubmitted: request {job['request_id']}")
        try:
            wait_for(job, args.poll, args.timeout)
        except (KeyboardInterrupt, TimeoutError):
            print(f"\nStopped waiting. The job keeps running on fal and is already paid for.\n"
                  f"Fetch it later with: python3 tools/wan22.py --resume {job['request_id']}")
            return 3
        fetch_result(job, args.out, args.name)
        return 0
    except WanError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
