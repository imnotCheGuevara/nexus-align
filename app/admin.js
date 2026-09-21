'use strict';
const $ = id => document.getElementById(id);
let token = '';
function row(target, values) {
  const tr = document.createElement('tr');
  values.forEach(value => { const td = document.createElement('td'); td.textContent = value; tr.append(td); });
  target.append(tr);
}
$('logout').onclick = () => { token = ''; $('token').value = ''; $('token').required = true; $('content').hidden = true; $('notice').textContent = '已退出'; ['cards','runs','evaluation','evidence'].forEach(id => $(id).replaceChildren()); };
$('login').onsubmit = async event => {
  event.preventDefault(); token = $('token').value || token; $('token').value = ''; $('token').required = false;
  $('content').hidden = true; $('notice').textContent = '正在读取数据库…';
  try {
    const response = await fetch('/api/overview', {headers: {Authorization: 'Bearer '+token}, cache: 'no-store'});
    if (!response.ok) throw new Error(response.status === 401 ? '令牌无效，请重新输入。' : '服务不可用，请检查数据库连接。');
    const data = await response.json();
    $('cards').replaceChildren();
    [['数据库', 'PostgreSQL '+data.database.version],['持久化记录',data.database.documents],['累计预算估算', '¥'+data.budget.charged_upper_cny.toFixed(4)+' / ¥'+data.budget.limit_cny],['模型请求',data.budget.calls]].forEach(([label,value]) => {
      const card = document.createElement('article'), name = document.createElement('p'), number = document.createElement('strong');
      name.textContent = label; number.textContent = value; card.append(name,number); $('cards').append(card);
    });
    $('evaluation').replaceChildren(); $('runs').replaceChildren();
    const report = data.evaluation;
    $('evaluation-note').textContent = report ? `${report.completed_attempts} / ${report.planned_runs} 次计划评估已执行 · ${report.model.model} · ${report.model.prompt_version} · ${report.storage || 'json'}` : '尚未配置本轮评估报告。';
    if (data.continuation?.recovery) {
      const recovery = data.continuation.recovery;
      $('evaluation-note').textContent += ` · 最新恢复验证：${recovery.passed ? '通过' : '未通过'}，新增 ${recovery.additional_calls} 次模型请求；复用已验证的父运行，非整套重新评估。`;
    }
    Object.entries(report?.summary || {}).forEach(([id,r]) => row($('evaluation'), [id,`${r.passed} / ${r.attempted}`,r.median_system_seconds.toFixed(1)+' 秒',r.failed_runs]));
    data.runs.forEach(r => row($('runs'), [r.run_id,r.status,r.started_at]));
    $('evidence').textContent = JSON.stringify(report, null, 2);
    $('content').hidden = false; $('notice').textContent = '已连接 · '+new Date().toLocaleTimeString()+(data.budget.blocked ? ' · 模型预算已阻止新请求' : '');
  } catch(error) { $('notice').textContent = error.message; }
};
