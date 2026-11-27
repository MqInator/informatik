import time

from Debug import Debugger, NullDebugger


def benchmark(durchgaenge=10000):
    schleifenzeit = 0.016

    start = time.perf_counter()
    null = NullDebugger()
    for _ in range(durchgaenge):
        null.messe_start("gesamt")
        null.messe_ende("gesamt")
        null.zyklus_ende(0.016)
    null_dauer = time.perf_counter() - start

    start = time.perf_counter()
    debug = Debugger(schleifenzeit, logdatei=False)
    for i in range(durchgaenge):
        debug.messe_start("gesamt")
        time.sleep(0.000001)
        debug.messe_ende("gesamt")
        debug.zyklus_ende(schleifenzeit)
    debug_dauer = time.perf_counter() - start

    print(f"Durchgaenge: {durchgaenge}")
    print(f"NullDebugger gesamt: {null_dauer:.4f} s")
    print(f"Debugger gesamt:     {debug_dauer:.4f} s")
    print(
        f"Messaufwand etwa:    "
        f"{(debug_dauer - null_dauer)*1000/durchgaenge:.4f} ms/Zyklus"
    )


if __name__ == "__main__":
    benchmark()
