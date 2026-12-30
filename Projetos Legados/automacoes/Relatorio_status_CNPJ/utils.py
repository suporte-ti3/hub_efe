def pont_remove_document(document):
    '''
    remove os pontos e traços de um cnpj
    '''
    return ''.join(character for character in str(document) if character.isdigit())


def verify_cnpj_cpf(document):
    '''
    Recebe um numero de documento:
    Baseado na quantidade de digitos 14 ou 11
    retorna: True se cnpj
    retorn: False se cpf
    '''
    document = pont_remove_document(document)

    if len(document) == 14:
        return True
    if len(document) == 11:
        return False

    raise ValueError('O documento deve possuir 11 dígitos (CPF) ou 14 dígitos (CNPJ).')

def remove_duplicates(list:list):
    '''
    Função para remover duplicatas na lista
    '''
    return set(list)
#===============================
