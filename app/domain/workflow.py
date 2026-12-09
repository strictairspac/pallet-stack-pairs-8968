from .engine import evaluate
from .stacking import key, whole


def dispatch(payload, records, policy, context):
    ticket = key(payload.get('dispatch'), '交运单')
    sheet = key(payload.get('sheet'), '签发表')
    if any(row['id'] == ticket or row.get('sheet') == sheet for row in records):
        raise ValueError('交运单号或签发表号已使用')
    query = payload.get('manifest')
    if not isinstance(query, dict):
        raise ValueError('需要当前整车查询参数')
    plan = evaluate(query, records, policy, context)
    proof = payload.get('selected_pairs')
    if not plan['items'] or proof != [item['id'] for item in plan['items']]:
        raise ValueError('方案已改变，需要复核整车配对后再签发')
    positions = [{name: item[name] for name in ('bottom', 'top', 'saddle', 'saddle_revision')}
                 for item in plan['items']]
    row = {'id': ticket, 'kind': 'dispatch', 'depot': plan['depot'], 'state': 'out', 'sheet': sheet,
           'owner': context['actor'], 'positions': positions, 'saddles': plan['saddles']}
    returns = [{'saddle': code, 'quantity': amount, 'dispatch': ticket}
               for code, amount in plan['saddles'].items()]
    return {'changes': [row], 'usage': returns,
            'response': {'dispatch': ticket, 'sheet': sheet, 'positions': positions,
                         'unpaired': plan['unpaired']}}


def reconcile(payload, records, context):
    if context['role'] != 'publisher':
        raise ValueError('归站核销需要复核权限')
    ticket = key(payload.get('dispatch'), '交运单')
    receipt = key(payload.get('receipt'), '回站单')
    row = next((row for row in records if row.get('kind') == 'dispatch' and row['id'] == ticket), None)
    if row is None or row['state'] != 'out' or row['sheet'] != payload.get('sheet'):
        raise ValueError('未发出、已核销或签发表号不符')
    if any(record.get('return_receipt') == receipt for record in records):
        raise ValueError('回站单已登记')
    returned = payload.get('counts')
    if not isinstance(returned, dict) or set(returned) != set(row['saddles']):
        raise ValueError('每种交运托座均须核对归还情况')
    changes, figures = [], {}
    for code, expected in row['saddles'].items():
        value = returned[code]
        if not isinstance(value, dict) or set(value) != {'sound', 'scrapped', 'missing'}:
            raise ValueError('按完好、报废、遗失三个数量核销')
        counts = {name: whole(amount, name, 0, expected) for name, amount in value.items()}
        if sum(counts.values()) != expected:
            raise ValueError('回站总数与发出数不平')
        stock = next((item for item in records if item.get('kind') == 'saddle' and item['id'] == code and
                      item['depot'] == row['depot']), None)
        lost = counts['scrapped'] + counts['missing']
        if stock is None or stock['on_hand'] < lost:
            raise ValueError('实存不足以完成损失核销')
        if lost:
            changes.append(dict(stock, on_hand=stock['on_hand'] - lost, revision=stock['revision'] + 1))
        figures[code] = counts
    changes.append(dict(row, state='returned', return_receipt=receipt, return_counts=figures,
                        reconciled_by=context['actor']))
    return {'changes': changes, 'response': {'dispatch': ticket, 'receipt': receipt, 'counts': figures}}


def apply(command, payload, records, policy, context):
    if command == 'dispatch_pairs':
        return dispatch(payload, records, policy, context)
    if command == 'reconcile_return':
        return reconcile(payload, records, context)
    raise ValueError('未知叠托座交运操作')
