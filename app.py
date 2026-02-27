import streamlit as st
import pandas as pd

# ---------------------------------------------------------
# 1. CONFIGURACIÓN Y DATOS (MODELO)
# ---------------------------------------------------------
st.set_page_config(page_title="CycleFuel AI", page_icon="🚴")

# Base de datos extendida
PRODUCT_DB = [
    {"name": "SiS Beta Fuel Gel", "type": "Gel", "carbs": 40, "digest": "Fast"},
    {"name": "Gel Genérico (Gu/Hammer)", "type": "Gel", "carbs": 22, "digest": "Fast"},
    {"name": "Maurten Drink 320", "type": "Bebida", "carbs": 80, "digest": "Fast"},
    {"name": "Rice Cake Casero", "type": "Sólido", "carbs": 30, "digest": "Slow"},
    {"name": "Gerber/Papilla", "type": "Puré", "carbs": 18, "digest": "Medium"},
    {"name": "Barrita Clif/Oat", "type": "Sólido", "carbs": 40, "digest": "Slow"},
    {"name": "Plátano", "type": "Sólido", "carbs": 25, "digest": "Slow"},
]

# Orden de prioridad de digestión: Sólidos primero (base), rápidos al final (relleno)
DIGEST_ORDER = {"Slow": 0, "Medium": 1, "Fast": 2}

# ---------------------------------------------------------
# 2. LÓGICA DE NEGOCIO (CONTROLLER)
# ---------------------------------------------------------

def calcular_demandas(ftp, avg_power, horas, weight):
    """Calcula métricas fisiológicas básicas"""
    kj_work = (avg_power * (horas * 3600)) / 1000
    kcal_burn = kj_work  # ~1:1 kJ mecánico ≈ kcal quemada (eficiencia ~23-25%)

    if_factor = avg_power / ftp if ftp > 0 else 0
    watts_per_kg = avg_power / weight if weight > 0 else 0

    # Determinar gramos/hora según zona de intensidad (IF)
    if if_factor < 0.60:
        req_g_hr = 30   # Paseo / Recuperación
    elif if_factor < 0.75:
        req_g_hr = 60   # Zona 2/3
    elif if_factor < 0.90:
        req_g_hr = 90   # Sweet Spot / Umbral
    else:
        req_g_hr = 100  # Carrera / VO2Max

    total_carbs_needed = req_g_hr * horas
    return kcal_burn, if_factor, watts_per_kg, req_g_hr, total_carbs_needed


def generar_plan_nutricional(carbs_needed, inventory_names):
    """
    Algoritmo greedy determinista para cubrir los requerimientos de carbohidratos.
    Prioriza sólidos (digestión lenta) para la base y geles/bebidas para ajuste fino.
    """
    if carbs_needed <= 0:
        return [], 0

    available_products = [p for p in PRODUCT_DB if p['name'] in inventory_names]

    if not available_products:
        return [], 0

    # Ordenar por velocidad de digestión: Slow → Medium → Fast
    available_products.sort(key=lambda x: DIGEST_ORDER.get(x['digest'], 1))

    fast_products = [p for p in available_products if p['digest'] in ('Fast', 'Medium')]

    plan = []
    current_carbs = 0

    while current_carbs < carbs_needed:
        remaining = carbs_needed - current_carbs

        # Para ajuste final (<30g), priorizar productos de digestión rápida
        if remaining < 30 and fast_products:
            # Elegir el producto rápido que minimice el exceso
            product = min(fast_products, key=lambda p: abs(p['carbs'] - remaining))
        else:
            # Iterar en orden round-robin de forma determinista
            product = available_products[len(plan) % len(available_products)]

        plan.append(product)
        current_carbs += product['carbs']

        # Breaker de seguridad para evitar bucles infinitos
        if len(plan) > 50:
            break

    return plan, current_carbs


# ---------------------------------------------------------
# 3. INTERFAZ DE USUARIO (VIEW)
# ---------------------------------------------------------

# --- Sidebar: Configuración ---
with st.sidebar:
    st.header("🚴 Perfil del Ciclista")
    ftp = st.number_input("FTP (Watts)", 100, 500, 280)
    weight = st.number_input("Peso (kg)", 40, 120, 70)

    st.divider()

    st.header("📅 Datos de la Salida")
    duration = st.slider("Duración (horas)", 1.0, 10.0, 3.0, 0.5)
    target_power = st.slider("Potencia Promedio Estimada (W)", 50, 400, 180)

    st.divider()

    st.header("🎒 Tu Alacena (Inventario)")
    all_product_names = [p['name'] for p in PRODUCT_DB]
    my_inventory = st.multiselect(
        "¿Qué tienes disponible hoy?",
        all_product_names,
        default=[all_product_names[0], all_product_names[3]]  # Default: 1 Gel y 1 Sólido
    )

# --- Main Area ---
st.title("CycleFuel Planner ⚡")
st.markdown("Calcula tu estrategia de alimentación basada en datos de potencia.")

if st.button("Generar Estrategia", type="primary"):

    # 1. Cálculos Físicos
    kcal, if_factor, w_per_kg, g_hr, total_carbs = calcular_demandas(
        ftp, target_power, duration, weight
    )

    # 2. Generar Plan (Algoritmo)
    plan_items, carbs_covered = generar_plan_nutricional(total_carbs, my_inventory)

    # --- Mostrar Resultados ---

    # Métricas clave en columnas
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Calorías", f"{int(kcal)} kcal")
    col2.metric("Intensidad (IF)", f"{if_factor:.2f}")
    col3.metric("W/kg", f"{w_per_kg:.2f}")
    col4.metric("Carbs/Hora", f"{g_hr}g")
    col5.metric("Total Carbs", f"{int(total_carbs)}g")

    # Mensaje de contexto según intensidad
    if if_factor < 0.65:
        st.info("🟢 **Zona 2 / Base:** Prioriza comida sólida (Rice Cakes, Barritas). Tu estómago puede digerir bien.")
    elif if_factor <= 0.85:
        st.info("🟡 **Intensidad Media (Sweet Spot):** Mezcla sólidos y geles. Hidrátate bien.")
    else:
        st.warning("🔴 **Alta Intensidad:** Tu estómago sufrirá. Usa mayormente Geles y Bebida (líquidos).")

    st.divider()

    # Mostrar la Lista de Compras / Plan
    st.subheader("🎒 Tu Mochila para hoy:")

    if plan_items:
        # Convertir lista de diccionarios a DataFrame para mostrar bonito
        df_plan = pd.DataFrame(plan_items)

        # Agrupar por producto (Ej: "3x SiS Gel")
        resumen = df_plan['name'].value_counts().reset_index()
        resumen.columns = ['Producto', 'Cantidad']

        # Mostrar tabla interactiva
        st.dataframe(
            resumen,
            column_config={
                "Cantidad": st.column_config.ProgressColumn(
                    "Cantidad",
                    format="%d u",
                    min_value=0,
                    max_value=int(max(resumen['Cantidad']))
                )
            },
            use_container_width=True
        )

        # Feedback visual del cumplimiento
        if total_carbs > 0:
            percent_covered = (carbs_covered / total_carbs) * 100
            progress_val = min(percent_covered / 100, 1.0)
            st.progress(progress_val, text=f"Cubierto: {int(carbs_covered)}g de {int(total_carbs)}g ({int(percent_covered)}%)")

    else:
        st.error("¡Tu alacena está vacía! Selecciona productos en la barra lateral.")

else:
    st.info("Configura tu salida en la izquierda y presiona Calcular.")
