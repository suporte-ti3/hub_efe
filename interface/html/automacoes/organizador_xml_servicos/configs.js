/** Interface do organizador de XMLs. */
let xmlBusy=false;
async function initXml(root){
    const $=key=>root.querySelector('[data-xml="'+key+'"]');
    const call=async(method,...args)=>{const api=await hubNativeReady;const result=await api["xml_"+method](...args);if(!result.success)throw Error(result.message);return result.data;};
    let ready=false;
    function busy(value,running=false){xmlBusy=value;for(const el of root.querySelectorAll("button,input"))el.disabled=value;$("cancel").disabled=!running;$("run").disabled=value||!ready;}
    function meta(data){for(const key of ["sheet","source","destination"])if(data.paths[key])$(key).textContent=data.paths[key];$("count").textContent=data.count+" clientes carregados";ready=!!data.count&&["sheet","source","destination"].every(k=>data.paths[k]);}
    function render(job){for(const key of ["total","moved","errors"])$(key).textContent=job[key];$("progress").max=Math.max(1,job.total);$("progress").value=Math.min(job.total,job.moved+job.errors);$("logs").textContent=job.logs.join("\n")||"Aguardando processamento...";$("logs").scrollTop=$("logs").scrollHeight;}
    const status=msg=>$("status").textContent=msg;
    async function follow(job){render(job);while(job.active){busy(true,true);await new Promise(resolve=>setTimeout(resolve,500));job=await call("status");render(job);}status(job.cancelled?"Cancelado.":job.errors?"Concluído com ocorrências.":"Processamento concluído.");}
    $("back").onclick=()=>openDepartment("Geral");
    $("competence").oninput=()=>{const d=$("competence").value.replace(/\D/g,"").slice(0,6);$("competence").value=d.length>2?d.slice(0,2)+"/"+d.slice(2):d;};
    for(const [button,key] of [["pickSheet","sheet"],["pickSource","source"],["pickDestination","destination"]])$(button).onclick=async()=>{busy(true);try{meta(await call("select",key));status("");}catch(e){status(e.message);}finally{busy(false);}};
    $("cancel").onclick=async()=>{try{await call("cancel");status("Cancelamento solicitado; aguardando arquivo atual.");}catch(e){status(e.message);}};
    $("run").onclick=async()=>{if(!confirm("Mover os XMLs para o destino selecionado?"))return;busy(true);try{await follow(await call("start",$("competence").value));}catch(e){status(e.message);}finally{busy(false);}};
    busy(true);try{meta(await call("metadata"));const job=await call("status");if(job.active||job.finished)await follow(job);}catch(e){status(e.message);}finally{busy(false);}
}