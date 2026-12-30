workbook_path = r"Z:\Comum\6. Bases Gerais\Responsáveis empresas.xlsx"
column_name = 'CNPJ'
sheet_name = 'Ativos'
TIMEOT = 65
TRY_AGAIN = 3
URL_BASE = 'https://open.cnpja.com/office/'

NAME_OUTPUT = 'Relatorio Situacao CNPJ Clientes'
PATH = None


'''
EXEMPLO DE RETORNO DA API CNPJ
'''


# {'address': {'city': 'Jundiaí',
#              'country': {'id': 76, 'name': 'Brasil'},
#              'details': 'Sala 02',
#              'district': 'Jardim Morumbi',
#              'municipality': 3525904,
#              'number': '188',
#              'state': 'SP',
#              'street': 'Avenida Comendador Vicente Rossi',
#              'zip': '13209250'},
#  'alias': 'Efe Solucoes Empresariais',
#  'company': {'equity': 10000,
#              'id': '47216719',
#              'members': [{'person': {'age': '31-40',
#                                      'country': {'id': 76, 'name': 'Brasil'},
#                                      'id': '32edbfb9-8520-51b6-8e56-72494a26f5ee',
#                                      'name': 'Rodolfo Camargo de Freitas',
#                                      'taxId': '***757548**',
#                                      'type': 'NATURAL'},
#                           'role': {'id': 49, 'text': 'Sócio-Administrador'},
#                           'since': '2026-07-17'},
#                          {'person': {'age': '31-40',
#                                      'country': {'id': 76, 'name': 'Brasil'},
#                                      'id': '49c0a712-cc9a-561a-97e9-a64bb282682c',
#                                      'name': 'Felipe Shahin Franco',
#                                      'taxId': '***405428**',
#                                      'type': 'NATURAL'},
#                           'role': {'id': 22, 'text': 'Sócio'},
#                           'since': '2022-07-20'}],
#              'name': 'EFE CONSULTORIA EM GESTAO EMPRESARIAL LTDA',
#              'nature': {'id': 2062, 'text': 'Sociedade Empresária Limitada'},
#              'simei': {'history': [], 'optant': False, 'since': None},
#              'simples': {'history': [], 'optant': True, 'since': '2022-07-20'},
#              'size': {'acronym': 'ME', 'id': 1, 'text': 'Microempresa'}},
#  'emails': [{'address': 'legalizacao@efecontabilidade.com.br',
#              'domain': 'efecontabilidade.com.br',
#              'ownership': 'ACCOUNTING'}],
#  'founded': '2022-07-20',
#  'head': True,
#  'mainActivity': {'id': 8211300,
#                   'text': 'Serviços combinados de escritório e apoio '
#                           'administrativo'},
#  'phones': [{'area': '11', 'number': '45868000', 'type': 'LANDLINE'}],
#  'sideActivities': [{'id': 6203100,
#                      'text': 'Desenvolvimento e licenciamento de programas de '
#                              'computador não customizáveis'},
#                     {'id': 6204000,
#                      'text': 'Consultoria em tecnologia da informação'},
#                     {'id': 6209100,
#                      'text': 'Suporte técnico, manutenção e outros serviços em '
#                              'tecnologia da informação'},
#                     {'id': 7020400,
#                      'text': 'Atividades de consultoria em gestão empresarial, '
#                              'exceto consultoria técnica específica'},
#                     {'id': 7810800,
#                      'text': 'Seleção e agenciamento de mão de obra'},
#                     {'id': 8219999,
#                      'text': 'Preparação de documentos e serviços '
#                              'especializados de apoio administrativo não '
#                              'especificados anteriormente'},
#                     {'id': 8291100,
#                      'text': 'Atividades de cobrança e informações cadastrais'},
#                     {'id': 8599604,
#                      'text': 'Treinamento em desenvolvimento profissional e '
#                              'gerencial'}],
#  'status': {'id': 2, 'text': 'Ativa'},
#  'statusDate': '2022-07-20',
#  'suframa': [],
#  'taxId': '47216719000128',
#  'updated': '2026-08-26T19:26:57.742Z'}