/**
 * Conecta EFE — lista de massagem para impressão.
 * Office Scripts (Excel Online) + Power Automate.
 *
 * Entrada `dadosJson`: saída serializada da ação Selecionar (Select),
 * por exemplo: [{"Ordem":1,"Nome":"Patricia","Horas":"07:00"}].
 * O fluxo deve passar: string(body('Selecionar_agendamentos'))
 *
 * Execute em uma CÓPIA do arquivo Modelo_Lista_Massagem.xlsx.
 */
interface RegistroMassagem {
  Ordem?: string | number | null;
  Nome?: string | null;
  Horas?: string | number | null;
}

function normalizarHora(valor: string | number | null | undefined): string {
  if (valor === null || valor === undefined || valor === "") return "";
  if (typeof valor === "number") {
    const minutos = Math.round((valor - Math.floor(valor)) * 1440);
    return `${String(Math.floor(minutos / 60) % 24).padStart(2, "0")}:${String(minutos % 60).padStart(2, "0")}`;
  }
  const texto = String(valor).trim();
  const hora = texto.match(/(\d{1,2}):(\d{2})/);
  if (hora) return `${hora[1].padStart(2, "0")}:${hora[2]}`;
  const numero = Number(texto.replace(",", "."));
  if (numero > 0 && numero < 1) return normalizarHora(numero);
  return texto;
}

function estilizarBordas(intervalo: ExcelScript.Range, externo: boolean): void {
  const formato = intervalo.getFormat();
  const bordas = [
    ExcelScript.BorderIndex.edgeTop,
    ExcelScript.BorderIndex.edgeBottom,
    ExcelScript.BorderIndex.edgeLeft,
    ExcelScript.BorderIndex.edgeRight,
    ExcelScript.BorderIndex.insideHorizontal,
    ExcelScript.BorderIndex.insideVertical
  ];
  bordas.forEach((indice) => {
    const borda = formato.getRangeBorder(indice);
    borda.setStyle(ExcelScript.BorderLineStyle.continuous);
    borda.setColor("#8A8A8A");
    borda.setWeight(ExcelScript.BorderWeight.thin);
  });
  if (externo) {
    [ExcelScript.BorderIndex.edgeTop, ExcelScript.BorderIndex.edgeBottom,
     ExcelScript.BorderIndex.edgeLeft, ExcelScript.BorderIndex.edgeRight]
      .forEach((indice) => formato.getRangeBorder(indice).setWeight(ExcelScript.BorderWeight.medium));
  }
}

function main(workbook: ExcelScript.Workbook, dadosJson: string): { totalHorarios: number; vagos: number; intervalos: number } {
  if (!dadosJson || !dadosJson.trim()) throw new Error("O fluxo não enviou os agendamentos (dadosJson).");
  const entrada = JSON.parse(dadosJson) as RegistroMassagem[];
  if (!Array.isArray(entrada)) throw new Error("dadosJson deve conter um array de agendamentos.");
  if (entrada.length === 0) throw new Error("Não há linhas na lista de massagem.");

  const dados = entrada.map((registro) => ({
    ordem: registro.Ordem === null || registro.Ordem === undefined ? "" : String(registro.Ordem).trim(),
    nome: registro.Nome === null || registro.Nome === undefined ? "" : String(registro.Nome).trim(),
    horas: normalizarHora(registro.Horas)
  }));
  if (dados.some((item) => !/^\d{2}:\d{2}$/.test(item.horas))) {
    throw new Error("Existem linhas sem Horas válidas (HH:mm). Confira a seleção dos campos no Power Automate.");
  }

  // Ordenação por hora; evita depender da ordenação da consulta SharePoint.
  dados.sort((a, b) => a.horas.localeCompare(b.horas) || Number(a.ordem || 0) - Number(b.ordem || 0));

  const meio = Math.ceil(dados.length / 2);
  const ladoEsquerdo = dados.slice(0, meio);
  const ladoDireito = dados.slice(meio);
  const ultimaLinha = meio + 3;
  const planilha = workbook.getWorksheet("Lista de Massagem") ?? workbook.addWorksheet("Lista de Massagem");
  const utilizado = planilha.getUsedRange();
  if (utilizado) {
    utilizado.unmerge();
    utilizado.clear(ExcelScript.ClearApplyTo.all);
  }

  const formatarItem = (item: typeof dados[number] | undefined): (string | number)[] => {
    if (!item) return ["", "", ""];
    const nome = item.nome.toLowerCase() === "intervalo" && item.horas === "11:50" ? "Almoço" : item.nome;
    const ordem = /^\d+$/.test(item.ordem) ? Number(item.ordem) : item.ordem;
    return [ordem, nome, item.horas];
  };

  const matriz: (string | number | boolean)[][] = [];
  for (let i = 0; i < meio; i++) {
    matriz.push([...formatarItem(ladoEsquerdo[i]), "", ...formatarItem(ladoDireito[i])]);
  }

  // Uma escrita em lote, sem 47 operações de "Adicionar linha" no conector Excel.
  planilha.getRangeByIndexes(3, 0, meio, 7).setValues(matriz);
  planilha.getRange("A1").setValue("Momento Bem Estar com Quick Massagem");
  planilha.getRange("A2").setValue("Atente-se ao seu horário agendado");
  planilha.getRange("A3:G3").setValues([["Ordem", "Nome", "Horas", "", "Ordem", "Nome", "Horas"]]);
  planilha.getRange("A1:G1").merge();
  planilha.getRange("A2:G2").merge();

  const tudo = planilha.getRange(`A1:G${ultimaLinha}`);
  const formato = tudo.getFormat();
  formato.getFont().setName("Aptos");
  formato.getFont().setSize(10);
  formato.setHorizontalAlignment(ExcelScript.HorizontalAlignment.center);
  formato.setVerticalAlignment(ExcelScript.VerticalAlignment.center);
  formato.setRowHeight(23);
  formato.setWrapText(false);

  [["A:A", 65], ["B:B", 340], ["C:C", 70], ["D:D", 18],
   ["E:E", 65], ["F:F", 340], ["G:G", 70]].forEach((item) => {
    planilha.getRange(item[0] as string).getFormat().setColumnWidth(item[1] as number);
  });
  planilha.getRange(`B4:B${ultimaLinha}`).getFormat().setShrinkToFit(true);
  planilha.getRange(`F4:F${ultimaLinha}`).getFormat().setShrinkToFit(true);

  const titulo = planilha.getRange("A1:G1");
  titulo.getFormat().setRowHeight(42);
  titulo.getFormat().getFill().setColor("#D8D8D8");
  titulo.getFormat().getFont().setSize(14);
  titulo.getFormat().getFont().setBold(true);
  const subtitulo = planilha.getRange("A2:G2");
  subtitulo.getFormat().setRowHeight(33);
  subtitulo.getFormat().getFill().setColor("#E7E7E7");
  subtitulo.getFormat().getFont().setSize(12);
  subtitulo.getFormat().getFont().setItalic(true);

  ["A3:C3", "E3:G3"].forEach((endereco) => {
    const cabecalho = planilha.getRange(endereco);
    cabecalho.getFormat().getFill().setColor("#CDCDCD");
    cabecalho.getFormat().getFont().setSize(11);
    cabecalho.getFormat().getFont().setBold(true);
  });
  planilha.getRange("A3:G3").getFormat().setRowHeight(32);
  estilizarBordas(planilha.getRange(`A3:C${ultimaLinha}`), false);
  estilizarBordas(planilha.getRange(`E3:G${ladoDireito.length + 3}`), false);

  matriz.forEach((linha, indice) => {
    const nrLinha = indice + 4;
    if (linha[1] === "Intervalo" || linha[1] === "Almoço") {
      planilha.getRange(`A${nrLinha}:C${nrLinha}`).getFormat().getFill().setColor("#E4E4E4");
      planilha.getRange(`B${nrLinha}`).getFormat().getFont().setBold(true);
    }
    if (linha[5] === "Intervalo" || linha[5] === "Almoço") {
      planilha.getRange(`E${nrLinha}:G${nrLinha}`).getFormat().getFill().setColor("#E4E4E4");
      planilha.getRange(`F${nrLinha}`).getFormat().getFont().setBold(true);
    }
  });
  estilizarBordas(planilha.getRange(`A1:G${ultimaLinha}`), true);

  // A4 paisagem, área restrita aos horários e ajuste para uma página.
  const pagina = planilha.getPageLayout();
  pagina.setPaperSize(ExcelScript.PaperType.a4);
  pagina.setOrientation(ExcelScript.PageOrientation.landscape);
  pagina.setPrintArea(planilha.getRange(`A1:G${ultimaLinha}`));
  pagina.setZoom({ horizontalFitToPages: 1, verticalFitToPages: 1 });
  pagina.setCenterHorizontally(true);
  pagina.setPrintGridlines(false);
  pagina.setTopMargin(20);
  pagina.setBottomMargin(20);
  pagina.setLeftMargin(18);
  pagina.setRightMargin(18);

  return {
    totalHorarios: dados.filter((r) => r.ordem !== "").length,
    vagos: dados.filter((r) => r.ordem !== "" && r.nome === "").length,
    intervalos: dados.filter((r) => r.ordem === "").length
  };
}
