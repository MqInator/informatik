import socket
import struct
import time

from konfig import VISION_MULTICAST_IP, VISION_PORT


def erstelle_empfaenger():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("", VISION_PORT))
    sock.setsockopt(
        socket.IPPROTO_IP,
        socket.IP_ADD_MEMBERSHIP,
        struct.pack(
            "4s4s",
            socket.inet_aton(VISION_MULTICAST_IP),
            socket.inet_aton("0.0.0.0"),
        ),
    )
    sock.setblocking(False)
    return sock


def statistik_hinzu(statistik, groesse):
    statistik["anzahl"] += 1
    statistik["minimum"] = min(statistik["minimum"], groesse)
    statistik["maximum"] = max(statistik["maximum"], groesse)
    statistik["summe"] += groesse


def main(dauer=10.0):
    sock = erstelle_empfaenger()
    statistiken = {
        "Detection": {
            "anzahl": 0,
            "minimum": None,
            "maximum": 0,
            "summe": 0,
        },
        "Geometrie": {
            "anzahl": 0,
            "minimum": None,
            "maximum": 0,
            "summe": 0,
        },
        "Unbekannt": {
            "anzahl": 0,
            "minimum": None,
            "maximum": 0,
            "summe": 0,
        },
    }

    ende = time.monotonic() + dauer
    print(
        f"Misst SSL-Vision-Pakete fuer {dauer:g} Sekunden "
        f"auf {VISION_MULTICAST_IP}:{VISION_PORT}."
    )
    try:
        while time.monotonic() < ende:
            try:
                data, _ = sock.recvfrom(65536)
            except BlockingIOError:
                time.sleep(0.01)
                continue

            if not data:
                typ = "Unbekannt"
            elif data[0] == 0x0A:
                typ = "Detection"
            elif data[0] == 0x12:
                typ = "Geometrie"
            else:
                typ = "Unbekannt"
            statistik_hinzu(statistiken[typ], len(data))
    finally:
        sock.close()

    print("\n=== Paketroessen ===")
    for typ, statistik in statistiken.items():
        if statistik["anzahl"] == 0:
            print(f"{typ}: keine Pakete")
            continue
        mittel = statistik["summe"] / statistik["anzahl"]
        print(
            f"{typ}: Anzahl={statistik['anzahl']}, "
            f"Min={statistik['minimum']} Bytes, "
            f"Max={statistik['maximum']} Bytes, "
            f"Mittel={mittel:.1f} Bytes"
        )


if __name__ == "__main__":
    main()
