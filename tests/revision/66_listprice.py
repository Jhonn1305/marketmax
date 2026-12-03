import sys
sys.path.insert(0, r"D:\Escritorio\MARKETMAX\monitor")
import monitor

print("=== normalizar_lista: casos reales medidos ===")
casos = [
    (5000.0, 413223.0, "Jumbo Limpiador Floral"),
    (1650.0, 136364.0, "Jumbo Agua Cellier 2lt"),
    (13450.0, 1111570.0, "Jumbo Cabernet"),
    (4800.0, 396694.0, "Jumbo Tampones"),
]
for pr, lp, nom in casos:
    r = monitor.normalizar_lista(pr, lp)
    print(f"  {nom:26} price={pr:>8.0f} list={lp:>10.0f} -> corregido={r}  (list/100*1.21={lp/100*1.21:.2f})")

print("\n=== casos que NO se deben tocar ===")
for pr, lp, nom in [(3465.0, 7700.0, "Carrefour Nestle (descuento real)"),
                    (1650.0, None, "sin ListPrice"),
                    (1650.0, 1600.0, "ListPrice menor al precio")]:
    r = monitor.normalizar_lista(pr, lp)
    print(f"  {nom:38} -> {r}")

print("\n=== dato_valido ===")
for d, esperado in [({"price": 1650.0}, True),
                    ({"price": 0}, False),
                    ({"price": None}, False),
                    ({"price": 99_999_999}, False)]:
    r = monitor.dato_valido(d)
    print(f"  {str(d):32} -> {r}  {'OK' if r == esperado else '<-- MAL'}")
