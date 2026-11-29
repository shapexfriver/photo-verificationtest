"""Evaluate unchanged DDA weights or the official Detectra ONNX locally."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
from time import perf_counter

DETECTRA_SHA256 = 'b5bd0fd699469b721b00f6a5626a2616b2b0a34283eece124d90451147ab7fc6'
DETECTRA_THRESHOLD = 0.95


def dda_predictor(root, threads):
    sys.path.insert(0, str(root / 'AI/Multimodal/inference'))
    import torch
    import photo_dda_detector as dda
    torch.set_num_threads(threads)
    if not (root / '.local/dda-detector/active-head.json').is_file():
        raise RuntimeError('Original DDA adapted head is missing')

    def predict(path):
        score = dda.predict_dda(path)
        if dda._MODEL._photo_dda_info['variant'] != 'adapted-head':
            raise RuntimeError('Expected the original program’s adapted DDA')
        return score, score > 0.5

    return predict


def detectra_predictor(root, threads):
    model_path = root / 'model.onnx'
    with model_path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != DETECTRA_SHA256:
            raise ValueError('Detectra weights do not match the documented revision')
    if (root / 'deps').is_dir():
        sys.path.insert(0, str(root / 'deps'))
    import numpy as np
    import onnxruntime as ort
    from PIL import Image, ImageOps
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = threads
    session = ort.InferenceSession(str(model_path), sess_options=opts,
                                   providers=['CPUExecutionProvider'])
    input_name = session.get_inputs()[0].name
    output_name = session.get_outputs()[0].name

    def forward(pixels):
        return float(session.run([output_name], {input_name: pixels})[0].item())

    test = (np.sin(np.arange(3 * 384 * 384, dtype=np.float64) * 12.9898) * 2).astype(np.float32)
    if abs(forward(test.reshape(1, 3, 384, 384)) + 3.22754) > 0.04:
        raise RuntimeError('Detectra publisher self-test did not match')
    mean = np.array([.485, .456, .406], dtype=np.float32)
    std = np.array([.229, .224, .225], dtype=np.float32)

    def view(image, target):
        size = tuple(dim * target // min(image.size) for dim in image.size)
        x, y = ((dim - 384) // 2 for dim in size)
        resized = image.resize(size, Image.Resampling.BILINEAR)
        crop = resized.crop((x, y, x + 384, y + 384))
        pixels = (np.asarray(crop, dtype=np.float32) / 255 - mean) / std
        return forward(np.ascontiguousarray(pixels.transpose(2, 0, 1)[None]))

    def predict(path):
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert('RGB')
        logit = view(image, 440)
        initial = 1 / (1 + math.exp(-(.552 * logit + .1933)))
        if .5 <= initial < DETECTRA_THRESHOLD:
            for target in {max(384, min(edge, *image.size)) for edge in (576, 768)} - {440}:
                logit = max(logit, view(image, target))
        score = 1 / (1 + math.exp(-(.552 * logit + .1933)))
        return score, score >= DETECTRA_THRESHOLD

    return predict


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('detector', choices=['dda', 'detectra'])
    parser.add_argument('root', type=Path)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('sample', type=Path, nargs='?', help='directory produced by prepare_sample.py')
    inputs.add_argument('--image', type=Path, help='preview one local image')
    parser.add_argument('--threads', type=int, default=4)
    args = parser.parse_args()
    if args.threads < 1:
        parser.error('--threads must be positive')
    predict = {'dda': dda_predictor, 'detectra': detectra_predictor}[args.detector](args.root, args.threads)
    if args.image is not None:
        score, predicted = predict(args.image)
        print(json.dumps({'detector': args.detector, 'score': score, 'flagged_ai': predicted}))
        return
    with (args.sample / 'sample.csv').open(encoding='utf-8-sig') as stream:
        rows = list(csv.DictReader(stream))
    # Alternate labels without changing which images constitute the frozen sample.
    rows.sort(key=lambda row: row['sample_file'].split('_')[1] + row['label'])
    with (args.sample / f'{args.detector}.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['sample_file', 'score', 'predicted_ai', 'seconds'])
        for count, row in enumerate(rows, 1):
            path = args.sample / 'images' / row['sample_file']
            if hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
                raise ValueError(f'Image changed: {path.name}')
            start = perf_counter()
            score, predicted = predict(path)
            if not math.isfinite(score) or not 0 <= score <= 1:
                raise ValueError(f'Invalid score: {score}')
            writer.writerow([path.name, score, int(predicted), round(perf_counter() - start, 4)])
            stream.flush()
            if count == 1 or count % 10 == 0:
                print(f'{args.detector}: {count}/{len(rows)}', flush=True)


if __name__ == '__main__':
    main()
