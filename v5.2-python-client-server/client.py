import socket
import threading
import sys

MAX_LINE_LEN = 4096  # maksimalna duzina jedne poruke


def send_line(writer, line: str) -> bool:
    # salje jednu liniju serveru, skracuje ako je predugacka
    try:
        if len(line) > MAX_LINE_LEN:
            line = line[:MAX_LINE_LEN]
        writer.write(line + "\n")
        writer.flush()
        return True
    except Exception:
        # ako slanje ne uspe
        return False


def receiver_loop(reader, stop_event: threading.Event) -> None:
    # nit za prijem poruka sa servera
    try:
        while not stop_event.is_set():
            line = reader.readline()

            if not line:
                print("\n[CLIENT] Server je prekinil povezavo.")
                stop_event.set()
                break

            line = line.rstrip("\n")

            # poruka od drugog korisnika
            if line.startswith("FROM|"):
                parts = line.split("|", 2)
                if len(parts) == 3:
                    user, msg = parts[1], parts[2]
                    print(f"\n{user}: {msg}")
                else:
                    print("\n" + line)

            # sistemska poruka
            elif line.startswith("SYS|"):
                print("\n" + line.split("|", 1)[1])

            else:
                print("\n" + line)

            # ponovo ispis prompta
            print("> ", end="", flush=True)

    except Exception:
        # u slucaju greske prekida se client
        stop_event.set()


def main() -> None:
    host = input("Server IP (enter za 127.0.0.1): ").strip() or "127.0.0.1"
    port_raw = input("Server port (enter za 5000): ").strip() or "5000"

    try:
        port = int(port_raw)
    except ValueError:
        print("[CLIENT] Neveljaven port.")
        return

    # kreiranje tcp soketa
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # pokusaj povezivanja na server
    try:
        sock.connect((host, port))
    except Exception as e:
        print(f"[CLIENT] Ne morem se povezati na {host}:{port} ({e})")
        return

    # timeout za socket operacije
    try:
        sock.settimeout(60)
    except Exception:
        pass

    reader = sock.makefile("r", encoding="utf-8", newline="\n", errors="replace")
    writer = sock.makefile("w", encoding="utf-8", newline="\n")

    # event za sinhronizovano gasenje niti
    stop_event = threading.Event()

    try:
        # join faza
        while True:
            username = input("Vnesi uporabnisko ime: ").strip()

            if not username:
                print("[CLIENT] Username ne sme biti prazen.")
                continue

            # slanje join poruke
            ok = send_line(writer, f"JOIN|{username}")
            if not ok:
                print("[CLIENT] Ne morem poslati JOIN (server down?).")
                return

            # cekanje odgovora servera
            resp = reader.readline()
            if not resp:
                print("[CLIENT] Server je prekinil povezavo med prijavo.")
                return

            resp = resp.rstrip("\n")

            if resp == "JOIN_OK":
                print(f"[CLIENT] Prijavljen kot: {username}")
                break
            elif resp == "JOIN_TAKEN":
                print("[CLIENT] To uporabnisko ime je ze zasedeno. Poskusi znova.")
            else:
                print("[CLIENT] Neveljaven odgovor od serverja:", resp)

        # pokretanje niti za prijem poruka
        t = threading.Thread(
            target=receiver_loop,
            args=(reader, stop_event),
            daemon=True
        )
        t.start()

        print("Pisi sporocila. Izhod: /quit")
        print("> ", end="", flush=True)

        # glavna petlja za slanje poruka
        while not stop_event.is_set():
            try:
                msg = input()
            except EOFError:
                msg = "/quit"

            if msg.strip() == "/quit":
                send_line(writer, "QUIT")
                stop_event.set()
                break

            if not msg.strip():
                print("> ", end="", flush=True)
                continue

            # slanje poruke serveru
            ok = send_line(writer, f"MSG|{msg}")
            if not ok:
                print("\n[CLIENT] Ne morem poslati sporocila (server down?).")
                stop_event.set()
                break

            print("> ", end="", flush=True)

    except KeyboardInterrupt:
        send_line(writer, "QUIT")
        stop_event.set()
    finally:
        try:
            writer.close()
        except Exception:
            pass
        try:
            reader.close()
        except Exception:
            pass
        try:
            sock.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()