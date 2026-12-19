"""Validate YOLO ball dataset and save annotated previews."""
import argparse
import hashlib
import math
import random
from pathlib import Path
from statistics import median

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]


def read_labels(path):
    boxes = []
    for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip():
            continue
        fields = line.split()
        if len(fields) != 5 or fields[0] != '0':
            raise ValueError(f'line {number}: expected class 0 and four coordinates')
        x, y, w, h = map(float, fields[1:])
        if not all(math.isfinite(v) and 0 <= v <= 1 for v in (x,y,w,h)) or w <= 0 or h <= 0:
            raise ValueError(f'line {number}: invalid normalized coordinates')
        eps = 1e-7
        if min(x-w/2, y-h/2) < -eps or max(x+w/2, y+h/2) > 1+eps:
            raise ValueError(f'line {number}: box exceeds image bounds')
        boxes.append((x,y,w,h))
    return boxes


def check_split(root, split, preview_dir, samples, seed, errors):
    image_dir, label_dir = root/'images'/split, root/'labels'/split
    if not image_dir.is_dir() or not label_dir.is_dir():
        errors.append(f'{split}: missing image or label directory')
        return set(), set()
    images = sorted(p for p in image_dir.iterdir() if p.suffix.lower() in ('.jpg','.jpeg','.png'))
    labels = {p.stem: p for p in label_dir.glob('*.txt')}
    stems = {p.stem for p in images}
    if len(stems) != len(images):
        errors.append(f'{split}: duplicate image stems')
    if not images:
        errors.append(f'{split}: no images')
    for stem in sorted(labels.keys() - stems):
        errors.append(f'{split}: orphan label {stem}')
    records, sizes, hashes = [], [], set()
    for path in images:
        try:
            if path.stem not in labels:
                raise ValueError('missing label file')
            boxes = read_labels(labels[path.stem])
            with Image.open(path) as im:
                im.load()
                width, height = im.size
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest in hashes:
                errors.append(f'{split}/{path.name}: duplicate image content')
            hashes.add(digest)
            sizes.extend(w*h for _,_,w,h in boxes)
            records.append((path, boxes))
        except (OSError, ValueError) as exc:
            errors.append(f'{split}/{path.name}: {exc}')
    positives = [r for r in records if r[1]]
    negatives = [r for r in records if not r[1]]
    print(f'{split}: images={len(images)}, positives={len(positives)}, negatives={len(negatives)}, boxes={len(sizes)}')
    if sizes:
        print(f'  relative box area: min={min(sizes):.6f}, median={median(sizes):.6f}, max={max(sizes):.6f}')
    else:
        errors.append(f'{split}: no valid positive labels')
    rng = random.Random(seed)
    selected = rng.sample(positives, min(samples, len(positives)))
    selected += rng.sample(negatives, min(max(1,samples//4), len(negatives))) if samples else []
    if selected:
        dest = preview_dir/split
        dest.mkdir(parents=True, exist_ok=True)
        for path, boxes in selected:
            with Image.open(path) as im:
                im = im.convert('RGB')
            width, height = im.size
            draw = ImageDraw.Draw(im)
            for x,y,w,h in boxes:
                draw.rectangle(((x-w/2)*width,(y-h/2)*height,(x+w/2)*width,(y+h/2)*height), outline='lime', width=max(2,width//320))
            im.save(dest/f'{path.stem}.jpg')
    return stems, hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', type=Path, default=ROOT/'datasets/coco_ball')
    parser.add_argument('--preview-dir', type=Path, default=ROOT/'runs/dataset_check')
    parser.add_argument('--samples', type=int, default=10, help='Positive previews per split')
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    if args.samples < 0:
        parser.error('--samples must be nonnegative')
    errors = []
    train, train_hashes = check_split(args.dataset,'train',args.preview_dir,args.samples,args.seed,errors)
    val, val_hashes = check_split(args.dataset,'val',args.preview_dir,args.samples,args.seed,errors)
    overlap = train & val
    if overlap:
        errors.append(f'Train/val duplicate image stems: {len(overlap)}')
    if train_hashes & val_hashes:
        errors.append(f'Train/val duplicate image content: {len(train_hashes & val_hashes)}')
    if errors:
        for error in errors[:30]:
            print('ERROR:',error)
        raise SystemExit(f'FAILED: {len(errors)} errors')
    print('PASS: dataset structure and labels validated')


if __name__ == '__main__':
    main()
