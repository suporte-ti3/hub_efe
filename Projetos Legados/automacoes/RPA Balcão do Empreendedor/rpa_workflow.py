import json
import re
from pathlib import Path
from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape
import pandas as pd
from windows_storage import read_settings, read_credentials
from Microsoft.microsoft_apps import Outlook
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4

ROOT = Path(__file__).resolve().parent
WAITING = 'Análise aguardando avaliação do órgão analisador.'
DEFAULT_TEMPLATE = "Prezado Cliente,\n\nSua solicitação na prefeitura com número {solicitacao} está em análise.\n\nDetalhes da Solicitação:\n- Interessado: {interessado}\n- Atividade: {atividade}\n- Assunto: {assunto}\n- Data de Cadastro: {data_cadastro}\n- Hora de Cadastro: {hora_cadastro}\n- Situação: {situacao}\n\nEstamos acompanhando o andamento da sua solicitação e manteremos você informado.\n\nAtenciosamente,\nGrupo EFE"
TEMPLATE_FIELDS = {'razao_social':'Razão Social','cnpj_cpf':'CNPJ/CPF','cfm':'CFM',
    'solicitacao':'Número','interessado':'Interessado','atividade':'Atividade',
    'assunto':'Assunto','data_cadastro':'Data de Cadastro','hora_cadastro':'Hora de Cadastro',
    'situacao':'situacao'}
SAMPLE_VALUES = {'razao_social':'MIL GRAU - ADEGA E COMERCIO LTDA','cnpj_cpf':'00.000.000/0001-00',
    'cfm':'170646 - 2','solicitacao':'447040','interessado':'MIL GRAU - ADEGA E COMERCIO LTDA',
    'atividade':'1223 - COMERCIO VAREJISTA DE BEBIDAS','assunto':'Nova Inscrição',
    'data_cadastro':'24/07/2023','hora_cadastro':'15:13:02',
    'situacao':'Solicitação aguardando avaliação do(s) órgão(s) analisadores.'}

def render_template(template, values):
    if not isinstance(template,str) or not template.strip() or len(template)>30000:
        raise ValueError('Modelo vazio ou muito longo.')
    pattern=r'\{([a-z_]+)\}'
    remainder=re.sub(pattern,'',template)
    if '{' in remainder or '}' in remainder:
        raise ValueError('Variável com formato inválido.')
    def replace(match):
        key=match.group(1)
        if key not in TEMPLATE_FIELDS:
            raise ValueError('Variável desconhecida: '+key)
        value=str(values.get(key) or '').strip()
        if not value:
            raise ValueError('Informação ausente: '+key)
        return value
    return re.sub(pattern,replace,template)

DEFAULT = {'client_template': DEFAULT_TEMPLATE, 'sender': 'suporte.ti3@grupoefe.com.br',
           'recipients': ['legalizacao@efecontabilidade.com.br'],
           'rules': {WAITING: 'cliente', 'Análise possui informativo(s) não atendido(s).': 'legal',
                     'Análise indeferida.': 'legal'}, 'simulation': True}

def norm(value):
    return ' '.join(str(value).casefold().split()).rstrip('.')

def valid_email(value):
    return bool(re.fullmatch(r'[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+', value))

def load_settings():
    data=json.loads(json.dumps(DEFAULT))
    data.update(read_settings())
    return data

def load_clients(path):
    df = pd.read_excel(path, sheet_name=0, dtype=str, keep_default_na=False)
    if list(df.columns[:3]) != ['Razão Social', 'CNPJ/CPF', 'E-mail']:
        raise ValueError('Padrão obrigatório: Razão Social | CNPJ/CPF | E-mail')
    if df.empty:
        raise ValueError('Planilha sem clientes.')
    return df

def read_profile(page):
    return {key: page.locator('#ctl00_ContentPlaceHolder1_DadosPessoa_' + suffix).inner_text(timeout=5000).strip()
            if page.locator('#ctl00_ContentPlaceHolder1_DadosPessoa_' + suffix).count() else ''
            for key, suffix in [('CFM','lblCFM'), ('Atividade','lblAtividade')]}

def read_requests(page):
    return page.evaluate("""() => {
        const out = [];
        for (const [n,cat,suffix] of [[1,'Informativos','imgInformativos'],[2,'Em análise','imgAnalises'],[3,'Triagem/Uso de Solo','imgAnalises']]) {
            const t = document.querySelector('[id$="grvSolicitacoesTab'+n+'"]');
            if (!t) continue;
            for (const row of t.rows) {
                if (!row.getClientRects().length || !row.querySelector('td')) continue;
                const b = row.querySelector('input[id$="_'+suffix+'"]');
                const sol = row.querySelector('[id$="_lblSol"]');
                if (!sol) continue;
                if (!b || !b.getClientRects().length || b.disabled) throw Error('Solicitação sem ação disponível');
                out.push({categoria:cat,id:b.id,solicitacao:sol.innerText.trim(),
                    assunto:row.querySelector('[id$="_lblAssunto"]')?.innerText.trim() || row.cells[2]?.innerText.trim() || ''});
            }
        }
        return out;
    }""")

def read_details(page):
    return page.evaluate("""() => {
        const out = {};
        const keys = {'Número':'Número','Interessado':'Interessado','CFM':'CFM','Atividade':'Atividade','Assunto':'Assunto','Data de Cadastro':'Data de Cadastro','Hora de Cadastro':'Hora de Cadastro'};
        for (const row of document.querySelectorAll('tr')) {
            for (let i=0;i<row.cells.length-1;i++) {
                const c=row.cells[i];
                if(c.querySelector('table')) continue;
                const k=c.innerText.trim().replace(/:$/,'');
                if(keys[k]) out[keys[k]]=row.cells[i+1].innerText.trim();
            }
        }
        return out;
    }""")

def read_notice(page):
    fields = {'Número':'lblSolicitacao','analise':'lblAnalise','Informativo':'lblInformativo',
              'Envio':'lblEnvio','Expira em':'lblData','Órgão':'lblOrgaoInteressado',
              'Responsável':'lblNomeResponsavel','Telefone':'lblTelefone'}
    out = {k: page.locator('#ctl00_ContentPlaceHolder1_'+v).inner_text(timeout=10000).strip() for k,v in fields.items()}
    out['despacho'] = page.evaluate("""() => {
        for (const row of document.querySelectorAll('tr')) {
            const cells=Array.from(row.cells);
            const i=cells.findIndex(c=>c.innerText.trim()==='Despacho informado:');
            if(i>=0 && cells[i+1]) return cells[i+1].innerText.trim();
        }
        const el=Array.from(document.querySelectorAll('span,label,td')).find(e=>e.innerText.trim()==='Despacho informado:');
        return el?.nextElementSibling?.innerText.trim() || '';
    }""")
    if not out['despacho']:
        out['despacho']='Despacho não localizado; revisão necessária.'
    out['situacao']='Informativo aguardando atendimento'
    return out

def eligible(r, group, settings):
    if r.get('Categoria') != 'Em análise':
        return False
    rules = {norm(k):v for k,v in settings['rules'].items()}
    if rules.get(norm(r.get('situacao',''))) != 'cliente':
        return False
    root = r.get('Solicitação','').split('.')[0]
    related = [x for x in group if x.get('Solicitação','').split('.')[0]==root]
    return all(x.get('Categoria')=='Em análise' and rules.get(norm(x.get('situacao','')))=='cliente'
               and norm(x.get('informativos',''))=='não há informativos para essa análise'
               and 'não atendido' not in norm(x.get('situacao','')) for x in related)

def make_pdf(rows):
    buf=BytesIO()
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import os
    styles=getSampleStyleSheet()
    regular, bold = 'Times-Roman', 'Times-Bold'
    fonts = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
    if (fonts/'times.ttf').is_file() and (fonts/'timesbd.ttf').is_file():
        pdfmetrics.registerFont(TTFont('ReportTimes', str(fonts/'times.ttf')))
        pdfmetrics.registerFont(TTFont('ReportTimesBold', str(fonts/'timesbd.ttf')))
        regular, bold = 'ReportTimes', 'ReportTimesBold'
    styles['BodyText'].fontName=regular
    styles['BodyText'].fontSize=10
    styles['BodyText'].leading=12
    for name in ('Title','Heading2','Heading3'):
        styles[name].fontName=bold
    from reportlab.lib.styles import ParagraphStyle
    styles.add(ParagraphStyle('TableHeader', parent=styles['BodyText'], fontName=bold))
    styles['Title'].textColor=colors.HexColor('#B91C1C')
    styles['Heading2'].textColor=colors.HexColor('#24566B')
    styles['Heading3'].textColor=colors.HexColor('#24566B')
    def p(v, style='BodyText'):
        return Paragraph(escape(str(v or '—')).replace('\n','<br/>'),styles[style])
    story=[p('Relatório de Solicitações - RPA Balcão do Empreendedor - '+datetime.now().strftime('%d/%m/%Y %H:%M'),'Title')]
    groups={}
    for r in rows:
        groups.setdefault((r['Razão Social'],r['CNPJ/CPF']),[]).append(r)
    for (name,doc), group in groups.items():
        story += [p('Cliente: '+name,'Heading2'),p('CNPJ/CPF: '+doc),
                  p('CFM: '+group[0].get('CFM','')),p('Atividade: '+group[0].get('Atividade','')),
                  p('Data de verificação: '+group[0].get('Verificação',''))]
        for r in group:
            if not r.get('Categoria'):
                story.append(p(r.get('situacao',r.get('Situação',''))))
        for cat in ('Informativos','Em análise','Triagem/Uso de Solo'):
            story.append(p(cat+':','Heading3'))
            items=[r for r in group if r.get('Categoria')==cat]
            if not items:
                story.append(p('Nenhuma solicitação localizada nesta seção.'))
            if cat == 'Informativos':
                for r in items:
                    fields=[('Solicitação','Solicitação'),('Assunto','Assunto'),('Análise','analise'),('Situação','situacao')]
                    fields += [(k,k) for k in ('Informativo','Envio','Expira em','Órgão','Responsável','Telefone')]
                    fields += [('Despacho','despacho'),('Status','status')]
                    table=LongTable([[p(label,'TableHeader'),p(r.get(key,''))] for label,key in fields],
                                    colWidths=[115,384],splitByRow=1,splitInRow=1)
                    table.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.4,colors.grey),
                        ('BACKGROUND',(0,0),(0,-1),colors.HexColor('#EEEEEE')),('VALIGN',(0,0),(-1,-1),'TOP')]))
                    story += [table,Spacer(1,8)]
            elif items:
                fields=[('Solicitação','Solicitação'),('Análise','analise'),('Situação','situacao'),
                        ('Informativos','informativos'),('Status','status')]
                data=[[p(label,'TableHeader') for label,key in fields]]
                data.extend([p(r.get(key,'')) for label,key in fields] for r in items)
                table=LongTable(data,colWidths=[65,43,140,125,126],repeatRows=1,splitByRow=1,splitInRow=1)
                table.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.4,colors.grey),
                    ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#EEEEEE')),('VALIGN',(0,0),(-1,-1),'TOP')]))
                story += [table,Spacer(1,8)]
    SimpleDocTemplate(buf,pagesize=A4,leftMargin=42,rightMargin=42,topMargin=35,bottomMargin=35).build(story)
    return buf.getvalue()

def finish(rows, settings, status, diagnostics, complete):
    groups={}
    for r in rows:
        groups.setdefault(r['CNPJ/CPF'],[]).append(r)
    outlook=None
    simulation=settings.get('simulation',True)
    if not simulation and complete:
        try:
            c=read_credentials()
            outlook=Outlook(c['CLIENT_ID'],c['TENANT_ID'],c['CLIENT_SECRET'],settings['sender'])
        except Exception as e:
            diagnostics.capture(e)
    sent=set()
    for group in groups.values():
        for r in group:
            if not r.get('Categoria'):
                continue
            if not eligible(r,group,settings):
                r['status']='Somente Legalização / revisão'
                continue
            email=r.get('E-mail','')
            if not valid_email(email):
                r['status']='Legalização: e-mail de contato ausente ou inválido'
                continue
            if not r.get('Número'):
                r['status']='Legalização: número da solicitação ausente'
                continue
            values={key:r.get(field,'') for key,field in TEMPLATE_FIELDS.items()}
            if norm(values['situacao'])==norm(WAITING):
                values['situacao']=SAMPLE_VALUES['situacao']
            try:
                body=render_template(settings.get('client_template',DEFAULT_TEMPLATE),values)
            except ValueError:
                r['status']='Legalização: modelo inválido ou dados da mensagem incompletos'
                continue
            key=(r['CNPJ/CPF'],r['Número'])
            if key in sent:
                r['status']='Comunicação já processada nesta execução'
                continue
            if simulation or not complete or outlook is None:
                r['status']='Simulação: envio não realizado' if simulation else 'Envio não realizado: execução incompleta ou API indisponível'
                continue
            sent.add(key)
            status('Enviando e-mail ao cliente...')
            try:
                outlook.send_mail(email,'Acompanhamento de Solicitação na Prefeitura – '+r['Número'],body)
                r['status']='E-mail aceito pelo Microsoft Graph'
            except Exception as e:
                diagnostics.capture(e)
                r['status']='Envio não confirmado; revisão da Legalização'
    status('Gerando relatório PDF...')
    pdf=make_pdf(rows)
    result='Concluído' if complete else 'Concluído com falhas'
    if simulation:
        result+=' (simulação)'
    elif outlook:
        status('Enviando relatório para o departamento legal...')
        try:
            outlook.send_mail(settings['recipients'],'Relatório de Solicitações - Balcão do Empreendedor',
                'Relatório de análises localizadas dos clientes no Balcão do Empreendedor:',
                attachments=[('Relatorio_Balcao_Empreendedor.pdf',pdf)])
        except Exception as e:
            diagnostics.capture(e)
            result='PDF disponível; envio à Legalização não confirmado'
    else:
        result='PDF disponível; envio automático não realizado'
    status(result)
    return {'status':result,'pdf':pdf}
