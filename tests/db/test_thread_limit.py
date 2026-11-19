import json
import time
import random
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from curl_cffi import requests

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"

# Vamos a usar 30 productos al azar para cada prueba de hilos
PRODUCTOS_POR_PRUEBA = 30
MAX_REINTENTOS = 3

def fetch_product(url):
    """Intenta descargar el precio. Si falla 3 veces, devuelve False."""
    for intento in range(MAX_REINTENTOS):
        try:
            response = requests.get(
                url, 
                impersonate="chrome", 
                headers={"Accept-Language": "es-AR,es;q=0.9", "Cookie": f"vtex_segment={SEGMENT_COOKIE}"},
                timeout=10
            )
            # Verificamos que sea la página real y no un bloqueo
            if '"price"' in response.text and len(response.text) > 1000000:
                return True # Éxito
        except Exception:
            pass
        time.sleep(1) # Pausa antes de reintentar
    
    return False # Falló los 3 intentos

def test_thread_count(threads, urls):
    """Prueba un número específico de hilos. Devuelve True si TODOS tuvieron éxito."""
    print(f"\nProbando con {threads} hilos...")
    t0 = time.time()
    
    # Para ser rápidos, solo probamos los primeros `threads` productos de la lista
    # (No hace falta probar los 30 si con 10 ya vemos si VEA nos bloquea)
    urls_a_probar = urls[:max(threads * 2, 10)] 
    
    exitos = 0
    fallos = 0
    
    with ThreadPoolExecutor(max_workers=threads) as executor:
        futuros = {executor.submit(fetch_product, url): url for url in urls_a_probar}
        
        for futuro in as_completed(futuros):
            if futuro.result():
                exitos += 1
            else:
                fallos += 1
                
    duracion = time.time() - t0
    print(f"  -> Éxitos: {exitos} | Fallos: {fallos} | Tiempo: {duracion:.1f}s")
    
    # Si hay CUALQUIER fallo (un producto agotó sus 3 intentos), tocamos techo
    if fallos > 0:
        return False
    return True

def main():
    print("Leyendo catálogo...")
    urls = []
    with open(JSONL_FILE, "r", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            if p.get("available") is True and p.get("link"):
                urls.append(p["link"])
                
    random.shuffle(urls)
    # Tomamos 100 URLs para tener de sobra
    test_urls = urls[:100] 
    
    print("Iniciando Búsqueda Binaria de Hilos...")
    
    # PASO 1: Encontrar el techo duplicando
    bajo = 2
    alto = 2
    
    while True:
        if test_thread_count(alto, test_urls):
            bajo = alto
            alto *= 2
            print(f"✅ {bajo} hilos funcionaron. Subiendo a {alto}...")
            time.sleep(2)
        else:
            print(f"🛑 Techo encontrado en {alto} hilos (falló). El límite está entre {bajo} y {alto}.")
            break
            
        if alto > 128: # Límite de seguridad
            print("Límite de seguridad alcanzado (128 hilos).")
            break

    # PASO 2: Búsqueda binaria exacta entre 'bajo' y 'alto'
    print(f"\nIniciando búsqueda exacta entre {bajo} y {alto}...")
    while alto - bajo > 1:
        medio = (bajo + alto) // 2
        time.sleep(2) # Pausa para que VEA se enfríe
        
        if test_thread_count(medio, test_urls):
            bajo = medio
            print(f"✅ {medio} hilos funcionaron. Subiendo el mínimo a {bajo}.")
        else:
            alto = medio
            print(f"🛑 {medio} hilos fallaron. Bajando el techo a {alto}.")
            
    print("\n" + "="*50)
    print(f"🏆 EL LÍMITE EXACTO DE HILOS ES: {bajo}")
    print("="*50)
    print("Usaremos este número en VEA_prices_curl.py para máxima velocidad.")

if __name__ == "__main__":
    main()