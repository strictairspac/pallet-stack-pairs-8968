from unittest import TestCase
import copy

from app.domain.contracts import BASE_QUERY, POLICY, RECORDS
from app.domain.engine import evaluate
from app.domain.stacking import Manifest, pair
from app.domain.workflow import apply


PUBLISHER = {'actor': 'shift-chief', 'role': 'publisher', 'generation': 1, 'revision': 1}
RETURN = {'dispatch': 'CAR-E-16', 'sheet': 'OUT-E-16', 'receipt': 'BACK-E-16',
          'counts': {'LOW-T6': {'sound': 1, 'scrapped': 0, 'missing': 0}}}


def update(rows, changes):
    by_id = {row['id']: row for row in rows}
    by_id.update((row['id'], row) for row in changes)
    return list(by_id.values())


class StackingTests(TestCase):
    def plan(self, rows=RECORDS, **changes):
        return evaluate(dict(BASE_QUERY, **changes), rows, POLICY, PUBLISHER)

    def test_global_matching_preserves_limited_heavy_bottom_for_heavy_top(self):
        result = self.plan()
        self.assertEqual([item['id'] for item in result['items']],
                         ['BASE-01:TOP-02:TALL-T9', 'BASE-02:TOP-01:TALL-T9'])
        self.assertEqual(result['unpaired'], [])

    def test_sound_return_immediately_offers_one_lower_saddle_in_plan(self):
        result = apply('reconcile_return', RETURN, RECORDS, POLICY, PUBLISHER)
        plan = self.plan(update(RECORDS, result['changes']))
        self.assertEqual(plan['items'][0]['id'], 'BASE-01:TOP-02:LOW-T6')
        self.assertEqual(plan['saddles'], {'LOW-T6': 1, 'TALL-T9': 1})

    def test_scrapped_return_cannot_be_reused_as_stock(self):
        counts = {'LOW-T6': {'sound': 0, 'scrapped': 1, 'missing': 0}}
        result = apply('reconcile_return', dict(RETURN, counts=counts), RECORDS, POLICY, PUBLISHER)
        self.assertEqual(result['changes'][0]['on_hand'], 0)
        self.assertNotIn('LOW-T6', self.plan(update(RECORDS, result['changes']))['saddles'])

    def test_overtall_pair_counts_turning_gap(self):
        one = self.plan(bottoms=['BASE-01'], tops=['TOP-02'], net_height=1234)
        self.assertEqual(one['excluded']['通道净高余量不足'], 1)
        at_threshold = self.plan(bottoms=['BASE-01'], tops=['TOP-02'], net_height=1235)
        self.assertEqual(at_threshold['items'][0]['clearance'], 15)

    def test_rotation_is_needed_for_asymmetric_top_feet(self):
        manifest = Manifest.parse(BASE_QUERY, POLICY)
        rotated = dict(RECORDS[2], width=1100, length=720)
        result, err = pair(RECORDS[0], rotated, RECORDS[5], manifest, 15)
        self.assertIsNone(err)
        self.assertEqual(result['rotation'], 90)
        _, err = pair(RECORDS[0], dict(rotated, rotatable=False), RECORDS[5], manifest, 15)
        self.assertEqual(err, '上件托脚超出垫面')

    def test_unload_order_is_a_hard_constraint(self):
        rows = update(RECORDS, [dict(RECORDS[2], unload_stop=5)])
        result = self.plan(rows, tops=['TOP-01'])
        self.assertEqual(result['items'], [])
        self.assertEqual(result['excluded']['上层卸货过晚'], 2)

    def test_invalid_manifest_and_incomplete_reconciliation_rejected(self):
        with self.assertRaisesRegex(ValueError, '货号重复'):
            self.plan(bottoms=['BASE-01', 'BASE-01'])
        with self.assertRaisesRegex(ValueError, '不平'):
            apply('reconcile_return', dict(RETURN, counts={'LOW-T6': {'sound': 0, 'scrapped': 0, 'missing': 0}}),
                  RECORDS, POLICY, PUBLISHER)

    def test_dispatch_freezes_bundles_and_refuses_replay_with_changed_plan(self):
        selected = [item['id'] for item in self.plan()['items']]
        file = {'dispatch': 'CAR-E-17', 'sheet': 'OUT-E-17', 'manifest': BASE_QUERY, 'selected_pairs': selected}
        result = apply('dispatch_pairs', file, RECORDS, POLICY, PUBLISHER)
        rows = update(RECORDS, result['changes'])
        self.assertEqual(self.plan(rows)['items'], [])
        with self.assertRaisesRegex(ValueError, '方案已改变'):
            apply('dispatch_pairs', dict(file, dispatch='CAR-E-18', sheet='OUT-E-18'), rows, POLICY, PUBLISHER)

    def test_return_receipt_does_not_reapply_to_completed_dispatch(self):
        result = apply('reconcile_return', RETURN, RECORDS, POLICY, PUBLISHER)
        with self.assertRaisesRegex(ValueError, '已核销'):
            apply('reconcile_return', dict(RETURN, receipt='BACK-E-17'), update(RECORDS, result['changes']), POLICY,
                  PUBLISHER)

    def test_return_replenishes_saddle_but_does_not_requeue_shipped_goods(self):
        selected = [item['id'] for item in self.plan()['items']]
        file = {'dispatch': 'CAR-E-17', 'sheet': 'OUT-E-17', 'manifest': BASE_QUERY, 'selected_pairs': selected}
        dispatch = apply('dispatch_pairs', file, RECORDS, POLICY, PUBLISHER)
        rows = update(RECORDS, dispatch['changes'])
        counts = {'TALL-T9': {'sound': 2, 'scrapped': 0, 'missing': 0}}
        receipt = dict(RETURN, dispatch='CAR-E-17', sheet='OUT-E-17', counts=counts)
        returned = apply('reconcile_return', receipt, rows, POLICY, PUBLISHER)
        self.assertEqual(self.plan(update(rows, returned['changes']))['items'], [])

    def test_wear_rotates_interchangeable_saddles(self):
        # One bottom/top refresh per round and two equal saddles; twenty rounds
        # must not pin the same saddle while the other stays at zero.
        base_bottom = next(row for row in RECORDS if row['id'] == 'BASE-01')
        base_top = next(row for row in RECORDS if row['id'] == 'TOP-02')
        tall = next(row for row in RECORDS if row['id'] == 'TALL-T9')
        rows = [dict(tall, id='SAD-A', title='托座甲', on_hand=1),
                dict(tall, id='SAD-B', title='托座乙', on_hand=1)]
        usage = {}
        chosen = []
        for round_no in range(20):
            bottom, top = copy.deepcopy(base_bottom), copy.deepcopy(base_top)
            bottom['id'], top['id'] = f'B-{round_no}', f'T-{round_no}'
            rows = [row for row in rows if row.get('kind') != 'bundle'] + [bottom, top]
            query = dict(BASE_QUERY, bottoms=[bottom['id']], tops=[top['id']])
            context = dict(PUBLISHER, usage=usage)
            plan = evaluate(query, rows, POLICY, context)
            self.assertEqual(len(plan['items']), 1)
            saddle = plan['items'][0]['saddle']
            chosen.append(saddle)
            usage[saddle] = usage.get(saddle, 0) + 1
            # The truck leaves with the pair and the saddle comes back; keeping
            # the dispatch at 'returned' frees the unit for the next round while
            # still locking this round's bundles.
            rows.append({'id': f'CAR-{round_no}', 'kind': 'dispatch', 'depot': 'east', 'state': 'returned',
                         'owner': 'shift-chief', 'sheet': f'S-{round_no}',
                         'positions': [{'bottom': bottom['id'], 'top': top['id'], 'saddle': saddle}],
                         'saddles': {saddle: 1}})
        self.assertEqual((chosen.count('SAD-A'), chosen.count('SAD-B')), (10, 10))
        self.assertEqual(usage, {'SAD-A': 10, 'SAD-B': 10})

    def test_wear_never_shrinks_a_dispatchable_plan(self):
        # Two saddles of different models are both usable, but only the lower
        # one clears the manifest height. The lower unit is already heavily
        # worn; wear must not trade the truck away for balance, so the fitting
        # saddle keeps winning even though the other is unused.
        tall = next(row for row in RECORDS if row['id'] == 'TALL-T9')
        low = next(row for row in RECORDS if row['id'] == 'LOW-T6')
        rows = [row for row in RECORDS if row['kind'] != 'saddle']
        rows += [dict(low, id='SAD-A', title='低肩', on_hand=1, revision=9),
                 dict(tall, id='SAD-B', title='高肩', on_hand=1, revision=1)]
        query = dict(BASE_QUERY, bottoms=['BASE-01'], tops=['TOP-02'], net_height=1170)
        plan = evaluate(query, rows, POLICY, dict(PUBLISHER, usage={'SAD-A': 9, 'SAD-B': 0}))
        self.assertEqual([item['saddle'] for item in plan['items']], ['SAD-A'])
        self.assertEqual(len(plan['items']), 1)
