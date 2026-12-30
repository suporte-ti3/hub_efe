from fastapi import FastAPI, Request, Response

app = FastAPI()

VERIFY_TOKEN = "meu_token_whatsapp_123"


@app.get("/webhook")
async def verificar_webhook(request: Request):
    params = request.query_params

    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        print("Webhook verificado com sucesso!")
        return Response(content=challenge, media_type="text/plain")

    return Response(content="Token inválido", status_code=403)


@app.post("/webhook")
async def receber_webhook(request: Request):
    dados = await request.json()

    print("\n======= EVENTO RECEBIDO =======")
    print(dados)
    print("===============================\n")

    return {"status": "ok"}