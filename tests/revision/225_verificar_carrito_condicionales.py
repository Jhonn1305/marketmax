"""El carrito aplica bien cada formato condicional, con la cantidad justa."""
import asyncio
import sys

sys.stdout.reconfigure(encoding="utf-8")


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        await pg.goto("http://127.0.0.1:3000/", wait_until="domcontentloaded",
                      timeout=60000)
        await pg.wait_for_timeout(4000)

        r = await pg.evaluate("""() => {
            const casos = [
                ['2x1',      [1,2]],
                ['3x2',      [2,3,6]],
                ['4x3',      [3,4,8]],
                ['70% 2da',  [1,2,4]],
                ['80% 2da',  [1,2,3]],
                ['35%Dto',   [1,5]],
                ['-70%',     [1,5]],
            ];
            const out = [];
            for (const [etq, cantidades] of casos) {
                const fila = {etq, resultados: []};
                for (const n of cantidades) {
                    const e = evaluarPromo(etq, n, 1000);
                    fila.resultados.push({n, pct: Math.round(e.descuento*1000)/10});
                }
                out.push(fila);
            }
            return out;
        }""")

        print(f"{'etiqueta':<10} " + "  ".join(f"x{n}".rjust(8) for n in [1,2,3,4,5,6,8]))
        print("-" * 64)
        for f in r:
            fila = {x["n"]: x["pct"] for x in f["resultados"]}
            celdas = "  ".join(
                (f"{fila[n]}%".rjust(8) if n in fila else " " * 8)
                for n in [1, 2, 3, 4, 5, 6, 8])
            print(f"{f['etq']:<10} {celdas}")

        print()
        print("Esperado:")
        print("  2x1     -> 0% con 1, 50% con 2")
        print("  3x2     -> 0% con 2, 33.3% con 3, 33.3% con 6")
        print("  4x3     -> 0% con 3, 25% con 4, 25% con 8")
        print("  70% 2da -> 0% con 1, 35% con 2, 35% con 4")
        print("  35%Dto / -70% -> descuento DIRECTO: el precio ya viene rebajado,")
        print("                   asi que el carrito NO debe aplicar nada (0%)")

        await b.close()


asyncio.run(main())
