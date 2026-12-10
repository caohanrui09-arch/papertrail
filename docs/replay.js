const $ = (selector) => document.querySelector(selector);
const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const badge = (ok) => `<span class="badge ${ok ? 'ok' : 'bad'}">${ok ? '完成' : '未完成'}</span>`;
const chips = (items, cls = '') => items && items.length
  ? `<div class="chips">${items.map((item) => `<span class="chip ${cls}">${esc(item)}</span>`).join('')}</div>`
  : '<span class="meta">无</span>';

function renderA(data) {
  return data.rows.map((row) => `
    <article class="card">
      <div class="card-head">
        <strong>${esc(row.task)} · 运行</strong>
        <span>${badge(row.completed)} <span class="meta">${row.seconds}s · ${row.calls} 次模型调用 · ${row.citations} 条引用</span></span>
      </div>
      <p class="kv"><b>检索词：</b>${esc(row.query || '—')}</p>
      <p class="kv"><b>返回：</b>${esc((row.papers || []).join('、') || '—')} · <b>读取：</b>${esc(row.read || '—')}</p>
      <ul class="events">
        ${(row.events || []).map((event) => `<li>${event.ok ? '' : '<span class="tag err">失败</span>'}<span class="tag">${esc(event.role)}</span>${esc(event.action)}${event.error ? ` · <span class="err">${esc(event.error)}</span>` : ''}</li>`).join('')}
      </ul>
      ${row.errors && row.errors.length ? `<p class="kv"><b>角色错误：</b>${esc(row.errors.map((e) => `${e.role}: ${e.error}`).join('；'))}</p>` : ''}
      <div class="answer">${esc(row.answer || '（无回答）')}</div>
    </article>`).join('');
}

function renderB(data) {
  const checks = data.checks || [];
  const rows = checks.map((check) => {
    const first = check.initial_failures && check.initial_failures.length ? chips(check.initial_failures) : '<span class="meta">首答通过</span>';
    const final = check.failures && check.failures.length ? chips(check.failures) : '<span class="meta">最终通过</span>';
    return `<tr><td>${esc(check.question)}</td><td>${first}</td><td>${check.revised ? '<span class="tag ok">已修订</span>' : '<span class="meta">—</span>'}</td><td>${final}</td></tr>`;
  }).join('');
  return `
    <article class="card">
      <div class="card-head"><strong>${esc(data.task)} · 规划 / 执行 / 校验</strong>
        <span>${badge(data.completed)} <span class="meta">${data.seconds}s · ${data.calls} 次模型调用</span></span></div>
      <p class="kv"><b>计划（子问题）：</b></p>
      <ol>${(data.plan || []).map((item) => `<li>${esc(item)}</li>`).join('')}</ol>
      <p class="kv"><b>子问题回答：</b></p>
      <table><thead><tr><th>子问题</th><th>回答</th><th>引用</th></tr></thead><tbody>
        ${(data.answers || []).map((item) => `<tr><td>${esc(item.question)}</td><td>${esc(item.answer)}</td><td>${esc(item.quote)}</td></tr>`).join('')}
      </tbody></table>
      <p class="kv"><b>硬检查与修订：</b></p>
      <table><thead><tr><th>子问题</th><th>首答失败码</th><th>是否修订</th><th>最终失败码</th></tr></thead><tbody>${rows}</tbody></table>
      <p class="kv"><b>模型校验：</b>${data.verdict.supported ? '<span class="tag ok">supported</span>' : '<span class="tag err">rejected</span>'} <span class="meta">${esc(data.verdict.reason)}</span></p>
      <p class="kv"><b>覆盖检查：</b>${data.verdict_checks && data.verdict_checks.length ? chips(data.verdict_checks) : '<span class="tag ok">每个回答都被点名</span>'}</p>
      <div class="answer">${esc(data.answer || '（无回答）')}</div>
    </article>`;
}

function renderBatch(data) {
  const rows = (data.rows || []).map((row) => `<tr>
    <td>${esc(row.task)}</td><td>${badge(row.completed)}</td>
    <td class="num">${row.calls ?? '—'}</td><td class="num">${row.steps}</td>
    <td class="num">${row.parse_errors}</td><td class="num">${row.rejected}</td><td class="num">${row.seconds}s</td></tr>`).join('');
  const parse = (data.rows || []).reduce((sum, row) => sum + row.parse_errors, 0);
  return `<p class="summary">完成 <b>${data.completed}</b>/${data.runs}，解析失败 <b>${parse}</b> 次。</p>
    <table><thead><tr><th>任务</th><th>状态</th><th>模型调用</th><th>工具执行</th><th>解析失败</th><th>被拒提案</th><th>耗时</th></tr></thead><tbody>${rows}</tbody></table>`;
}

function renderCompare(data) {
  const rows = (data.rows || []).map((row) => `<tr>
    <td>${esc(row.policy)}</td><td>${badge(row.completed)}</td>
    <td class="num">${row.calls}</td><td class="num">${row.tokens.toLocaleString()}</td><td class="num">${row.seconds}s</td></tr>`).join('');
  return `<p class="summary">同一任务，固定流程 / 未接状态机 / 状态约束三种策略。</p>
    <table><thead><tr><th>策略</th><th>状态</th><th>模型调用</th><th>Token</th><th>耗时</th></tr></thead><tbody>${rows}</tbody></table>`;
}

const renderers = { a: renderA, b: renderB, batch: renderBatch, compare: renderCompare };

async function main() {
  const response = await fetch('replay.json');
  const data = await response.json();
  const panel = $('#panel');
  const show = (tab) => {
    for (const button of document.querySelectorAll('.tabs button')) {
      button.setAttribute('aria-pressed', String(button.dataset.tab === tab));
    }
    panel.innerHTML = renderers[tab](data[tab === 'a' ? 'multi_agent_a' : tab === 'b' ? 'multi_agent_b' : tab]);
  };
  for (const button of document.querySelectorAll('.tabs button')) {
    button.addEventListener('click', () => show(button.dataset.tab));
  }
  show('a');
}

main().catch((error) => {
  $('#panel').textContent = '回放数据加载失败：' + error.message;
});
