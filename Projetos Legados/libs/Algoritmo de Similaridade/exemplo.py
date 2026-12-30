from similaridade import preparar_itens, encontrar_melhor_match

base = [
    "Empresa Alpha Ltda",
    "Comercial Beta ME",
    "Transportadora Gama Eireli"
]

base_preparada = preparar_itens(base)

consultas = [
    "ba lpha",
    "Comercial Beta",
    "Transportadora Gamma"
]

for consulta in consultas:
    resultado = encontrar_melhor_match(consulta, base_preparada)
    print(f"Consulta: {consulta}")
    print(f"Status: {resultado.status}")
    print(f"Melhor Original: {resultado.melhor_original}")  
    print(f"Melhor Normalizado: {resultado.melhor_normalizado}")
    print(f"Score: {resultado.score}")  
    print(f"Descrição: {resultado.descricao}")

