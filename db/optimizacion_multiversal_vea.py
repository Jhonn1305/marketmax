import asyncio
import json
import time
import random
import sys
import itertools
import math
import os
from pathlib import Path
from playwright.async_api import async_playwright

# --- CONFIGURACIÓN DE COLORES ANSI ---
os.system('')
C_GREEN = '\033[92m'
C_RED = '\033[91m'
C_YELLOW = '\033[93m'
C_CYAN = '\033[96m'
C_RESET = '\033[0m'
C_BOLD = '\033[1m'

BASE_DIR = Path(__file__).resolve().parent.parent
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"

PRODUCTOS_POR_PRUEBA = 100
WR_MINIMO = 90.0
COOLDOWN_BASE = 10
COOLDOWN_ACTUAL = 10

# 🔥 FIX 1: Timeouts calibrados según Fase 0 (avg 4.2s, max 6.9s)
MINIMOS = {
    "workers": 2,
    "wait_until": "commit",
    "state": "attached",
    "timeouts": (3000, 8000)
}

CANDIDATOS = {
    "workers": [2, 4, 8, 12, 16, 24],  # Techo 24 (8GB RAM + Akamai)
    "wait_until": ["commit", "domcontentloaded"],
    "state": ["attached", "visible"],
    "timeouts": [(3000, 6000), (4000, 8000), (6000, 12000)]
}

GLOBAL_BEST = {"config": None, "time": float('inf'), "wr": 0, "strategy": ""}

def get_browser_args():
    return ['--disable-gpu', '--disable-dev-shm-usage', '--no-sandbox', '--blink-settings=imagesEnabled=false']

def format_elapsed(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    if h > 0: return f"{h}h {m:02d}m {s:02d}s"
    elif m > 0: return f"{m}m {s:02d}s"
    return f"{s}s"

# 🔥 FIX 2: Separar timeout de block
async def scrape_price(page, url, config):
    try:
        response = await page.goto(url, wait_until=config["wait_until"], timeout=config["timeouts"][0])
        if response and response.status in [403, 429]:
            return None, "block"
            
        content = await page.content()
        if "Access Denied" in content or ("Akamai" in content and "Reference #" in content):
            return None, "block"

        try:
            btn_cerrar = page.locator('button:has-text("Ahora no")').first
            if await btn_cerrar.is_visible(timeout=600):
                await btn_cerrar.click()
                await asyncio.sleep(0.3)
        except Exception:
            pass

        try:
            selector = "div#priceContainer, div[class*='sellingPriceValue']"
            await page.wait_for_selector(selector, state=config["state"], timeout=config["timeouts"][1])
            
            precios_js = await page.evaluate("""
                () => {
                    const el = document.querySelector('#priceContainer') || document.querySelector('[class*="sellingPriceValue"]');
                    if (!el) return [];
                    let parent = el.parentElement.parentElement.parentElement;
                    let text = parent ? parent.innerText : el.innerText;
                    let matches = text.match(/\\$([0-9.,]+)/g);
                    if (!matches) return [];
                    return matches.map(m => parseFloat(m.replace('$', '').replace(/\\./g, '').replace(',', '.')));
                }
            """)
            if len(precios_js) >= 1: 
                return min(precios_js), "ok"
            return None, "error"
        except Exception:
            return None, "timeout"  # Ahora el timeout se marca distinto
            
    except Exception as e:
        if "Timeout" in str(e):
            return None, "timeout"
        return None, "error"

async def evaluar_config(config, urls, label=""):
    if config["workers"] <= 0: return 0, float('inf'), False, {}
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=get_browser_args())
        context = await browser.new_context(
            viewport={'width': 800, 'height': 600},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            storage_state=str(SESSION_FILE) if SESSION_FILE.exists() else None
        )
        await context.route("**/*", lambda route: route.abort() if route.request.resource_type in ["image", "stylesheet", "font", "media"] else route.continue_())
        
        # 🔥 FIX 3: Agregamos timeout a las stats
        stats = {"ok": 0, "block": 0, "error": 0, "timeout": 0, "completed": 0}
        total = len(urls)
        queue = asyncio.Queue()
        for url in urls: queue.put_nowait(url)
            
        inicio = time.time()

        def draw_progress():
            elapsed = time.time() - inicio
            pct = (stats["completed"] / total) * 100
            filled = int(30 * stats["completed"] / total)
            bar = '█' * filled + '░' * (30 - filled)
            
            rate = stats["completed"] / elapsed if elapsed > 0 else 0
            remaining = total - stats["completed"]
            eta = remaining / rate if rate > 0 else 0
            
            sys.stdout.write(f"\r\033[K  {C_CYAN}⏳ {label[:35]:<35}{C_RESET} |{bar}| {pct:5.1f}% [{stats['completed']}/{total}] ETA:{eta:.0f}s | {C_GREEN}✓{stats['ok']}{C_RESET} {C_RED}🚫{stats['block']}{C_RESET} {C_YELLOW}⏰{stats['timeout']}{C_RESET} {C_YELLOW}❌{stats['error']}{C_RESET}")
            sys.stdout.flush()

        async def worker():
            page = await context.new_page()
            while True:
                try: url = queue.get_nowait()
                except asyncio.QueueEmpty: break
                
                precio, status = await scrape_price(page, url, config)
                stats[status] += 1
                stats["completed"] += 1
                draw_progress()
            await page.close()

        workers = [asyncio.create_task(worker()) for _ in range(config["workers"])]
        await asyncio.gather(*workers)
        
        elapsed = time.time() - inicio
        await context.close()
        await browser.close()

        wr = (stats["ok"] / total) * 100
        # 🔥 FIX 2: Ahora solo es bloqueo si hubo bloqueos reales
        is_blocked = stats["block"] > (total * 0.1)
        return wr, elapsed, is_blocked, stats

async def test_config(config, urls, strategy_name, label=""):
    global COOLDOWN_ACTUAL
    
    wr, tiempo, is_blocked, stats = await evaluar_config(config, urls, label)
    
    sys.stdout.write("\r\033[K")
    
    if wr >= WR_MINIMO and not is_blocked:
        print(f"  {C_GREEN}{C_BOLD}✅ WIN {C_RESET} {label[:45]:<45} | WR: {C_GREEN}{wr:5.1f}%{C_RESET} | T: {tiempo:5.1f}s | Tmo:{stats['timeout']}")
        if tiempo < GLOBAL_BEST["time"]:
            GLOBAL_BEST["config"] = config.copy()
            GLOBAL_BEST["time"] = tiempo
            GLOBAL_BEST["wr"] = wr
            GLOBAL_BEST["strategy"] = strategy_name
            print(f"      {C_YELLOW}🏆 ¡NUEVO RÉCORD GLOBAL!{C_RESET}")
    elif is_blocked:
        print(f"  {C_RED}{C_BOLD}🚫 BLOCK{C_RESET} {label[:45]:<45} | WR: {C_RED}{wr:5.1f}%{C_RESET} | Blk:{stats['block']} Tmo:{stats['timeout']}")
        COOLDOWN_ACTUAL = min(COOLDOWN_ACTUAL * 2, 120)
        print(f"  {C_YELLOW}⚠️ Bloqueo detectado. Enfriamiento sube a {COOLDOWN_ACTUAL}s...{C_RESET}")
    else:
        print(f"  {C_RED}{C_BOLD}❌ LOSE {C_RESET} {label[:45]:<45} | WR: {C_RED}{wr:5.1f}%{C_RESET} | Err:{stats['error']} Tmo:{stats['timeout']}")

    if not is_blocked:
        COOLDOWN_ACTUAL = max(COOLDOWN_BASE, COOLDOWN_ACTUAL // 2)
        
    await asyncio.sleep(COOLDOWN_ACTUAL)
    return wr, tiempo, is_blocked

# --- ESTRATEGIAS ---
async def estrategia_coliseo(urls):
    print(f"\n{C_BOLD}{C_CYAN}=== 🥊 ESTRATEGIA 1: EL COLISEO ==={C_RESET}")
    base = MINIMOS.copy()
    
    print(f"  {C_CYAN}-> Búsqueda Exponencial de Workers...{C_RESET}")
    current_w = 1
    last_success = 1
    first_fail = None
    
    while current_w <= 24:
        cfg = base.copy(); cfg["workers"] = current_w
        wr, t, is_blocked = await test_config(cfg, urls, "Coliseo", label=f"Exp: Workers={current_w}")
        if wr >= WR_MINIMO and not is_blocked:
            last_success = current_w
            current_w *= 2
        else:
            first_fail = current_w
            break
            
    best_w = last_success
    if first_fail:
        print(f"  {C_CYAN}-> Refinando con Búsqueda Binaria ({last_success} a {first_fail})...{C_RESET}")
        low, high = last_success, first_fail
        while low <= high:
            mid = (low + high) // 2
            if mid == last_success or mid == first_fail: break
            cfg = base.copy(); cfg["workers"] = mid
            wr, t, is_blocked = await test_config(cfg, urls, "Coliseo", label=f"Bin: Workers={mid}")
            if wr >= WR_MINIMO and not is_blocked: best_w = mid; low = mid + 1
            else: high = mid - 1
                
    print(f"  {C_GREEN}🏅 Workers Óptimo: {best_w}{C_RESET}")
    
    combos = [
        ["workers", "timeouts"],
        ["workers", "wait_until"],
        ["workers", "state"],
        ["workers", "timeouts", "wait_until"],
        ["workers", "timeouts", "state"],
        ["workers", "wait_until", "state", "timeouts"]
    ]
    
    for c in combos:
        print(f"  {C_CYAN}🎲 Combinando: {c}{C_RESET}")
        opts = []
        for m in c:
            if m == "workers": opts.append([best_w])
            else: opts.append(CANDIDATOS[m])
            
        for combo in itertools.product(*opts):
            cfg = base.copy()
            for i, m in enumerate(c): cfg[m] = combo[i]
            label = " | ".join([f"{c[i][:3]}={combo[i]}" for i in range(len(c))])
            await test_config(cfg, urls, "Coliseo", label=label)

async def estrategia_oraculo(urls):
    print(f"\n{C_BOLD}{C_CYAN}=== 🔮 ESTRATEGIA 2: EL ORÁCULO ==={C_RESET}")
    def random_config():
        return {
            "workers": random.choice([2, 4, 8, 12, 16]),
            "wait_until": random.choice(CANDIDATOS["wait_until"]),
            "state": random.choice(CANDIDATOS["state"]),
            "timeouts": random.choice(CANDIDATOS["timeouts"])
        }
    def mutate(cfg):
        new_cfg = cfg.copy()
        m = random.choice(list(CANDIDATOS.keys()))
        new_cfg[m] = random.choice(CANDIDATOS[m])
        return new_cfg

    pool = [random_config() for _ in range(5)]
    results = []
    
    for i, cfg in enumerate(pool):
        wr, t, is_blocked = await test_config(cfg, urls, "Oráculo", label=f"Random {i+1}")
        if wr >= WR_MINIMO and not is_blocked: results.append((t, cfg))

    for i in range(8):
        if not results: break
        results.sort(key=lambda x: x[0])
        best_cfg = results[0][1]
        new_cfg = mutate(best_cfg)
        wr, t, is_blocked = await test_config(new_cfg, urls, "Oráculo", label=f"Mutación {i+1}")
        if wr >= WR_MINIMO and not is_blocked: results.append((t, new_cfg))

async def estrategia_casino(urls):
    print(f"\n{C_BOLD}{C_CYAN}=== 🎰 ESTRATEGIA 3: EL CASINO ==={C_RESET}")
    arms = [{
        "workers": random.choice([2, 4, 8, 12, 16]),
        "wait_until": random.choice(CANDIDATOS["wait_until"]),
        "state": random.choice(CANDIDATOS["state"]),
        "timeouts": random.choice(CANDIDATOS["timeouts"])
    } for _ in range(6)]
        
    pulls = {i: 0 for i in range(6)}
    rewards = {i: 0.0 for i in range(6)}
    
    for t in range(1, 13):
        ucb_scores = {}
        for i in range(6):
            if pulls[i] == 0: ucb_scores[i] = float('inf')
            else:
                avg_reward = rewards[i] / pulls[i]
                ucb_scores[i] = avg_reward + 1.5 * math.sqrt(math.log(t) / pulls[i])
                
        best_arm_idx = max(ucb_scores, key=ucb_scores.get)
        cfg = arms[best_arm_idx]
        
        wr, tiempo, is_blocked = await test_config(cfg, urls, "Casino", label=f"Brazo {best_arm_idx}")
        pulls[best_arm_idx] += 1
        if wr >= WR_MINIMO and not is_blocked:
            rewards[best_arm_idx] += (1.0 / tiempo) if tiempo > 0 else 0

# --- MAIN ---
async def main():
    print(f"{C_BOLD}Cargando productos...{C_RESET}")
    urls = []
    with open(JSONL_FILE, "r", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            if p.get("available") is True and p.get("link"): urls.append(p["link"])
    random.shuffle(urls)
    sample_urls = urls[:PRODUCTOS_POR_PRUEBA]

    print(f"Muestra de {len(sample_urls)} productos cargada.\n")
    
    start_total = time.time()

    await estrategia_coliseo(sample_urls)
    await estrategia_oraculo(sample_urls)
    await estrategia_casino(sample_urls)

    total_time = time.time() - start_total

    print("\n" + "="*60)
    print(f"{C_BOLD}🌌 RESULTADO FINAL DEL MULTIVERSO 🌌{C_RESET}")
    print("="*60)
    if GLOBAL_BEST["config"]:
        print(f"🥇 Estrategia Ganadora: {C_GREEN}{C_BOLD}{GLOBAL_BEST['strategy']}{C_RESET}")
        print(f"⏱️ Tiempo (100 prods): {C_GREEN}{GLOBAL_BEST['time']:.2f}s{C_RESET}")
        print(f"📊 WR: {C_GREEN}{GLOBAL_BEST['wr']:.1f}%{C_RESET}")
        print(f"⚙️ Configuración:")
        for k, v in GLOBAL_BEST["config"].items():
            print(f"   {C_CYAN}{k}{C_RESET}: {v}")
    else:
        print(f"{C_RED}❌ Ninguna estrategia superó el 90% de WR.{C_RESET}")
    print(f"\n⏱️ Tiempo total del torneo: {format_elapsed(total_time)}")
    print("="*60)

if __name__ == "__main__":
    asyncio.run(main())