const overlay = document.getElementById("modal-overlay");
const modalContent = document.getElementById("modal-content");
const modalClose = document.getElementById("modal-close");

modalClose.addEventListener("click", () => overlay.classList.remove("active"));

document.querySelectorAll(".package").forEach((pkg) => {
  pkg.addEventListener("click", () => {
    const amount = pkg.dataset.amount;
    const gems = pkg.dataset.gems;
    startPurchase(amount, gems);
  });
});

document.getElementById("custom-btn").addEventListener("click", () => {
  const input = document.getElementById("custom-input");
  const amount = parseFloat(input.value);
  if (!amount || amount <= 0) {
    alert("Введи сумму больше нуля");
    return;
  }
  // примерный курс: 1 USDT = 24 гема (можно поменять под свои пакеты)
  const gems = Math.round(amount * 24);
  startPurchase(amount, gems);
});

async function startPurchase(amount, gems) {
  modalContent.innerHTML = `<p>Создаём счёт на оплату...</p>`;
  overlay.classList.add("active");

  try {
    const res = await fetch("/api/create-invoice", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ amount, asset: "USDT" }),
    });
    const data = await res.json();

    if (data.error) {
      modalContent.innerHTML = `<p>Ошибка: ${data.error}</p>`;
      return;
    }

    modalContent.innerHTML = `
      <h2>💎 ${gems} гемов</h2>
      <p>Сумма к оплате: ${amount} USDT</p>
      <a class="pay-link" href="${data.pay_url}" target="_blank">Оплатить через CryptoBot</a>
      <p class="status-waiting" id="status-text">Ожидаем оплату...</p>
    `;

    pollInvoiceStatus(data.invoice_id, gems);
  } catch (e) {
    modalContent.innerHTML = `<p>Не удалось связаться с сервером.</p>`;
  }
}

function pollInvoiceStatus(invoiceId, gems) {
  const statusText = document.getElementById("status-text");
  let attempts = 0;
  const maxAttempts = 180; // ~30 минут при интервале 10 сек

  const interval = setInterval(async () => {
    attempts++;
    try {
      const res = await fetch(`/api/invoice-status/${invoiceId}`);
      const data = await res.json();

      if (data.status === "paid") {
        clearInterval(interval);
        statusText.outerHTML = `<p class="status-success">Оплачено! ${gems} гемов начислено 🎉</p>`;
        creditGemsLocally(gems); // демо-начисление в этом браузере; на проде — через аккаунт пользователя
      } else if (data.status === "expired" || attempts >= maxAttempts) {
        clearInterval(interval);
        statusText.textContent = "Счёт истёк. Попробуй ещё раз.";
      }
    } catch (e) {
      // просто пробуем снова на следующем тике
    }
  }, 10000);
}

function creditGemsLocally(gems) {
  const current = parseInt(localStorage.getItem("gems") || "0", 10);
  localStorage.setItem("gems", current + gems);
}
