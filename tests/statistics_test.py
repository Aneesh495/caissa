import math
from arena.statistics import summarize

def record(pair,result,opening='family'):
 return {'pair':pair,'opening_id':opening,'games':[{'candidate_color':'white','result':result,'termination':'checkmate'},{'candidate_color':'black','result':'0-1' if result=='1-0' else '1-0' if result=='0-1' else result,'termination':'checkmate'}]}
winning=summarize([record(i,'1-0',str(i)) for i in range(20)])
losing=summarize([record(i,'0-1',str(i)) for i in range(20)])
assert winning['score']==1 and winning['score_95'][0]<1
assert losing['score']==0 and losing['score_95'][1]>0
same=summarize([record(i,'1-0') for i in range(100)])
assert same['independent_opening_clusters']==1
assert same['score_95'][0]<.5
mixed=summarize([record(0,'1-0','a'),record(1,'0-1','b')])
assert mixed['score']==.5 and mixed['elo_difference']==0
print('Opening clusters and finite-sample endpoint uncertainty passed')

# Cross-campaign comparisons use the same opening sample, not independent
# games or independent campaigns.
from arena.compare import compare, read_campaign
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

def comparison_record(pair, opening, score, termination='checkmate', prefix=('e2e4',)):
    result = {0: '0-1', .5: '1/2-1/2', 1: '1-0'}[score]
    row = record(pair, result, opening)
    for game in row['games']:
        game.update(initial='initial FEN '+opening, opening_plies=len(prefix),
                    moves=list(prefix), termination=termination,
                    pair=pair, opening_id=opening)
    return row

class ComparisonTests(unittest.TestCase):
    def test_perfectly_matched_campaigns(self):
        records = [comparison_record(i, str(i), i % 2) for i in range(12)]
        result = compare(records, records, resamples=1024)
        self.assertEqual(result['score_difference'], 0)
        self.assertEqual(result['paired_bootstrap_sd'], 0)
        self.assertGreater(result['independent_bootstrap_sd'], .1)
        self.assertLess(result['score_difference_95'][0], 0)
        self.assertGreater(result['score_difference_95'][1], 0)

    def test_weighted_repeated_openings_and_order(self):
        left = [comparison_record(i, 'a' if i < 3 else 'b', int(i < 3))
                for i in range(4)]
        right = [comparison_record(i, 'a' if i < 3 else 'b', 0)
                 for i in range(4)]
        actual = compare(left, right, resamples=1024)
        self.assertEqual(actual['score_difference'], .75)
        self.assertEqual(actual['independent_opening_clusters'], 2)
        self.assertEqual(actual['leave_one_opening_out_range'], [0., 1.])
        self.assertEqual(actual, compare(left[::-1], right[::-1], resamples=1024))
        reverse = compare(right, left, resamples=1024)
        self.assertEqual(reverse['score_difference'], -.75)
        self.assertEqual(reverse['score_difference_95'],
                         [-actual['score_difference_95'][1], -actual['score_difference_95'][0]])

    def test_exact_two_cluster_bootstrap(self):
        left = [comparison_record(0, 'a', 1), comparison_record(1, 'b', 0)]
        right = [comparison_record(0, 'a', 0), comparison_record(1, 'b', 0)]
        result = compare(left, right)
        # All four equally probable draws produce [1, .5, .5, 0].
        self.assertEqual(result['score_difference_95'], [0., 1.])
        self.assertAlmostEqual(result['paired_bootstrap_sd'], math.sqrt(.125), places=2)
        self.assertIsNone(compare(left[:1], right[:1], resamples=100)['leave_one_opening_out_range'])

    def test_time_loss_bounds(self):
        left = [comparison_record(0, 'a', 1, 'time-loss'),
                comparison_record(1, 'b', .5)]
        right = [comparison_record(0, 'a', 0, 'time-loss'),
                 comparison_record(1, 'b', .5)]
        result = compare(left, right, resamples=1024)
        self.assertEqual(result['score_difference'], .5)
        self.assertEqual(result['time_loss_sensitivity']['bounds'], [-.5, .5])
        self.assertEqual(result['time_loss_sensitivity']['left_games'], 2)
        self.assertEqual(result['time_loss_sensitivity']['right_games'], 2)

    def test_reject_unmatched_or_incomplete(self):
        left = [comparison_record(0, 'a', 1), comparison_record(1, 'b', 0)]
        for right in [
            [comparison_record(0, 'a', 1)],
            [comparison_record(0, 'a', 1), comparison_record(1, 'a', 0)],
            [comparison_record(0, 'a', 1), comparison_record(1, 'b', 0, prefix=('d2d4',))],
            [comparison_record(0, 'a', 1), comparison_record(0, 'b', 0)],
        ]:
            with self.subTest(right=right), self.assertRaises(ValueError):
                compare(left, right)
        right = [comparison_record(0, 'a', 0), comparison_record(1, 'b', 0)]
        right[1]['games'][0]['result'] = '*'
        with self.assertRaises(ValueError):
            compare(left, right)

    def test_reject_aliased_opening_and_invalid_parameters(self):
        left = [comparison_record(0, 'a', 1), comparison_record(1, 'b', 0)]
        for game in left[1]['games']:
            game['initial'] = left[0]['games'][0]['initial']
        with self.assertRaisesRegex(ValueError, 'distinct identities'):
            compare(left, left)
        for value in (0, 99, 100001, True):
            with self.assertRaises(ValueError):
                compare([], [], resamples=value)
        with self.assertRaises(ValueError):
            compare([], [], seed=-1)

    def test_cli_schedule_and_no_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, score in [('left', 1), ('right', 0)]:
                path = root / name
                (path / 'pairs').mkdir(parents=True)
                (path / 'CONFIG.json').write_text(json.dumps({'config': {'pairs': 2}}))
                for i in range(2):
                    (path / 'pairs' / f'{i:06}.json').write_text(json.dumps(
                        comparison_record(i, str(i), score)))
            before = {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
            output = subprocess.check_output([sys.executable, '-m', 'arena.compare',
                str(root/'left'), str(root/'right'), '--resamples', '1024'])
            self.assertEqual(json.loads(output)['score_difference'], 1.)
            self.assertEqual(before, {p: p.read_bytes() for p in root.rglob('*') if p.is_file()})
            malformed = root/'right/pairs/000001.json'
            row = json.loads(malformed.read_text())
            row['pair'] = 0
            malformed.write_text(json.dumps(row))
            with self.assertRaisesRegex(ValueError, 'pair identity'):
                list(read_campaign(root/'right'))
            malformed.unlink()
            with self.assertRaises(ValueError):
                read_campaign(root/'right')

if __name__ == '__main__':
    unittest.main()
