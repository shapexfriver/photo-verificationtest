"""Join frozen sample records and compare model scores and classifications."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import statistics


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def evaluate(rows, model):
    counts = Counter((row['label'], int(row[f'{model}_predicted_ai'])) for row in rows)
    tp, fn = counts['ai', 1], counts['ai', 0]
    tn, fp = counts['real', 0], counts['real', 1]
    positive = [float(row[f'{model}_score']) for row in rows if row['label'] == 'ai']
    negative = [float(row[f'{model}_score']) for row in rows if row['label'] == 'real']
    auc = sum((a > b) + .5 * (a == b) for a in positive for b in negative) / (len(positive) * len(negative))
    return {'tp': tp, 'fn': fn, 'tn': tn, 'fp': fp, 'correct': tp + tn, 'auc': round(auc, 4),
            'median_seconds': round(statistics.median(float(row[f'{model}_seconds']) for row in rows), 3)}


def main(sample, output):
    rows = read(sample / 'sample.csv')
    expected = {row['sample_file'] for row in rows}
    if len(expected) != 100 or len(rows) != 100 or Counter(row['label'] for row in rows) != {'ai': 50, 'real': 50}:
        raise ValueError('Expected 100 unique entries, balanced labels')
    models = ['dda', 'detectra']
    for model in models:
        predictions = read(sample / f'{model}.csv')
        index = {row['sample_file']: row for row in predictions}
        if index.keys() != expected or len(predictions) != len(rows):
            raise ValueError(f'Missing or duplicate scores: {model}')
        for row in rows:
            for key, value in index[row['sample_file']].items():
                if key != 'sample_file':
                    row[f'{model}_{key}'] = value
            row[f'{model}_correct'] = int(int(row[f'{model}_predicted_ai']) == (row['label'] == 'ai'))
    output.mkdir(parents=True, exist_ok=True)
    with (output / 'arena_product_100_results.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    paired = Counter(f'{row["dda_correct"]}/{row["detectra_correct"]}' for row in rows)
    by_generator = defaultdict(lambda: [0, 0, 0])
    for row in rows:
        if row['label'] == 'ai':
            group = by_generator[row['generator']]
            group[0] += 1
            group[1] += row['dda_correct']
            group[2] += row['detectra_correct']
    summary = {'scores': {model: evaluate(rows, model) for model in models},
               'paired_correct_dda_detectra': dict(paired), 'ai_generator_counts_total_dda_detectra': dict(by_generator),
               'source_formats': dict(Counter(f'{row["label"]}/{row["source_format"]}' for row in rows))}
    with (output / 'arena_product_100_summary.json').open('w', encoding='utf-8') as stream:
        json.dump(summary, stream, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('sample', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    main(args.sample, args.output)
