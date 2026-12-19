import argparse
import random
import shutil
import time
from pathlib import Path
from collections import defaultdict

import requests
from PIL import Image
from pycocotools.coco import COCO
from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = 'https://s3.amazonaws.com/images.cocodataset.org'


def coco_to_yolo(bbox, width, height):
    x, y, w, h = bbox
    x1, y1 = max(0, x), max(0, y)
    x2, y2 = min(width, x+w), min(height, y+h)
    if x2 <= x1 or y2 <= y1:
        return None
    return ((x1+x2)/2/width, (y1+y2)/2/height,
            (x2-x1)/width, (y2-y1)/height)


def valid_image(path, size):
    try:
        with Image.open(path) as im:
            im.load()
            if im.size != size:
                return False
        return True
    except (OSError, ValueError):
        return False


def download_image(session, split, info, target):
    size = (info['width'], info['height'])
    if valid_image(target, size):
        return
    url = f"{BASE_URL}/{split}2017/{info['file_name']}"
    temporary = target.with_suffix('.part')
    for attempt in range(3):
        try:
            with session.get(url, stream=True, timeout=(10, 60)) as response:
                response.raise_for_status()
                with temporary.open('wb') as f:
                    for chunk in response.iter_content(chunk_size=65536):
                        f.write(chunk)
            if not valid_image(temporary, size):
                raise ValueError(f'Invalid image: {url}')
            temporary.replace(target)
            return
        except (requests.RequestException, OSError, ValueError) as exc:
            temporary.unlink(missing_ok=True)
            if attempt == 2:
                raise RuntimeError(f'Download failed: {url}') from exc
            time.sleep(2 ** attempt)


def prepare_split(args, split, session):
    coco = COCO(str(args.annotations / f'instances_{split}2017.json'))
    categories = coco.getCatIds(catNms=['sports ball'])
    if len(categories) != 1:
        raise ValueError('Expected exactly one sports ball category')
    all_ball_ids = set(coco.getImgIds(catIds=categories))
    labels = defaultdict(list)
    # Exclude images with crowd or invalid ball annotations rather than
    # inadvertently training on unlabeled balls.
    excluded = set()
    for ann in coco.loadAnns(coco.getAnnIds(catIds=categories)):
        image_id = ann['image_id']
        info = coco.imgs[image_id]
        box = coco_to_yolo(ann['bbox'], info['width'], info['height'])
        if ann.get('iscrowd', 0) or box is None:
            excluded.add(image_id)
        else:
            labels[image_id].append(box)
    rng = random.Random(args.seed + (split == 'val'))
    excluded.update(args.exclude_image_id)
    positives = sorted(set(labels) - excluded)
    limit = args.max_train if split == 'train' else args.max_val
    if limit is not None:
        positives = rng.sample(positives, min(limit, len(positives)))
    if not positives:
        raise ValueError(f'No positive images for {split}')
    pool = sorted(set(coco.getImgIds()) - all_ball_ids - excluded)
    negatives = rng.sample(pool, min(len(pool), round(len(positives)*args.negative_ratio)))
    ids = sorted(positives + negatives)
    image_dir = args.output / 'images' / split
    label_dir = args.output / 'labels' / split
    image_dir.mkdir(parents=True, exist_ok=True)
    label_dir.mkdir(parents=True, exist_ok=True)
    expected_images = {coco.imgs[i]['file_name'] for i in ids}
    expected_labels = {Path(n).with_suffix('.txt').name for n in expected_images}
    # Refuse to silently mix different sampling configurations.
    stale = [p for p in image_dir.iterdir() if p.is_file() and p.name not in expected_images and p.suffix != '.part']
    stale += [p for p in label_dir.iterdir() if p.is_file() and p.name not in expected_labels]
    if stale:
        raise RuntimeError(f'{split}: existing files outside selection; use a new --output directory')
    for image_id in tqdm(ids, desc=split):
        info = coco.imgs[image_id]
        target = image_dir / info['file_name']
        if args.image_cache is not None and not valid_image(target, (info['width'], info['height'])):
            cached = args.image_cache / 'images' / split / info['file_name']
            if valid_image(cached, (info['width'], info['height'])):
                shutil.copyfile(cached, target)
        download_image(session, split, info, target)
        label = label_dir / target.with_suffix('.txt').name
        lines = ['0 ' + ' '.join(f'{v:.9f}' for v in box) for box in labels.get(image_id, [])]
        label.write_text('\n'.join(lines) + ('\n' if lines else ''), encoding='utf-8')
    print(f'{split}: positive={len(positives)}, negative={len(negatives)}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--annotations', type=Path, default=ROOT/'datasets/coco/annotations')
    parser.add_argument('--output', type=Path, default=ROOT/'datasets/coco_ball')
    parser.add_argument('--negative-ratio', type=float, default=0.2)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--max-train', type=int, help='Maximum positive train images')
    parser.add_argument('--max-val', type=int, help='Maximum positive val images')
    parser.add_argument('--exclude-image-id', type=int, action='append', default=[],
                        help='COCO image ID to omit; repeat for multiple IDs')
    parser.add_argument('--image-cache', type=Path,
                        help='Existing converted dataset from which to reuse images')
    args = parser.parse_args()
    if not 0 <= args.negative_ratio <= 1:
        parser.error('--negative-ratio must be between 0 and 1')
    if any(n is not None and n <= 0 for n in (args.max_train, args.max_val)):
        parser.error('Image limits must be positive')
    args.output = args.output.resolve()
    for split in ('train', 'val'):
        if not (args.annotations / f'instances_{split}2017.json').is_file():
            parser.error(f'Missing COCO {split} annotations in {args.annotations}')
    with requests.Session() as session:
        for split in ('train', 'val'):
            prepare_split(args, split, session)
    # Omitting path makes recent Ultralytics resolve root from the YAML location.
    (args.output/'data.yaml').write_text('train: images/train\nval: images/val\nnc: 1\nnames:\n  0: sports ball\n', encoding='utf-8')
    print(f'Dataset YAML: {args.output / "data.yaml"}')


if __name__ == '__main__':
    main()
