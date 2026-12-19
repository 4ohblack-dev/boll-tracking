"""Regression checks for COCO conversion and dataset validation."""
import tempfile
import argparse
import json
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

from training.check_dataset import check_split, read_labels
from training.prepare_dataset import coco_to_yolo, prepare_split, valid_image


class TrainingDataTests(unittest.TestCase):
    def test_preparation_reuses_cache_and_excludes_requested_image(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cache = root / 'cache'
            (cache / 'images/train').mkdir(parents=True)
            Image.new('RGB', (20, 10)).save(cache / 'images/train/first.png')
            annotation = {
                'images': [{'id': i, 'width': 20, 'height': 10, 'file_name': name}
                           for i, name in ((1, 'first.png'), (2, 'excluded.png'))],
                'categories': [{'id': 37, 'name': 'sports ball'}],
                'annotations': [{'id': i, 'image_id': i, 'category_id': 37,
                                 'bbox': [1, 1, 2, 2], 'area': 4, 'iscrowd': 0}
                                for i in (1, 2)],
            }
            (root / 'instances_train2017.json').write_text(json.dumps(annotation))
            args = argparse.Namespace(annotations=root, output=root / 'output',
                                      image_cache=cache, exclude_image_id=[2],
                                      seed=42, max_train=None, max_val=None,
                                      negative_ratio=0)
            session = Mock()
            prepare_split(args, 'train', session)
            session.get.assert_not_called()
            output = args.output / 'images/train'
            self.assertEqual([p.name for p in output.iterdir()], ['first.png'])
            self.assertEqual(len(read_labels(args.output / 'labels/train/first.txt')), 1)

    def test_box_is_clipped_and_normalized(self):
        self.assertEqual(coco_to_yolo((-10, 20, 40, 100), 100, 100),
                         (0.15, 0.6, 0.3, 0.8))
        self.assertIsNone(coco_to_yolo((110, 0, 10, 10), 100, 100))

    def test_downloaded_image_must_match_annotation_dimensions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'image.png'
            Image.new('RGB', (20, 10)).save(path)
            self.assertTrue(valid_image(path, (20, 10)))
            self.assertFalse(valid_image(path, (10, 20)))

    def test_invalid_labels_are_rejected_and_negatives_are_allowed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'label.txt'
            for label in ('32 0.5 0.5 0.1 0.1', '0 nan 0.5 0.1 0.1',
                          '0 0.9 0.5 0.4 0.1', '0 0.5 0.5 0 0.1'):
                with self.subTest(label=label):
                    path.write_text(label)
                    with self.assertRaises(ValueError):
                        read_labels(path)
            path.write_text('')
            self.assertEqual(read_labels(path), [])

    def test_renamed_image_duplicates_are_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for part in ('images/train', 'labels/train'):
                (root / part).mkdir(parents=True)
            for name in ('first', 'renamed'):
                Image.new('RGB', (20, 10)).save(root / f'images/train/{name}.png')
                (root / f'labels/train/{name}.txt').write_text('0 0.5 0.5 0.2 0.2\n')
            errors = []
            stems, hashes = check_split(root, 'train', root / 'previews', 0, 42, errors)
            self.assertEqual(len(stems), 2)
            self.assertEqual(len(hashes), 1)
            self.assertTrue(any('duplicate image content' in error for error in errors))

    def test_training_cli_passes_requested_values_to_trainer(self):
        from training import train

        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / 'data.yaml'
            data.write_text('train: images/train\nval: images/val\nnames: [sports ball]\n')
            argv = ['train.py', '--data', str(data), '--epochs', '1', '--batch', '2',
                    '--imgsz', '160', '--device', 'cpu', '--workers', '0',
                    '--fraction', '0.01', '--name', 'regression']
            with patch('sys.argv', argv), patch.object(train, 'YOLO') as model:
                train.main()
            values = model.return_value.train.call_args.kwargs
            for key, expected in {'epochs': 1, 'batch': 2, 'imgsz': 160,
                                  'device': 'cpu', 'workers': 0,
                                  'fraction': 0.01, 'name': 'regression'}.items():
                self.assertEqual(values[key], expected)
            self.assertEqual(values['data'], str(data.resolve()))


if __name__ == '__main__':
    unittest.main()
