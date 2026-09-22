"""Validate browser-authored synthetic materials without changing V1 contracts."""
from datetime import datetime, timezone
from app.demo import DEFAULT_PACKAGE, load_demo_inputs
from app.orchestrator import build_initial_decision


def template():
    _, artifacts = load_demo_inputs(DEFAULT_PACKAGE, False)
    issue = next(a['content'] for a in artifacts if a['artifact_type'] == 'ISSUE_INPUT')
    sources = [a['content'] for a in artifacts if a['artifact_type'] == 'SOURCE_MATERIAL']
    return { 'title': 'Orbit / Lantern 共享设计资源分配', 'summary': '两个虚构项目在重叠交付窗口内申请同一团队的设计资源，需要核对容量、审批条件和优先级。',
             'decision_needed': '在保留监管期限并核对发布约束的前提下，确定可行的资源分配方案。', 'desired_by': issue['desired_by'], 'risk_level': issue['risk_level'],
             'sources': [{'source_id': s['source_id'], 'title': s['title'],
                          'text': '\n\n'.join(e['text'] for e in s['excerpts'])} for s in sources] }


def browser_inputs(materials, confirmed, mode):
    if isinstance(materials, dict) and materials.get("generic"):
        from app.document_intake import build_document_inputs
        return build_document_inputs(materials, confirmed, mode)
    decision, artifacts = load_demo_inputs(DEFAULT_PACKAGE, confirmed)
    if materials is None:
        return decision, artifacts
    if materials == template():
        issue = artifacts[0]['content']
        for key in ('title', 'summary', 'decision_needed'):
            issue[key] = materials[key]
        return build_initial_decision(issue), artifacts
    if mode != 'MODEL':
        raise ValueError('修改材料后请使用 DeepSeek 模式；离线规则只支持原始样例。')
    if not isinstance(materials, dict):
        raise ValueError('材料格式无效。')
    def text(value, limit, label):
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f'{label}不能为空且不能超过 {limit} 字。')
        return value.strip()
    issue = artifacts[0]['content']
    risk = materials.get('risk_level', 'UNKNOWN')
    if risk not in {'LOW', 'MEDIUM', 'HIGH', 'UNKNOWN'}:
        raise ValueError('请选择有效的风险等级。')
    issue['risk_level'] = 'HIGH' if risk == 'UNKNOWN' else risk
    if risk == 'UNKNOWN':
        issue['constraints'].append('风险未确认，按高风险保守处理并交人工复核。')
    for key, limit in [('title', 150), ('summary', 1500), ('decision_needed', 1000)]:
        issue[key] = text(materials.get(key), limit, '议题内容')
    deadline = text(materials.get('desired_by'), 40, '决策期限')
    try:
        parsed = datetime.fromisoformat(deadline.replace('Z', '+00:00'))
        if parsed.tzinfo is None:
            raise ValueError()
    except ValueError:
        raise ValueError('决策期限须包含时区。') from None
    issue['desired_by'] = deadline
    issue['submitted_at'] = datetime.now(timezone.utc).isoformat()
    sources = materials.get('sources')
    expected = {a['content']['source_id']: a for a in artifacts if a['artifact_type'] == 'SOURCE_MATERIAL'}
    if (not isinstance(sources, list) or len(sources) != 4
            or any(not isinstance(s, dict) for s in sources)
            or {s.get('source_id') for s in sources} != set(expected)):
        raise ValueError('请保留四个角色对应的材料。')
    total = 0
    for source in sources:
        body = text(source.get('text'), 4000, '单份材料')
        total += len(body.encode('utf-8'))
        artifact = expected[source['source_id']]
        content = artifact['content']
        content['title'] = text(source.get('title'), 150, '材料名称')
        content['created_at'] = issue['submitted_at']
        content['excerpts'] = [{'quote_span': f'input.p{i+1}', 'text': part.strip()}
                               for i, part in enumerate(body.split('\n\n')) if part.strip()]
        artifact['evidence_refs'] = [{'source_id': content['source_id'], 'quote_span': e['quote_span']}
                                      for e in content['excerpts']]
    if total > 14000:
        raise ValueError('材料合计请控制在 14000 UTF-8 字节以内，以便完整传入模型。')
    return build_initial_decision(issue), artifacts
