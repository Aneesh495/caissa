"""Read-only matched-opening comparison of two finished arena campaigns."""

import argparse
import json
import math
from pathlib import Path

import numpy as np


def _clusters(records):
    """Map opening ID to prefix, points, game count and time-loss audit."""
    clusters = {}
    seen = set()
    prefixes = {}
    for row in records:
        pair = row['pair']
        opening = row['opening_id']
        if type(pair) is not int or pair < 0 or pair in seen:
            raise ValueError('invalid or duplicate pair identity')
        seen.add(pair)
        if not isinstance(opening, str) or not opening:
            raise ValueError('invalid opening identity')
        games = row['games']
        if len(games) != 2 or sorted(g['candidate_color'] for g in games) != ['black', 'white']:
            raise ValueError('missing color-reversed game')
        for game in games:
            if game['pair'] != pair or game['opening_id'] != opening:
                raise ValueError('game and pair identities disagree')
            result = game['result']
            if result not in ('1-0', '0-1', '1/2-1/2'):
                raise ValueError('unfinished or invalid game result')
            if not isinstance(game['initial'], str) or not game['initial']:
                raise ValueError('missing opening position')
            if not isinstance(game['moves'], list):
                raise ValueError('invalid move record')
            n = game['opening_plies']
            if type(n) is not int or not 0 <= n <= len(game['moves']):
                raise ValueError('invalid opening prefix length')
            if any(not isinstance(m, str) or not m for m in game['moves'][:n]):
                raise ValueError('invalid opening move')
            prefix = (game['initial'], tuple(game['moves'][:n]))
            if prefix in prefixes and prefixes[prefix] != opening:
                raise ValueError('same opening prefix under distinct identities')
            prefixes[prefix] = opening
            if opening not in clusters:
                clusters[opening] = [prefix, 0., 0, 0, 0.]
            stats = clusters[opening]
            if stats[0] != prefix:
                raise ValueError('inconsistent opening prefix')
            white = {'1-0': 1., '0-1': 0., '1/2-1/2': .5}[result]
            score = white if game['candidate_color'] == 'white' else 1. - white
            stats[1] += score
            stats[2] += 1
            if game['termination'] == 'time-loss':
                if score == .5:
                    raise ValueError('time-loss must be decisive')
                stats[3] += 1
                stats[4] += score
    if not clusters:
        raise ValueError('no complete opening pairs')
    return clusters


def compare(left, right, resamples=20000, seed=104729):
    """Return score(left)-score(right), not an absolute or human Elo rating.

    Both campaigns must contain the same opening prefixes and number of
    color-reversed pairs per opening. Repeated openings remain one cluster.
    The independent resampling SD is a counterfactual diagnostic only.
    """
    if type(resamples) is not int or not 100 <= resamples <= 100000:
        raise ValueError('resamples must be an integer in [100, 100000]')
    if type(seed) is not int or seed < 0:
        raise ValueError('seed must be a nonnegative integer')
    a, b = _clusters(left), _clusters(right)
    if a.keys() != b.keys():
        raise ValueError('opening sets differ; refusing to drop unmatched games')
    keys = sorted(a)
    for k in keys:
        if a[k][0] != b[k][0] or a[k][2] != b[k][2]:
            raise ValueError('opening prefixes or repetition counts differ')
    u = np.array([[a[k][1], b[k][1], a[k][2]] for k in keys])
    delta = u[:, 0] - u[:, 1]
    total = int(u[:, 2].sum())
    score = float(delta.sum() / total)
    rng = np.random.default_rng(seed)
    independent_rng = np.random.default_rng(seed + 1)
    paired = np.empty(resamples)
    independent = np.empty(resamples)
    size = len(keys)
    batch = min(256, max(1, 1000000 // size))
    for start in range(0, resamples, batch):
        count = min(batch, resamples - start)
        ix = rng.integers(0, size, (count, size))
        paired[start:start+count] = delta[ix].sum(axis=1) / u[ix, 2].sum(axis=1)
        # Counterfactual: what sampling variation would be implied if the
        # campaigns' opening draws were unrelated? Not a valid interval.
        i = independent_rng.integers(0, size, (count, size))
        j = independent_rng.integers(0, size, (count, size))
        independent[start:start+count] = (u[i, 0].sum(axis=1) / u[i, 2].sum(axis=1)
                                           - u[j, 1].sum(axis=1) / u[j, 2].sum(axis=1))
    lo, hi = map(float, np.quantile(paired, [.025, .975]))
    degenerate = hi - lo < 1e-15
    if degenerate:
        # A cluster contrast ranges from -1 to +1, twice the range of
        # a single score. Weighted Hoeffding radius for that larger range.
        weights = u[:, 2] / total
        radius = math.sqrt(2 * math.log(40.) * float(weights @ weights))
        lo = min(lo, max(-1., score-radius))
        hi = max(hi, min(1., score+radius))
    leave_one_out = None
    if size > 1:
        omitted = (delta.sum() - delta) / (total - u[:, 2])
        leave_one_out = [float(omitted.min()), float(omitted.max())]
    a_time = sum(v[3] for v in a.values())
    b_time = sum(v[3] for v in b.values())
    a_time_points = sum(v[4] for v in a.values())
    b_time_points = sum(v[4] for v in b.values())
    unaffected = delta.sum() - a_time_points + b_time_points
    return {
        'schema': 'caissa-matched-score-contrast-v1',
        'complete_pairs_per_campaign': total // 2,
        'independent_opening_clusters': size,
        'left_score': float(u[:, 0].sum() / total),
        'right_score': float(u[:, 1].sum() / total),
        'score_difference': score,
        'score_difference_95': [lo, hi],
        'degeneracy_guard': degenerate,
        'paired_bootstrap_sd': float(paired.std(ddof=1)),
        'independent_bootstrap_sd': float(independent.std(ddof=1)),
        'leave_one_opening_out_range': leave_one_out,
        'time_loss_sensitivity': {
            'left_games': a_time, 'right_games': b_time,
            'bounds': [float((unaffected-b_time)/total), float((unaffected+a_time)/total)],
        },
        'bootstrap': {'unit': 'shared opening family', 'resamples': resamples, 'seed': seed},
    }


def read_campaign(path):
    """Reject partial on-disk schedules rather than selecting matched subsets."""
    path = Path(path)
    expected = json.loads((path/'CONFIG.json').read_text())['config']['pairs']
    if type(expected) is not int or not 1 <= expected <= 100000:
        raise ValueError('invalid declared pair count')
    files = sorted((path/'pairs').glob('*.json'))
    if len(files) != expected or any(
            p.name != f'{i:06d}.json' for i, p in enumerate(files)):
        raise ValueError('incomplete or inconsistent declared schedule')

    def rows():
        # Match journals may be large. Retain only one pair at a time.
        for i, p in enumerate(files):
            row = json.loads(p.read_text())
            if type(row['pair']) is not int or row['pair'] != i:
                raise ValueError('pair identity does not match declared schedule')
            yield row

    return rows()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('left', type=Path)
    parser.add_argument('right', type=Path)
    parser.add_argument('--resamples', type=int, default=20000)
    parser.add_argument('--seed', type=int, default=104729)
    args = parser.parse_args()
    try:
        result = compare(read_campaign(args.left), read_campaign(args.right),
                         resamples=args.resamples, seed=args.seed)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
