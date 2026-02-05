import streamlit as st
import pandas as pd
import random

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

# ---------------------------------------------------------
# 2. LÓGICA DE NEGOCIO (CONTROLLER)
# ---------------------------------------------------------

def calcular_demandas(ftp, avg_power, horas):
    """Calcula métricas fisiológicas básicas"""
    kj_work = (avg_power * (horas * 3600)) / 1000
    kcal_burn = kj_work  # Aprox 1:1 por ineficiencia humana (20-25%)
    
    # --- CORRECCIÓN: Variable renombrada para evitar SyntaxError ---
    if_factor = avg_power / ftp if ftp > 0 else 0
    
    # Determinar gramos/hora según zona
    if if_factor < 0.60:       req_g_hr = 30  # Paseo
    elif if_factor < 0.75:     req_g_hr = 60  # Zona 2/3
    elif if_factor < 0.90:     req_g_hr = 90  # Sweet Spot / Umbral
    else:                      req_g_hr = 100 # Carrera/VO2Max
    
    total_carbs_needed = req_g_hr * horas
    return kcal_burn, if_factor, req_g_hr, total_carbs_needed

def generar_plan_nutricional(carbs_needed, inventory_names):
    """
    Algoritmo simple para llenar los requerimientos con el inventario disponible.
    Prioriza sólidos para la base y geles para el ajuste fino.
    """
    plan = []
    current_carbs = 0
    
    # Filtramos la DB según lo que el usuario seleccionó que tiene
    available_products = [p for p in PRODUCT_DB if p['name'] in inventory_names]
    
    if not available_products:
        return [], 0
    
    # Ordenamos: Sólidos primero (base), luego Geles (relleno)
    # Lambda: Sólidos pesan 0, Geles pesan 1 (para ordenar)
    available_products.sort(key=lambda x: 0 if x['type'] == 'Sólido' else 1)
    
    # Bucle simple de llenado (Greedy approach)
    while current_carbs < carbs_needed:
        # Intentamos encontrar el mejor producto para llenar el hueco restante
        remaining = carbs_needed - current_carbs
        
        # Seleccionamos un producto. Si queda poco, priorizamos geles
        product = random.choice(available_products)
        
        # Lógica de refinamiento: Si falta poco (<30g), intenta forzar el uso de geles/bebida
        if remaining < 30:
             geles = [p for p in available_products if p['type'] in ['Gel', 'Bebida']]
             if geles: 
                 product = geles[0]
             # Si no hay geles, seguirá usando lo que haya (random)

        plan.append(product)
        current_carbs += product['carbs']
        
        # Breaker de seguridad para no bucles infinitos
        if len(plan) > 50: break
        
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
    # Crear lista de nombres para el multiselect
    all_product_names = [p['name'] for p in PRODUCT_DB]
    my_inventory = st.multiselect(
        "¿Qué tienes disponible hoy?", 
        all_product_names,
        default=[all_product_names[0], all_product_names[3]] # Default: 1 Gel y 1 Sólido
    )

# --- Main Area ---
st.title("CycleFuel Planner ⚡")
st.markdown("Calcula tu estrategia de alimentación basada en datos de potencia.")

if st.button("Generar Estrategia", type="primary"):
    
    # 1. Cálculos Físicos
    kcal, if_factor, g_hr, total_carbs = calcular_demandas(ftp, target_power, duration)
    
    # 2. Generar Plan (Algoritmo)
    plan_items, carbs_covered = generar_plan_nutricional(total_carbs, my_inventory)
    
    # --- Mostrar Resultados ---
    
    # Métricas clave en columnas
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Calorías", f"{int(kcal)} kcal")
    col2.metric("Intensidad (IF)", f"{if_factor:.2f}")
    col3.metric("Carbs/Hora", f"{g_hr}g")
    col4.metric("Total Carbs", f"{int(total_carbs)}g")
    
    # Mensaje de contexto según intensidad
    if if_factor < 0.65:
        st.info("🟢 **Zona 2 / Base:** Prioriza comida sólida (Rice Cakes, Barritas). Tu estómago puede digerir bien.")
    elif if_factor > 0.85:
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
                    max_value=max(resumen['Cantidad'])
                )
            },
            use_container_width=True
        )
        
        # Feedback visual del cumplimiento
        percent_covered = (carbs_covered / total_carbs) * 100
        # Validar que no pase de 100% para evitar error visual
        progress_val = min(percent_covered/100, 1.0)
        
        st.progress(progress_val, text=f"Cubierto: {int(carbs_covered)}g de {int(total_carbs)}g ({int(percent_covered)}%)")
        
    else:
        st.error("¡Tu alacena está vacía! Selecciona productos en la barra lateral.")

else:
    st.info("Configura tu salida en la izquierda y presiona Calcular.")