const mapElement = document.querySelector("#yandex-map");
const escapeHtml = (value) => {
  const element = document.createElement("span");
  element.textContent = String(value ?? "");
  return element.innerHTML;
};

if (mapElement && window.ymaps) {
  const points = JSON.parse(mapElement.dataset.points || "[]");
  ymaps.ready(() => {
    const center = points.length
      ? [points[0].latitude, points[0].longitude]
      : [53.7576, 87.1361];
    const map = new ymaps.Map(mapElement, { center, zoom: points.length ? 11 : 10, controls: ["zoomControl"] });
    const bounds = [];
    points.forEach((point) => {
      const coordinates = [point.latitude, point.longitude];
      bounds.push(coordinates);
      const marker = new ymaps.Placemark(coordinates, {
        balloonContentHeader: escapeHtml(point.name),
        balloonContentBody: `${escapeHtml(point.city)}, ${escapeHtml(point.address)}`,
        hintContent: point.name
      }, { preset: "islands#orangeAutoIcon" });
      marker.events.add("click", () => {
        const card = document.querySelector(point.url);
        if (card) card.scrollIntoView({ behavior: "smooth", block: "center" });
      });
      map.geoObjects.add(marker);
    });
    if (bounds.length > 1) map.setBounds(bounds, { checkZoomRange: true, zoomMargin: 36 });
  });
}
