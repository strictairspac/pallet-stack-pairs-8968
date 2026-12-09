PROFILE = {
    'title': '合垛周转站·叠托座配对交运',
    'summary': '合垛周转站的 8 位装卸调度员用可复用叠托座把来回港空车的装载空间分成上下两层。叉车领班按卸载先后、货捆承压、托脚尺寸和通道净高安排合垛，回站按归还实物处理遗失与破损。',
    'direction': '面向成组履约的全局配对召回与周转物料核销',
    'object': '待出站的上层与下层托盘货捆及循环叠托座',
    'outcome': '含净高、承载、转向和托座实存依据的整车合垛交接表',
    'workflow': [
        '06:40 导入当日两批早发件和相应上下货位。',
        '06:50 按月台净高查询能同时编组的排列，核对上下件的卸货先后。',
        '07:00 交运员复核托脚方向，锁定整车配对和座型件数。',
        '08:30 上班车交回缺角座，按交运号逐种记回合格和报废数量。',
        '08:40 重查另一趟车，观察释放的完好底座进入配对。',
        '09:00 按新版交接单复核尺寸余量并交叉确认装车。',
    ],
}

POLICY = {'turning_gap': 15, 'max_group': 8, 'max_saddle_models': 5, 'max_tier': 2}
OTHER_POLICY = dict(POLICY, turning_gap=25)

RECORDS = [
    {'id': 'BASE-01', 'kind': 'bundle', 'title': '铜料包装·甲', 'tags': ['east', '铜料'],
     'depot': 'east', 'tier': 'bottom', 'width': 1000, 'length': 1200, 'height': 730, 'kg': 380,
     'supported_kg': 350, 'unload_stop': 3, 'rotatable': False},
    {'id': 'BASE-02', 'kind': 'bundle', 'title': '木框辅料·乙', 'tags': ['east', '木框'],
     'depot': 'east', 'tier': 'bottom', 'width': 900, 'length': 1100, 'height': 780, 'kg': 305,
     'supported_kg': 275, 'unload_stop': 4, 'rotatable': False},
    {'id': 'TOP-01', 'kind': 'bundle', 'title': '零件箱·丙', 'tags': ['east', '零件箱'],
     'depot': 'east', 'tier': 'top', 'width': 720, 'length': 950, 'height': 410, 'kg': 240,
     'unload_stop': 2, 'rotatable': True},
    {'id': 'TOP-02', 'kind': 'bundle', 'title': '轻辅材·丁', 'tags': ['east', '辅材'],
     'depot': 'east', 'tier': 'top', 'width': 820, 'length': 1080, 'height': 340, 'kg': 280,
     'unload_stop': 1, 'rotatable': True},
    {'id': 'LOW-T6', 'kind': 'saddle', 'title': '低肩托座', 'depot': 'east', 'on_hand': 1,
     'rise': 80, 'self_kg': 22, 'max_kg': 320, 'base_w': 900, 'base_l': 1100,
     'bed_w': 920, 'bed_l': 1150, 'revision': 1},
    {'id': 'TALL-T9', 'kind': 'saddle', 'title': '高肩托座', 'depot': 'east', 'on_hand': 3,
     'rise': 150, 'self_kg': 26, 'max_kg': 430, 'base_w': 880, 'base_l': 1060,
     'bed_w': 940, 'bed_l': 1200, 'revision': 5},
    {'id': 'CAR-E-16', 'kind': 'dispatch', 'depot': 'east', 'owner': 'dock-early', 'state': 'out',
     'positions': [{'bottom': 'BASE-OLD', 'top': 'TOP-OLD', 'saddle': 'LOW-T6'}],
     'saddles': {'LOW-T6': 1}, 'sheet': 'OUT-E-16'},
]

BASE_QUERY = {'text': 'east', 'depot': 'east', 'net_height': 1500, 'weight_limit_kg': 750,
              'bottoms': ['BASE-01', 'BASE-02'], 'tops': ['TOP-01', 'TOP-02']}
DEMOS = [(BASE_QUERY, 'BASE-01:TOP-02:TALL-T9'),
         ({**BASE_QUERY, 'tops': ['TOP-01'], 'bottoms': ['BASE-01']}, 'BASE-01:TOP-01:TALL-T9'),
         ({**BASE_QUERY, 'depot': 'west'}, None),
         ({**BASE_QUERY, 'net_height': 1000}, None)]
COMMANDS = {
    'dispatch_pairs': '按当前可分配整车方案锁定上下件和托座，签发交运表号。',
    'reconcile_return': '按每种托座完整核对完好归还和破损报废，把实物归还反映到下一车。',
}
PUBLISHER_COMMANDS = {'reconcile_return'}
