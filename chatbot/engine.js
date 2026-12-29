/** Estado e operações do atendimento, independentes do DOM. */
let tulioBot = tulioDefaultBot;
let tulioNodes = [];
let tulioPath = ["root"];
let tulioFeedback = null;
let tulioRetries = [];
const tulioSupportHint = "Se as opções acima não correspondem ou resolvem o que você precisa, você pode abrir uma solicitação de suporte no app de suporte. Abra-o instantaneamente no botão no final da página. 😊";

function tulioNode(id) {
    return tulioNodes.find(node => node.id === id);
}

function tulioChildren(id) {
    return tulioNodes.filter(node => node.parent === id);
}

function tulioResetConversation() {
    tulioPath = ["root"];
    tulioFeedback = null;
    tulioRetries = [];
}

function tulioSelect(id) { tulioPath.push(id); tulioFeedback = null; }
function tulioAccept() { tulioFeedback = "yes"; }
function tulioRetry() { tulioRetries.push([...tulioPath]); tulioPath = ["root"]; tulioFeedback = null; }
function tulioBack() { if (tulioPath.length > 1) tulioPath.pop(); tulioFeedback = null; }
