import csv
import io
import math
from pathlib import Path

from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 16_000_000


def normalize(path, max_side=2300):
    with Image.open(path) as original:
        if original.width * original.height > Image.MAX_IMAGE_PIXELS:
            raise ValueError("image dimensions")
        gray = ImageOps.exif_transpose(original).convert("RGB")
    gray.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return gray


def straighten(gray):
    sample = gray.convert("L")
    sample.thumbnail((500, 500))
    mask = sample.point(lambda value: 1 if value < 100 else 0)

    def score(angle):
        rotated = mask.rotate(angle, expand=True)
        pixels = iter(rotated.getdata())
        return sum(sum(next(pixels) for _ in range(rotated.width)) ** 2 for _ in range(rotated.height))

    baseline = score(0)
    angle = max((0, -2, 2, -4, 4, -6, 6, -8, 8), key=score)
    if angle and score(angle) > baseline * 1.12:
        return gray.rotate(angle, expand=True, fillcolor="white", resample=Image.Resampling.BICUBIC)
    return gray


def read_candidate(path, command):
    tsv = command("tesseract", str(path), "stdout", "-l", "tha+eng", "--psm", "3", "tsv")
    lines = {}
    quality = weight = 0
    for row in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        text = (row.get("text") or "").strip()
        if not text or row.get("level") != "5":
            continue
        confidence = max(0, float(row["conf"]))
        key = tuple(row[col] for col in ("block_num", "par_num", "line_num"))
        lines.setdefault(key, []).append(text)
        length = len(text)
        quality += confidence * length
        weight += length
    text = "\n".join(" ".join(words) for words in lines.values())
    confidence = quality / weight if weight else 0
    return text, confidence, confidence * math.sqrt(weight)


def read_image(path, command):
    image = normalize(path)
    base = Path(path).with_name("original.png")
    image.save(base)
    initial = read_candidate(base, command)
    if initial[1] >= 88:
        return command("tesseract", str(base), "stdout", "-l", "tha+eng")
    if initial[2] == 0 and image.convert("L").getextrema()[0] >= 180:
        return ""
    candidates = [(base, initial)]
    corrected = straighten(image)
    for index, angle in enumerate((0, 90, 270)):
        variant = corrected if angle == 0 else image.rotate(angle, expand=True)
        factor = min(2, 2400 / max(variant.size))
        if factor > 1:
            variant = variant.resize(tuple(round(side * factor) for side in variant.size), Image.Resampling.LANCZOS)
        candidate = Path(path).with_name(f"normalized-{index}.png")
        variant.save(candidate)
        candidates.append((candidate, read_candidate(candidate, command)))
    winner, (_, confidence, score) = max(candidates, key=lambda result: result[1][2])
    if confidence < 50 or score < 100:
        return ""
    return command("tesseract", str(winner), "stdout", "-l", "tha+eng")
