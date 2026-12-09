from dataclasses import dataclass
import re


KEY = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9._:-]{0,79}\Z')


def key(value, label):
    if not isinstance(value, str) or not KEY.fullmatch(value):
        raise ValueError(f'{label}编号格式无效')
    return value


def whole(value, label, start, end):
    if type(value) is not int or not start <= value <= end:
        raise ValueError(f'{label}应为 {start} 至 {end} 间整数')
    return value


def manifest_ids(values, label, maximum):
    if not isinstance(values, list) or not 1 <= len(values) <= maximum:
        raise ValueError(f'{label}清单应包含 1 到 {maximum} 个货号')
    result = tuple(key(value, label) for value in values)
    if len(set(result)) != len(result):
        raise ValueError(f'{label}清单的货号重复')
    return tuple(sorted(result))


@dataclass(frozen=True)
class Manifest:
    depot: str
    height_limit: int
    weight_limit: int
    bottoms: tuple
    tops: tuple

    @classmethod
    def parse(cls, query, policy):
        maximum = whole(policy.get('max_group'), '每层件数上限', 1, 8)
        bottoms = manifest_ids(query.get('bottoms'), '下层', maximum)
        tops = manifest_ids(query.get('tops'), '上层', maximum)
        if set(bottoms) & set(tops):
            raise ValueError('同一货号不能同时安排上下层')
        return cls(key(query.get('depot'), '周转站'), whole(query.get('net_height'), '通道净高', 500, 3000),
                   whole(query.get('weight_limit_kg'), '叉车限重', 100, 3000), bottoms, tops)


def pair(bottom, top, saddle, manifest, gap):
    if top['unload_stop'] > bottom['unload_stop']:
        return None, '上层卸货过晚'
    load = top['kg'] + saddle['self_kg']
    if top['kg'] > saddle['max_kg'] or load > bottom['supported_kg']:
        return None, '承压超限'
    if load + bottom['kg'] > manifest.weight_limit:
        return None, '双层超过叉车限重'
    if bottom['width'] < saddle['base_w'] or bottom['length'] < saddle['base_l']:
        return None, '托座底脚超出下件'
    height = bottom['height'] + top['height'] + saddle['rise']
    margin = manifest.height_limit - height
    if margin < gap:
        return None, '通道净高余量不足'
    orientations = [(top['width'], top['length'], 0)]
    if top['rotatable'] and top['width'] != top['length']:
        orientations.append((top['length'], top['width'], 90))
    for width, length, rotation in orientations:
        if width <= saddle['bed_w'] and length <= saddle['bed_l']:
            return {'id': ':'.join((bottom['id'], top['id'], saddle['id'])), 'bottom': bottom['id'],
                    'top': top['id'], 'saddle': saddle['id'], 'total_height': height, 'clearance': margin,
                    'load_kg': load + bottom['kg'], 'rotation': rotation, 'saddle_revision': saddle['revision']}, None
    return None, '上件托脚超出垫面'
