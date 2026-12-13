document.addEventListener("DOMContentLoaded", () => {
  const dateInput = document.querySelector("#visit_date");
  const timeSelect = document.querySelector("#visit_time");
  const formCard = document.querySelector(".booking-form-card");
  if (!dateInput || !timeSelect || !formCard) return;

  const loadSlots = async () => {
    timeSelect.replaceChildren(new Option("Загружаем свободное время…", ""));
    timeSelect.disabled = true;
    if (!dateInput.value) {
      timeSelect.replaceChildren(new Option("Сначала выберите дату", ""));
      return;
    }
    try {
      const response = await fetch(`${formCard.dataset.slotsUrl}?date=${encodeURIComponent(dateInput.value)}`);
      if (!response.ok) throw new Error("slots request failed");
      const data = await response.json();
      timeSelect.replaceChildren(
        new Option(data.slots.length ? "Выберите время" : "Свободных интервалов нет", ""),
        ...data.slots.map((slot) => new Option(slot, slot))
      );
      timeSelect.disabled = false;
    } catch {
      timeSelect.replaceChildren(new Option("Не удалось загрузить свободное время", ""));
    }
  };

  dateInput.addEventListener("change", loadSlots);
  if (dateInput.value) loadSlots();
});
