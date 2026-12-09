from collections import Counter
from functools import cache

from .stacking import Manifest, pair, whole


def depot_assets(records, depot):
    locked = set()
    held = Counter()
    for row in records:
        if row.get('kind') == 'dispatch' and row['depot'] == depot:
            if row['state'] == 'out':
                held.update(row['saddles'])
            for position in row['positions']:
                locked.update((position['top'], position['bottom']))
    bundles, saddles = {}, []
    for row in records:
        if row.get('depot') != depot:
            continue
        if row['kind'] == 'bundle' and row['id'] not in locked:
            bundles[row['id']] = row
        if row['kind'] == 'saddle' and row['on_hand'] > held[row['id']]:
            saddles.append((row, row['on_hand'] - held[row['id']]))
    saddles.sort(key=lambda value: value[0]['id'])
    return bundles, saddles


def prefer(plan):
    return -len(plan), sum(item['total_height'] for item in plan), tuple(item['id'] for item in plan)


def assign(options, stocks):
    @cache
    def pick(bottom_index, used_top, quantities):
        if bottom_index == len(options):
            return ()
        best = pick(bottom_index + 1, used_top, quantities)
        for top_index, saddle_index, item in options[bottom_index]:
            if not quantities[saddle_index] or used_top & (1 << top_index):
                continue
            left = list(quantities)
            left[saddle_index] -= 1
            candidate = (item, *pick(bottom_index + 1, used_top | (1 << top_index), tuple(left)))
            if prefer(candidate) < prefer(best):
                best = candidate
        return best

    return pick(0, 0, tuple(stocks))


def evaluate(query, records, policy, context):
    manifest = Manifest.parse(query, policy)
    gap = whole(policy.get('turning_gap'), '转弯余量', 0, 200)
    cap = whole(policy.get('max_saddle_models'), '座型数量上限', 1, 5)
    if policy.get('max_tier') != 2:
        raise ValueError('周转线只接受双层合垛')
    bundles, saddles = depot_assets(records, manifest.depot)
    if len(saddles) > cap:
        raise ValueError('请为本车指定更小的备货站')
    options, excluded = [], Counter()
    for bottom_id in manifest.bottoms:
        bottom = bundles.get(bottom_id)
        matches = []
        options.append(matches)
        if bottom is None or bottom['tier'] != 'bottom':
            excluded['下层件无可用货位'] += 1
            continue
        for top_i, top_id in enumerate(manifest.tops):
            top = bundles.get(top_id)
            if top is None or top['tier'] != 'top':
                excluded['上层件无可用货位'] += 1
                continue
            for saddle_i, (saddle, _) in enumerate(saddles):
                choice, reason = pair(bottom, top, saddle, manifest, gap)
                if choice:
                    matches.append((top_i, saddle_i, choice))
                else:
                    excluded[reason] += 1
    plan = list(assign(options, [min(remaining, len(manifest.bottoms)) for _, remaining in saddles]))
    used = {item[field] for item in plan for field in ('top', 'bottom')}
    return {'items': plan, 'excluded': dict(excluded), 'saddles': dict(Counter(item['saddle'] for item in plan)),
            'unpaired': sorted((set(manifest.bottoms) | set(manifest.tops)) - used), 'depot': manifest.depot}
