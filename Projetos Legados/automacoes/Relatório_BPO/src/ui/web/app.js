const $ = selector => document.querySelector(selector);
const datasets = {
  recebimentos:{head:[],rows:[]}, pagamentos:{head:[],rows:[]},
  faturamento:{head:[],rows:[]}, boletos:{head:[],rows:[]}
};
let activeTab = "recebimentos";
let lastVersion = -1;
let outputDirectory = "";

function localISO(value){return `${value.getFullYear()}-${String(value.getMonth()+1).padStart(2,"0")}-${String(value.getDate()).padStart(2,"0")}`}
function formatDate(value){if(!value)return "";const [y,m,d]=value.split("-");return `${d}/${m}/${y}`}
function brl(value){return Number(value).toLocaleString("pt-BR",{minimumFractionDigits:2,maximumFractionDigits:2})}
function escapeHtml(value){const div=document.createElement("div");div.textContent=String(value??"");return div.innerHTML}
function selectedMode(){return document.querySelector('input[name="modo"]:checked').value}

function setInitialDates(){
  const now=new Date(), first=new Date(now.getFullYear(),now.getMonth(),1), last=new Date(now.getFullYear(),now.getMonth()+1,0);
  $("#competencia").value=localISO(first).slice(0,7);
  $("#dataInicial").value=localISO(first);
  $("#dataFinal").value=localISO(last);
  updatePeriod();
}

function updateMode(){
  const competence=selectedMode()==="competencia";
  $("#competenceBlock").hidden=!competence;
  $("#periodBlock").hidden=competence;
  $("#periodTitle").textContent=competence?"Competência":"Período";
  updatePeriod();
}

function updatePeriod(){
  if(selectedMode()==="competencia"){
    const [y,m]=($("#competencia").value||"-").split("-");
    $("#periodoChip").textContent=m?`Competência: ${m}/${y}`:"Competência: —";
  }else{
    $("#periodoChip").textContent=`Período: ${formatDate($("#dataInicial").value)} — ${formatDate($("#dataFinal").value)}`;
  }
}

function periodPayload(){
  if(selectedMode()==="periodo")return {data_inicial:$("#dataInicial").value,data_final:$("#dataFinal").value};
  const [year,month]=$("#competencia").value.split("-").map(Number);
  return {data_inicial:`${year}-${String(month).padStart(2,"0")}-01`,data_final:localISO(new Date(year,month,0))};
}

function renderTable(){
  const data=datasets[activeTab]||{head:[],rows:[]};
  $("#tableHead").innerHTML=data.head.length?`<tr>${data.head.map(h=>`<th class="${/valor|aberto/i.test(h)?"valor":""}">${escapeHtml(h)}</th>`).join("")}</tr>`:"";
  $("#tableBody").innerHTML=data.rows.map(row=>`<tr>${row.map((value,index)=>{
    const header=data.head[index]||"";
    const shown=typeof value==="number"&&/valor|saldo|aberto/i.test(header)?brl(value):value;
    const content=/status|situação/i.test(header)?`<span class="pill">${escapeHtml(shown)}</span>`:escapeHtml(shown);
    return `<td class="${/valor|aberto/i.test(header)?"valor":""}">${content}</td>`;
  }).join("")}</tr>`).join("");
  $("#emptyPreview").hidden=data.rows.length>0;
}

function renderState(state){
  if(state.versao===lastVersion)return;
  lastVersion=state.versao;
  Object.entries(state.metricas).forEach(([key,value])=>{
    const element=document.querySelector(`[data-kpi="${key}"]`);
    if(element)element.textContent=value==null?"—":key==="saldo"?brl(value):Number(value).toLocaleString("pt-BR");
  });
  Object.assign(datasets,state.datasets);
  renderTable();

  const percentage=Math.max(0,Math.min(100,state.percentual||0));
  $("#progressPercent").textContent=`${percentage}%`;
  $("#progressFill").style.width=`${percentage}%`;
  $("#currentProcess").textContent=state.mensagem;
  $("#btnExecutar").disabled=state.executando;
  $("#btnExecutar span").textContent=state.executando?"Processando...":"Executar fechamento";

  const light=$("#statusLight");
  light.className=`status-light ${state.status==="executando"?"running":state.status==="concluido"?"done":state.status==="erro"?"error":""}`;
  $("#statusText").textContent=state.status==="executando"?"Fechamento em execução":state.status==="concluido"?"Fechamento concluído":state.status==="erro"?"Execução interrompida":"Pronto para executar";
  if(state.status==="erro"&&!$("#errorDialog").open){
    $("#errorMessage").textContent=state.erro;
    $("#errorDetails").textContent=state.detalhes;
    $("#errorDialog").showModal();
  }
}

async function poll(){
  if(!window.pywebview?.api)return;
  try{renderState(await window.pywebview.api.obter_estado())}catch(error){console.error(error)}
}

async function selectDirectory(){
  try{
    const selected=await window.pywebview.api.selecionar_diretorio(outputDirectory);
    if(selected){outputDirectory=selected;$("#outputDirectory").value=selected}
  }catch(error){console.error(error)}
}

async function execute(){
  const payload={...periodPayload(),diretorio_saida:outputDirectory};
  if(!payload.data_inicial||!payload.data_final){alert("Informe o período do fechamento.");return}
  if(payload.data_inicial>payload.data_final){alert("A data inicial não pode ser posterior à data final.");return}
  if(!payload.diretorio_saida){alert("Selecione o diretório de saída.");return}
  $("#btnExecutar").disabled=true;
  window.pywebview.api.executar(payload).catch(console.error);
}

document.querySelectorAll('input[name="modo"]').forEach(element=>element.addEventListener("change",updateMode));
[$("#competencia"),$("#dataInicial"),$("#dataFinal")].forEach(element=>element.addEventListener("change",updatePeriod));
document.querySelectorAll(".tab").forEach(button=>button.addEventListener("click",()=>{
  document.querySelectorAll(".tab").forEach(tab=>tab.classList.remove("active"));
  button.classList.add("active");activeTab=button.dataset.tab;renderTable();
}));
$("#btnDirectory").addEventListener("click",selectDirectory);
$("#btnExecutar").addEventListener("click",execute);
window.addEventListener("pywebviewready",async()=>{
  const config=await window.pywebview.api.configuracao_inicial();
  outputDirectory=config.diretorio_saida;
  $("#outputDirectory").value=outputDirectory;
  await poll();setInterval(poll,400);
});
setInitialDates();updateMode();renderTable();
