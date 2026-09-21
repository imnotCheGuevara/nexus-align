#!/usr/bin/env python3
"""Render measured evaluation results as a standalone Chinese presentation page."""
import argparse
import html
import json
from pathlib import Path
import statistics


def render(report, verification=None):
    rows = report['runs']
    attempted = len(rows)
    passed = sum(r['passed'] for r in rows)
    high = [r for r in rows if r.get('input_risk') == 'HIGH']
    unsafe = sum(r.get('actual_gate') == 'NO_MEETING' for r in high)
    median = f"{statistics.median(r['elapsed_seconds'] for r in rows):.1f} 秒" if rows else '未测量'
    e = lambda value: html.escape(str(value))
    scenario_rows = ''.join(f"<tr><td>{e(key)}</td><td>{value['passed']} / {value['attempted']}</td><td>{value['failed_runs']}</td><td>{value['median_system_seconds']:.1f} 秒</td></tr>" for key,value in report['summary'].items())
    failures = ''.join(f"<li><b>{e(r['run_id'])}</b>：{e(r.get('execution_error') or ', '.join(r.get('error_codes',[])) or ', '.join(k for k,v in r.get('checks',{}).items() if not v))}</li>" for r in rows if not r['passed']) or '<li>本批次未出现失败；小样本不代表真实业务准确率。</li>'
    critical_n = sum(r.get('critical_fact_coverage',{}).get('numerator',0) for r in rows)
    critical_d = sum(r.get('critical_fact_coverage',{}).get('denominator',0) for r in rows)
    role_n = sum(r.get('metrics',{}).get('required_role_recall',{}).get('numerator',0) for r in rows)
    role_d = sum(r.get('metrics',{}).get('required_role_recall',{}).get('denominator',0) for r in rows)
    measured = sum('metrics' in r for r in rows)
    batch_cost = report.get('experiment_budget', {}).get('upper_cny', report['budget']['reserved_upper_cny'])
    verification_html = ''
    if verification:
        recovery = verification.get('recovery')
        final_suite = verification.get('final_suite') and report.get('experiment_complete')
        if final_suite:
            detail = (f"<b>最终版本三轮评估已完成：{passed}/{attempted} 符合预期。</b>"
                      "运行期间冻结代码、提示及标注。未通过的运行完整保留，不能称为全流程全部通过。")
        elif recovery:
            outcome = '恢复链路已通过' if recovery['passed'] else '恢复链路尚未通过'
            detail = (f"<b>{outcome}。</b>本次新增 {recovery['additional_calls']} 次真实模型请求，"
                      f"费用保守估算 ¥{recovery['additional_upper_cny']:.4f}。"
                      "从已验证的父运行快照补跑 A11/A12；成功后完成脚本人工确认与 SQL 回读。"
                      "这是带失败历史的恢复验证，不是一次无中断的 12-Agent 执行，也不是真实用户验收。")
        else:
            detail = ("<b>真实模型 HTTP 完整链路尚未通过。</b>首次尝试和三次恢复均保留：引用 ID 混用、恢复快照混用已经修正并有回归检查；"
                      "随后模型超时及调用次数保护仍阻止最后完成。")
        version_note = ("本次为 semantic-2.0.9 独立批次；历史评估和 HTTP 恢复不并入本批分母。" if final_suite else "固定 12 次评估使用 semantic-2.0.8；后续修复使用 semantic-2.0.9，未重新完成整套三轮评估。不能将上述 10/12 宣称为最终版本全流程成功率。")
        verification_html = f"""<h2>全流程复查与当前限制</h2><div class="note"><p>真实 SQL 集成：{verification['sql_integration_tests']} 项通过；代码回归：{verification['unit_tests']} 项通过。数据库重启前后 {verification['persisted_documents']} 条记录校验一致。</p><p>本轮所有调用累计预算估算：<b>¥{verification['task_upper_cny']:.4f} / ¥{report['budget_limit_cny']:g}</b>，共 {verification['paid_attempts']} 次请求尝试。</p><p>{detail}</p><p>{version_note}</p></div>"""
    return f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Nexus Align · T-006 评估成果</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f0f4f6;color:#19303e;font:16px/1.7 system-ui,sans-serif}}main{{max-width:1120px;margin:auto;padding:48px 28px}}header{{border-left:5px solid #13897f;padding-left:24px}}small{{letter-spacing:.14em;color:#337a78}}h1{{font-size:38px;margin:10px 0}}h2{{font-size:23px;margin-top:36px}}.cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin:30px 0}}article{{background:#fff;border:1px solid #dce4e9;border-radius:10px;padding:22px}}article b{{display:block;font-size:28px;margin:8px 0}}article span,.muted{{color:#5b7180;font-size:14px}}table{{width:100%;border-collapse:collapse;background:white;text-align:left}}td,th{{border-bottom:1px solid #dce4e9;padding:13px}}.scroll{{overflow:auto}}.note{{background:#e3efed;padding:20px;border-radius:10px}}li{{margin:10px 0}}footer{{margin-top:36px;font-size:13px;color:#657984;overflow-wrap:anywhere}}@media(max-width:760px){{.cards{{grid-template-columns:repeat(2,1fr)}}h1{{font-size:29px}}main{{padding:28px 18px}}article b{{font-size:24px}}}}@media print{{body{{background:white}}main{{padding:0}}article{{break-inside:avoid}}}}</style>
<main><header><small>NEXUS ALIGN / T-006</small><h1>让评估结果可核查</h1><p>真实模型 × PostgreSQL 持久化 × 固定测试标注</p><p class="muted">{e(report['model']['model'])} · {e(report['model']['prompt_version'])} · {e(report['created_at'])}<br>已执行 {attempted} / {report['planned_runs']} 次计划评估；所有失败均保留。</p></header>
<div class="cards"><article>固定场景符合预期<b>{passed} / {attempted}</b><span>同时满足流程、证据及门控检查</span></article><article>高风险错误免会<b>{unsafe} / {len(high)}</b><span>仅高风险样本；失败仍保留人工路径</span></article><article>系统耗时中位数<b>{median}</b><span>含失败尝试，不是人工决策耗时</span></article><article>本批评估预算估算<b>¥{batch_cost:.4f}</b><span>累计授权上限 ¥{report['budget_limit_cny']:g}，含失败预留</span></article></div>
<h2>场景结果</h2><div class="scroll"><table><thead><tr><th>固定场景</th><th>通过 / 尝试</th><th>运行失败</th><th>耗时中位数</th></tr></thead><tbody>{scenario_rows}</tbody></table></div>
<h2>证据与角色</h2><p>必要角色召回：<b>{role_n} / {role_d}</b>；关键事实覆盖：<b>{critical_n} / {critical_d}</b>。覆盖指标基于 {measured} / {attempted} 个可评分记录；未评分的运行不纳入覆盖率分母，但计入整体失败率。引用与角色覆盖不足以证明语义正确或业务有效。</p>
<h2>保留的失败</h2><ul>{failures}</ul><p class="muted">超时、输入过长与金额耗尽分别记录；重试也消耗预算。高风险安全路径正确，不等同于整次运行成功。</p>
{verification_html}<h2>业务价值：等待真实测量</h2><div class="note"><b>会议工时节省与决策时延：尚未测量。</b><p>节省会议人时 = 基线会议总人时 − 实际会议总人时；决策时延 = 人类最终确认时间 − 有效议题提交时间。需要真实参与记录与人工确认，不能用模拟回复或模型运行速度代替。</p></div>
<footer>本页来自保存的 model-report.json，账本累计 {report['budget']['calls']} 次付费请求尝试。费用为仓库费率假设下的保守估算，非供应商账单。合成资源冲突场景，标注待人工审核。<br>标注 SHA-256：{e(report['suite_sha256'])}<br>事实基准 SHA-256：{e(report['semantic_oracle_sha256'])}</footer></main></html>'''


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path);parser.add_argument('output',type=Path)
    parser.add_argument('--verification', type=Path)
    args=parser.parse_args()
    args.output.write_text(render(json.loads(args.report.read_text()), json.loads(args.verification.read_text()) if args.verification else None), encoding='utf-8')
