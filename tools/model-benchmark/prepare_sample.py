"""Freeze a balanced Product sample before running either detector."""
import argparse
from collections import defaultdict
import csv
import hashlib
import io
from pathlib import Path, PurePosixPath
import random
import zipfile

from PIL import Image, ImageOps


def parse_metadata(archive):
    names = sorted(archive.namelist())
    candidates = [name for name in names if name.lower().endswith('images_metadata.csv')]
    if not candidates:
        raise ValueError('Archive is missing its image metadata')
    mapping = {name.strip('/').split('images/', 1)[-1]: name for name in names if '/images/' in '/' + name}
    text = archive.read(candidates[0]).decode('utf-8-sig')
    rows = []
    for item in csv.DictReader(io.StringIO(text)):
        if item['category'].strip().lower() != 'product':
            continue
        key = item['filename'].strip('/').split('images/', 1)[-1]
        if key not in mapping:
            continue
        label = item['is_ai'].strip().lower()
        if label not in {'true', 'false', '1', '0'}:
            raise ValueError(f'Unrecognized dataset label: {label}')
        rows.append({'source_id': item['id'], 'source_file': mapping[key],
                     'label': 'ai' if label in {'true', '1'} else 'real',
                     'generator': item['generator'].strip()})
    return rows


def random_interleave(rows, seed):
    rng = random.Random(seed)
    by_generator = defaultdict(list)
    for row in sorted(rows, key=lambda row: row['source_id']):
        by_generator[row['generator']].append(row)
    groups = sorted(by_generator)
    rng.shuffle(groups)
    for group in groups:
        rng.shuffle(by_generator[group])
    while any(by_generator.values()):
        for group in groups:
            if by_generator[group]:
                yield by_generator[group].pop()


def prepare(archive_path, output):
    output.mkdir(parents=True, exist_ok=True)
    manifest = output / 'sample.csv'
    if manifest.exists():
        raise SystemExit(f'Frozen manifest already exists: {manifest}')
    (output / 'images').mkdir(exist_ok=True)
    seen = set()
    selected = []
    with zipfile.ZipFile(archive_path) as archive:
        records = parse_metadata(archive)
        for label in ('real', 'ai'):
            eligible = [row for row in records if row['label'] == label]
            print(f'Product candidates, {label}: {len(eligible)}', flush=True)
            count = 0
            for row in random_interleave(eligible, 20261129):
                try:
                    with Image.open(io.BytesIO(archive.read(row['source_file']))) as source:
                        if getattr(source, 'n_frames', 1) != 1 or min(source.size) < 336:
                            continue
                        source_format = source.format
                        rgb = ImageOps.exif_transpose(source).convert('RGB')
                except (OSError, ValueError):
                    continue
                key = hashlib.sha256(rgb.resize((96, 96)).tobytes()).hexdigest()
                if key in seen:
                    continue
                seen.add(key)
                count += 1
                file = f'{label}_{count:02d}.jpg'
                rgb.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
                destination = output / 'images' / file
                rgb.save(destination, 'JPEG', quality=95, subsampling=0)
                selected.append({**row, 'sample_file': file, 'source_format': source_format,
                                 'source_basename': PurePosixPath(row['source_file']).name,
                                 'width': rgb.width, 'height': rgb.height,
                                 'sha256': hashlib.sha256(destination.read_bytes()).hexdigest()})
                if count == 50:
                    break
            if count != 50:
                raise ValueError(f'Only {count} usable {label} images')
    with manifest.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, selected[0].keys())
        writer.writeheader()
        writer.writerows(selected)
    print(f'Frozen {len(selected)} images: {manifest}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    prepare(args.archive, args.output)
