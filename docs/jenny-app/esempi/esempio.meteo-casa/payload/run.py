# Il meteo del posto in `place` (record "home"), da Open-Meteo: niente chiave, niente account.
URL = ("https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
       "&current=temperature_2m,apparent_temperature,precipitation,wind_speed_10m,weather_code")
DEFAULT = {"name": "Roma", "lat": 41.9, "lon": 12.5}
SKY = {0: "sereno", 1: "poco nuvoloso", 2: "nuvoloso", 3: "coperto", 45: "nebbia", 48: "nebbia",
       51: "pioviggine", 53: "pioviggine", 55: "pioviggine", 61: "pioggia debole",
       63: "pioggia", 65: "pioggia forte", 71: "neve debole", 73: "neve", 75: "neve forte",
       80: "rovesci", 81: "rovesci", 82: "rovesci forti", 95: "temporale", 96: "temporale",
       99: "temporale"}


def refresh(ctx):
    place = ctx.data("place").get("home") or DEFAULT
    data = ctx.http.get_json(URL.format(lat=place["lat"], lon=place["lon"]))
    cur = data["current"]  # una chiave che manca è un errore vero: niente valori inventati
    return {"state": {
        "temp": round(float(cur["temperature_2m"]), 1),
        "feels": round(float(cur["apparent_temperature"]), 1),
        "rain": round(float(cur["precipitation"]), 1),
        "wind": round(float(cur["wind_speed_10m"]), 1),
        "sky": SKY.get(int(cur["weather_code"]), "codice %s" % cur["weather_code"]),
        "online": True,
        "_source": "open-meteo.com, %s" % place["name"],
    }}
