const $ = id => document.getElementById(id);
let zh = new URLSearchParams(location.search).get('lang') === 'zh';
let mode = 'extracted', current = '', result, custom = false;
const t = (en, cn) => zh ? cn : en;
const draftNames = () => [t('Bottles','总瓶数'),t('mL each','每瓶 mL'),t('Total mL','总量 mL'),'multipack'];
const factNames = () => [t('Contents','同款情况'),t('Factory units','厂家销售单元数'),t('Bottles per unit','每单元瓶数'),t('mL each','每瓶 mL'),t('Stated total mL','资料明示总量 mL')];
function word(v) {
  if (v === null) return t('Blank','空白');
  const map = {uniform:'同款',mixed:'混合',review:'待核',reject:'不符',ready:'相符',omit:'省略'};
  return zh && map[v] ? map[v] : String(v);
}
function txt(key, value) { $(key).textContent = value; }
function annotate() {
  document.documentElement.lang = zh ? 'zh-CN' : 'en';
  $('extracted').title=t('Open recorded extraction','查看原始提取记录');
  $('direct').title=t('Open recorded direct labels','查看原始判断结果');
  const labels = {
    lang:t('中文','English'), extracted:t('Extract + check','先提取再核对'), direct:t('Label directly','直接判断'),
    start:t('Score your own CSV ↓','给自己的 CSV 评分 ↓'), pairsText:t('Exact pairs','完全正确的题对'),
    fieldsText:t('Field labels matched','相符的字段判断'),riskText:t('Unsafe approvals','误放行'),
    noteTitle:t('Supply note','供货记录（英文）'),draftTitle:t('Listing draft','上架草稿'),
    expected:t('Key','参考'),got:t('Output','输出'),lf:t('Draft field','草稿字段'),le:t('Key','参考'),lg:t('Output','输出'),
    labels:t('Inspect the four verdicts','查看四项字段判断'),
    pilot:t('One run per method on 32 fictional offers. A pair counts only when all eight labels match. An unsafe approval passes an offer that needed a hold or correction. We added the source check after seeing both runs.','32 行虚构商品，每种方法各跑一次。每对的八项判断全部相符才得分。误放行指把需要核实或更正的整行判为通过。两次都跑完后，才增加资料完整性检查。'),
    tryTitle:t('Try your own model','换自己的模型试试'),
    steps:t('Choose a task. Give the downloaded text alone to a fresh chat. Paste the complete CSV here, without code fences. Keep these public cases out of training and tuning.','选择任务，把下载的英文题目单独交给一个新对话。将完整 CSV 粘贴到下方，去掉代码围栏。请勿使用这些公开题训练模型或调整提示词。'),
    pathA:t('1. Label directly','1. 直接判断'),pathB:t('2. Extract facts','2. 提取资料'),
    task:t('Get task (.txt)','下载题目 (.txt)'),score:t('Score CSV','核对 CSV'),
    reset:t('Clear and restore sample','清空并还原样例'),
    privacy:t('Scoring stays in this tab. Reloading clears your input. The report shows case IDs and differences.','仅在本页核对。刷新会清空输入。报告包含题号及差异。'),
    kit:t('Offline kit','完整离线包'),repo:t('Source and answer files','源码和答案'),
    practice:t('Try a bottle worksheet','练习核对组合装'),feedback:t('Report a disputed case','反馈有争议的题')
  };
  for (const [id, value] of Object.entries(labels)) txt(id,value);
  document.title = t('Packaging review','组合装复核') + ' · Claim Match';
  $('pick').setAttribute('aria-label',t('Case ID','题号'));
  $('method').setAttribute('aria-label',t('Task type','任务类型'));
  $('csv').setAttribute('aria-label',t('Paste predictions as CSV','粘贴 CSV 结果'));
  $('feedback').href='https://shizhen-yi.github.io/shizhen-yi/feedback/?project=agent-field-checks&task=claim-match&lang='+t('en','zh');
  $('practice').href='https://shizhen-yi.github.io/shizhen-yi/field-checks/litre.html?lang='+t('en','zh');
  if (location.protocol === 'file:') $('kit').href='https://shizhen-yi.github.io/shizhen-yi/field-checks/packing-test.zip';
  hint();
}
function hint(){
  $('csv').placeholder = test.samples[$('method').value].split('\n')[0];
}
function table(id,names,expected,got) {
  const body = $(id);
  body.replaceChildren();
  names.forEach((name,i) => {
    const line = body.insertRow();
    line.dataset.issue = got[i] === expected[i] ? 'no' : 'yes';
    for (const value of [name,word(expected[i]),word(got[i])]) line.insertCell().textContent = value;
  });
}
function drawCase() {
  const {evidence,draft} = test.cases.find(r => r.id === current);
  const {input,got,gold} = result.details[current];
  const extracted = mode === 'extracted';
  const ref = test.facts[current];
  const partner = test.pairs.find(pair => pair.includes(current)).find(id => id !== current);
  $('pick').value = current;
  txt('note',evidence);
  txt('partner',t('Compare ','对照 ')+partner+' ⇄');
  $('partner').onclick = () => {current=partner;drawCase();};
  txt('draft',t(word(draft.bottles)+' bottles × '+word(draft.each_ml)+' mL · Total '+word(draft.total_ml)+' mL',
      word(draft.bottles)+' 瓶 × '+word(draft.each_ml)+' mL · 总量 '+word(draft.total_ml)+' mL')+' · multipack '+word(draft.multipack));
  const [kind,u,n,v,total] = ref;
  let note;
  if (kind === 'mixed') note=t('Different products. Hold all four fields.','商品混合，四项都待核。');
  else if (!u || !n || !v) {
    note=v ? t('The note gives '+v+' mL per bottle. Missing grouping keeps all four verdicts on hold, even if the size disappears.','资料写明每瓶 '+v+' mL。分组未知，四项都待核，漏掉容量也不改变结论。') :
      t('The current bottle size is missing. Hold all four fields.','当前每瓶容量未知，四项都待核。');
  } else if (total !== null && total !== u*n*v) note=t('The stated volume conflicts with the calculation. Hold all four fields.','标注总量与计算冲突，四项都待核。');
  else note=u+' × '+n+' × '+v+' mL = '+u*n*v+' mL. '+t('Retailer count ','店家组合数 ')+word(u===1?'omit':u)+'. '+
    (Object.values(draft).includes(null) ? t('A blank draft field needs review.','草稿中的空白项需要核实。') :
    t('Count factory units grouped by the seller.','按店家合售的厂家销售单元计数。'));
  txt('why',note);
  txt('field',extracted?t('Source field','资料字段'):t('Draft field','草稿字段'));
  table('cells',extracted?factNames():draftNames(),extracted?ref:gold,extracted?input:got);
  $('extra').hidden=!extracted;
  if (extracted) table('labelCells',draftNames(),gold,got);
}
function render() {
  if(custom){
    txt('title',t('Your packaging review','你的组合装核对结果'));
    txt('lead',mode==='extracted' ? t('Inspect the supplied facts separately from the four verdicts. A correct verdict can hide a missing fact.','请把提取的资料和四项判断分开看。判断正确的记录也可能遗漏信息。') :
      t('Check the marked rows. A blank draft value needs review even when the correct attribute should be omitted.','请核对标出差异的行。即使正确做法是省略字段，也需要核实草稿中的空白。'));
  }else if(mode==='direct'){
    txt('title',t('Would you approve a blank field?','字段留空也能通过吗？'));
    txt('lead',t('The direct run let one listing through. The store should omit the attribute, but the draft never said if the omission was intentional.','直接判断时误放行了一条。店家应当省略这个字段，但草稿没有说明留空是否有意。'));
  }else{
    txt('title',t('All 16 pairs right. Where did 180 mL go?','16 对全答对，怎么还漏了 180 mL？'));
    txt('lead',t('One AI run left out two bottle sizes. The checker still got every verdict right. Compare the source notes with what the model kept.','一次 AI 提取漏掉了两个单瓶容量，后续核对的判断却全对了。把英文供货记录和提取结果放在一起看，就能发现差异。'));
  }
  const r=result.report;
  for (const m of ['direct','extracted']) $(m).setAttribute('aria-pressed',String(!custom && m===mode));
  txt('pairs',r.exact_pairs+' / '+r.pairs);txt('fields',r.field_matches+' / '+r.fields);
  txt('approvals',r.unsafe_approvals.length);
  txt('sources',(r.sources?r.sources.exact_rows:r.exact_rows)+' / '+r.rows);
  txt('sourceText',r.sources?t('Exact source rows','资料完全相符'):t('Exact label rows','判断完全相符'));
  txt('source',custom?(mode==='direct'?t('Your labels','你的判断'):t('Your extraction','你的提取结果')):t('Recorded run','保留的原始结果'));
  $('source').dataset.custom=custom?'yes':'no';
  txt('save',custom?t('Save your report','保存你的报告'):t('Save sample report','保存样例报告'));
  $('pick').replaceChildren();
  for (const row of test.cases) {
    const id=row.id;
    const issue=r.errors[id] || r.sources?.errors[id];
    $('pick').append(new Option(id+(issue?t(' · Check',' · 有差异'):''),id));
  }
  drawCase();
}
function show(m, outcome, own) {
  $('save').disabled=false;
  result=outcome;mode=m;custom=own;
  const r=outcome.report;
  current=Object.keys(r.sources?.errors||{})[0] || Object.keys(r.errors)[0] || test.cases[0].id;
  txt('message','');
  $('extra').open=false;
  render();
}
function example(m) {show(m,evaluateCSV(test,test.samples[m],m),false);}
function download(name,s) {
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([s],{type:'text/plain;charset=utf-8'}));
  a.download=name;
  document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href),15000);
}
$('lang').onclick=()=>{zh=!zh;annotate();render();txt('message','');};
$('pick').onchange=e=>{current=e.target.value;drawCase();};
for (const m of ['direct','extracted']) $(m).onclick=()=>example(m);
function edited(){if(custom) $('save').disabled=true;txt('message','');}
$('csv').oninput=edited;
$('method').onchange=()=>{hint();edited()};
$('task').onclick=()=>download('task-'+$('method').value+'.txt',test.tasks[$('method').value]);
$('score').onclick=()=>{
  const m=$('method').value;
  try {
    const scored=evaluateCSV(test,$('csv').value,m);
    show(m,scored,true);
    $('message').dataset.good='yes';
    txt('message',t('Scored 32 cases. Your results are above.','已核对 32 道题。结果见上方。'));
    $('results').scrollIntoView();
  } catch {
    $('save').disabled=true;
    $('message').dataset.good='no';
    txt('message',t('Previous results. Score again to save. Check the method, header, 32 unique IDs, values and 64 KiB limit.','结果未变，重新评分后可保存。请检查方法、表头、32 个唯一题号、格式及 64 KiB 限制。'));
  }
};
$('save').onclick=()=>download((custom?'my':'sample')+'-'+mode+'.json',JSON.stringify(result.report,null,2)+'\n');
$('reset').onclick=()=>{$('csv').value='';example('extracted');};
annotate();
example('extracted');
