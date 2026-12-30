/** Controlador visual DAS-PGDAS. */
let dasBusy = false;
async function initDas(root) {
    const $ = name => root.querySelector('[data-das="'+name+'"]');
    const call = async (method,...args) => {
        const api = await hubNativeReady;
        const result = await api["das_"+method](...args);
        if (!result.success) throw Error(result.message);
        return result.data;
    };
    let source="", count=0, year=new Date().getFullYear();
    const status = message => { $("status").textContent=message; };
    function busy(value) {
        dasBusy=value;
        for(const el of root.querySelectorAll("button,input")) el.disabled=value;
        if(!value) $("run").disabled=!count;
    }
    function metadata(data) {
        count=data.count;
        $("count").textContent=count;
        $("updated").textContent=data.updated?new Date(data.updated).toLocaleString("pt-BR"):"—";
    }
    function setSource(value) { source=value; $("source").textContent=value||"Selecione o diretório..."; }
    function renderJob(job) {
        for(const key of ["total","moved","errors"]) $(key).textContent=job[key];
        $("progress").max=Math.max(1,job.total);
        $("progress").value=Math.min(job.total,job.moved+job.errors);
        $("logs").textContent=job.logs.join("\n")||"Aguardando processamento...";
        $("logs").scrollTop=$("logs").scrollHeight;
    }
    async function refresh() {
        busy(true); status("Consultando base oficial...");
        try { metadata(await call("refresh")); status("Base atualizada."); }
        catch(error) { metadata({count:0}); status(error.message); }
        finally { busy(false); }
    }
    function calendar(open) { $("picker").hidden=!open; $("calendar").setAttribute("aria-expanded",String(open)); }
    function months() {
        $("year").textContent=year; $("months").replaceChildren();
        ["Jan","Fev","Mar","Abr","Mai","Jun","Jul","Ago","Set","Out","Nov","Dez"].forEach((month,index)=>{
            const button=document.createElement("button"); button.textContent=month;
            button.onclick=()=>{ $("competence").value=String(index+1).padStart(2,"0")+"/"+year; calendar(false); $("competence").focus(); };
            $("months").append(button);
        });
    }
    $("calendar").onclick=()=>{ const match=$("competence").value.match(/\/(\d{4})$/); if(match) year=Math.min(2100,Math.max(2000,Number(match[1]))); months(); calendar($("picker").hidden); };
    $("prev").onclick=()=>{year=Math.max(2000,year-1);months();};
    $("next").onclick=()=>{year=Math.min(2100,year+1);months();};
    root.addEventListener("keydown",event=>{if(event.key==="Escape")calendar(false);});
    root.addEventListener("click",event=>{if(!event.target.closest(".dasCalendarWrap"))calendar(false);});
    $("competence").oninput=()=>{const digits=$("competence").value.replace(/\D/g,"").slice(0,6);$("competence").value=digits.length>2?digits.slice(0,2)+"/"+digits.slice(2):digits;};
    $("refresh").onclick=refresh;
    $("back").onclick=()=>openDepartment("Tributário");
    $("select").onclick=async()=>{busy(true);try{const path=await call("select");if(path)setSource(path);}catch(error){status(error.message);}finally{busy(false);}};
    $("clear").onclick=async()=>{busy(true);try{const data=await call("metadata");setSource(data.source);$("competence").value="";renderJob({total:0,moved:0,errors:0,logs:[]});status("");}catch(error){status(error.message);}finally{busy(false);}};
    async function follow(job) {
        renderJob(job);
        while(job.active){await new Promise(resolve=>setTimeout(resolve,500));job=await call("status");renderJob(job);}
        status(job.errors?"Concluído com ocorrências. Confira o registro.":"Processamento concluído.");
    }
    $("run").onclick=async()=>{
        if(!/^(0[1-9]|1[0-2])\/(20\d{2}|2100)$/.test($("competence").value)||!source){status("Informe a competência e o diretório.");return;}
        if(!confirm("Movimentar os documentos da competência selecionada para as pastas dos clientes?"))return;
        calendar(false);busy(true);
        try{await follow(await call("start",{source,competence:$("competence").value}));}
        catch(error){status(error.message);}
        finally{busy(false);}
    };
    busy(true);
    try{const data=await call("metadata");metadata(data);setSource(data.source);const job=await call("status");if(job.active||job.finished)await follow(job);if(!count)await refresh();}
    catch(error){status(error.message);}
    finally{busy(false);}
}
