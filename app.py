# Tablero de películas populares con la API de TMDB
# Herramientas de Visualización · IDIA224 · Unidad III
#
# El token NO va en este archivo. Vive en .streamlit/secrets.toml
# en mi equipo y en la sección Secrets de Streamlit Cloud al publicar.

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

# Paleta del curso
GRIS = "#B9C3D1"
AZUL = "#1C4C9A"
COLORES = ["#1C4C9A", "#E69F00", "#56B4E9", "#009E73", "#0072B2", "#B9C3D1"]

st.set_page_config(page_title="Películas populares (TMDB)", layout="wide")
st.title("¿Qué hace popular a una película?")
st.write(
    "Tablero con las películas más populares del momento según TMDB "
    "(The Movie Database). Los datos se consultan en vivo a su API."
)

# --- Token ---
try:
    TOKEN = st.secrets["mi_token"]
except Exception:
    TOKEN = None

if not TOKEN or TOKEN == "AQUI_VA_TU_TOKEN":
    st.error(
        "Falta el token de TMDB. En tu equipo crea el archivo "
        ".streamlit/secrets.toml con la línea:  mi_token = \"tu-token\"  "
        "y en Streamlit Cloud pega la misma línea en Settings > Secrets."
    )
    st.stop()


# --- Consulta a la API (con caché) ---
@st.cache_data(ttl=3600, show_spinner="Consultando la API de TMDB...")
def cargar_peliculas(token):
    base = "https://api.themoviedb.org/3"

    # Catálogo de géneros: id -> nombre
    r = requests.get(
        f"{base}/genre/movie/list",
        params={"api_key": token, "language": "es-ES"},
        timeout=15,
    )
    r.raise_for_status()
    generos = {g["id"]: g["name"] for g in r.json()["genres"]}

    # Películas ordenadas por popularidad, 15 páginas = 300 registros
    filas = []
    for pagina in range(1, 16):
        r = requests.get(
            f"{base}/discover/movie",
            params={
                "api_key": token,
                "language": "es-ES",
                "sort_by": "popularity.desc",
                "vote_count.gte": 100,
                "page": pagina,
            },
            timeout=15,
        )
        r.raise_for_status()
        for p in r.json()["results"]:
            ids_genero = p.get("genre_ids") or []
            filas.append(
                {
                    "titulo": p.get("title"),
                    "fecha_estreno": p.get("release_date"),
                    "popularidad": p.get("popularity"),
                    "calificacion": p.get("vote_average"),
                    "votos": p.get("vote_count"),
                    "genero": generos.get(ids_genero[0], "Sin género")
                    if ids_genero
                    else "Sin género",
                }
            )

    df = pd.DataFrame(filas)
    df["fecha_estreno"] = pd.to_datetime(df["fecha_estreno"], errors="coerce")
    df = df.dropna(subset=["fecha_estreno", "calificacion", "popularidad"])
    df["anio"] = df["fecha_estreno"].dt.year
    return df


try:
    df = cargar_peliculas(TOKEN)
except requests.RequestException:
    st.error(
        "La API de TMDB no respondió o rechazó la consulta. "
        "Revisa que el token sea válido e inténtalo de nuevo en unos minutos."
    )
    st.stop()

if df.empty:
    st.warning("La API no devolvió películas. Inténtalo de nuevo más tarde.")
    st.stop()

# --- Controles (barra lateral) ---
st.sidebar.header("Filtros")

anio_min, anio_max = int(df["anio"].min()), int(df["anio"].max())
rango_anios = st.sidebar.slider(
    "Año de estreno", anio_min, anio_max, (anio_min, anio_max)
)

generos_disponibles = ["Todos"] + sorted(df["genero"].unique())
genero_elegido = st.sidebar.selectbox("Género principal", generos_disponibles)

votos_min = st.sidebar.slider(
    "Votos mínimos", 100, int(df["votos"].max()), 100, step=100
)

filtrado = df[
    (df["anio"] >= rango_anios[0])
    & (df["anio"] <= rango_anios[1])
    & (df["votos"] >= votos_min)
]
if genero_elegido != "Todos":
    filtrado = filtrado[filtrado["genero"] == genero_elegido]

st.sidebar.caption(f"Registros cargados de la API: {len(df)}")

if filtrado.empty:
    st.warning(
        "No hay películas con esos filtros. Amplía el rango de años, "
        "baja los votos mínimos o elige otro género."
    )
    st.stop()

# --- Indicadores ---
c1, c2, c3, c4 = st.columns(4)
c1.metric("Películas mostradas", f"{len(filtrado):,}")
c2.metric("Calificación promedio", f"{filtrado['calificacion'].mean():.2f} / 10")
c3.metric("Popularidad promedio", f"{filtrado['popularidad'].mean():.1f}")
c4.metric("Votos en total", f"{int(filtrado['votos'].sum()):,}")

st.divider()

# --- Gráfica 1: distribución de la calificación ---
st.subheader("Distribución")
fig1 = px.histogram(
    filtrado,
    x="calificacion",
    nbins=20,
    title="Casi ninguna película popular baja de 5: la calificación se concentra entre 6 y 8",
    labels={"calificacion": "Calificación promedio (0 a 10)", "count": "Películas"},
)
fig1.update_traces(marker_color=GRIS)
fig1.add_vline(
    x=filtrado["calificacion"].mean(),
    line_color=AZUL,
    line_width=3,
    annotation_text=f"Promedio: {filtrado['calificacion'].mean():.2f}",
)
fig1.update_yaxes(title_text="Películas")
st.plotly_chart(fig1, use_container_width=True)
st.caption("¿Cómo se reparten las calificaciones? ¿Hay casos extremos?")

# --- Gráfica 2: comparación por género ---
st.subheader("Comparación")
por_genero = (
    filtrado.groupby("genero")
    .agg(peliculas=("titulo", "count"), calificacion_media=("calificacion", "mean"))
    .reset_index()
)
por_genero = por_genero[por_genero["peliculas"] >= 3].sort_values(
    "calificacion_media"
)

if por_genero.empty:
    st.info("Con estos filtros no hay géneros con al menos 3 películas para comparar.")
else:
    mejor = por_genero.iloc[-1]["genero"]
    colores = [AZUL if g == mejor else GRIS for g in por_genero["genero"]]
    fig2 = px.bar(
        por_genero,
        x="calificacion_media",
        y="genero",
        orientation="h",
        title=f"{mejor} es el género mejor calificado de lo que estás viendo",
        labels={
            "calificacion_media": "Calificación promedio (0 a 10)",
            "genero": "Género principal",
        },
        hover_data=["peliculas"],
    )
    fig2.update_traces(marker_color=colores)
    fig2.update_xaxes(range=[0, 10])
    st.plotly_chart(fig2, use_container_width=True)
    st.caption("¿Qué género tiene mejor calificación promedio?")

# --- Gráfica 3: relación popularidad vs calificación ---
st.subheader("Relación")
fig3 = px.scatter(
    filtrado,
    x="popularidad",
    y="calificacion",
    color="genero",
    size="votos",
    hover_name="titulo",
    log_x=True,
    color_discrete_sequence=COLORES,
    title="Ser popular no significa estar bien calificado",
    labels={
        "popularidad": "Popularidad (índice TMDB, escala logarítmica)",
        "calificacion": "Calificación promedio (0 a 10)",
        "genero": "Género principal",
    },
)
st.plotly_chart(fig3, use_container_width=True)
st.caption("¿La popularidad y la calificación se mueven juntas? Cada punto es una película; el tamaño es su cantidad de votos.")

# --- Gráfica 4: evolución por año ---
st.subheader("Evolución")
por_anio = (
    filtrado.groupby("anio")
    .agg(peliculas=("titulo", "count"), calificacion_media=("calificacion", "mean"))
    .reset_index()
)
fig4 = px.line(
    por_anio,
    x="anio",
    y="peliculas",
    markers=True,
    title="Lo popular hoy es casi todo reciente: el catálogo se carga a los últimos años",
    labels={"anio": "Año de estreno", "peliculas": "Películas"},
)
fig4.update_traces(line_color=AZUL, marker_color=AZUL)
st.plotly_chart(fig4, use_container_width=True)
st.caption("¿Cómo cambió con el tiempo la cantidad de películas populares por año de estreno?")

st.divider()
st.caption(
    "Fuente: API de TMDB (The Movie Database), películas ordenadas por "
    "popularidad con al menos 100 votos. La popularidad es un índice propio "
    "de TMDB que combina visitas, votos y actividad reciente."
)
