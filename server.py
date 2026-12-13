import os
import hashlib
import hmac
import json

import requests
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv

load_dotenv()

CRYPTO_PAY_TOKEN = os.getenv("CRYPTO_PAY_TOKEN")
CRYPTO_PAY_API = "https://pay.crypt.bot/api"

app = Flask(__name__)

# простое хранилище в памяти: invoice_id -> статус/сумма (на проде лучше использовать базу данных)
invoices = {}


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/create-invoice", methods=["POST"])
def create_invoice():
    data = request.get_json()
    amount = data.get("amount")
    asset = data.get("asset", "USDT")

    if not amount or float(amount) <= 0:
        return jsonify({"error": "Некорректная сумма"}), 400

    headers = {"Crypto-Pay-API-Token": CRYPTO_PAY_TOKEN}
    payload = {
        "asset": asset,
        "amount": str(amount),
        "description": "Донат на сайте",
        "paid_btn_name": "callback",
        "paid_btn_url": request.host_url,
    }
    resp = requests.post(f"{CRYPTO_PAY_API}/createInvoice", json=payload, headers=headers)
    result = resp.json()

    if not result.get("ok"):
        return jsonify({"error": "Не удалось создать счёт"}), 500

    invoice = result["result"]
    invoices[invoice["invoice_id"]] = {"amount": amount, "status": "active"}

    return jsonify({
        "invoice_id": invoice["invoice_id"],
        "pay_url": invoice["bot_invoice_url"],
    })


@app.route("/api/invoice-status/<int:invoice_id>")
def invoice_status(invoice_id):
    """Фронтенд периодически опрашивает этот эндпоинт, чтобы узнать, оплачено ли."""
    headers = {"Crypto-Pay-API-Token": CRYPTO_PAY_TOKEN}
    params = {"invoice_ids": str(invoice_id)}
    resp = requests.get(f"{CRYPTO_PAY_API}/getInvoices", params=params, headers=headers)
    result = resp.json()

    if result.get("ok") and result["result"]["items"]:
        status = result["result"]["items"][0]["status"]
        if invoice_id in invoices:
            invoices[invoice_id]["status"] = status
        return jsonify({"status": status})

    return jsonify({"status": "unknown"}), 404


@app.route("/api/webhook", methods=["POST"])
def webhook():
    """CryptoBot может сам стучаться сюда при оплате (настраивается в приложении CryptoBot)."""
    body = request.get_data()
    signature = request.headers.get("crypto-pay-api-signature", "")

    secret = hashlib.sha256(CRYPTO_PAY_TOKEN.encode()).digest()
    check_hash = hmac.new(secret, body, hashlib.sha256).hexdigest()

    if not hmac.compare_digest(check_hash, signature):
        return jsonify({"error": "Неверная подпись"}), 403

    update = json.loads(body)
    if update.get("update_type") == "invoice_paid":
        invoice = update["payload"]
        invoices[invoice["invoice_id"]] = {"amount": invoice["amount"], "status": "paid"}
        # здесь можно, например, отправить уведомление себе в телеграм

    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
