import socket
import threading
import sys

SERVER_HOST = "127.0.0.1"
SERVER_PORT = 5000


def send_line(writer, line: str) -> None:
    # salje jednu liniju teksta serveru i odmah je flush-a
    writer.write(line + "\n")
    writer.flush()


def receiver_loop(reader) -> None:
     # radi u posebnoj niti i stalno prima poruke od servera
    try:
        while True:
            line = reader.readline()
            if not line:
                print("\n[CLIENT] Server je prekinil povezavo.")
                break

            line = line.rstrip("\n")
            # poruka od drugog korisnika
            if line.startswith("FROM|"):
                parts = line.split("|", 2)
                if len(parts) == 3:
                    user = parts[1]
                    msg = parts[2]
                    print(f"\n{user}: {msg}")
                else:
                    print("\n" + line)
            elif line.startswith("SYS|"):
                print("\n" + line.split("|", 1)[1])
            else:
                print("\n" + line)
    except Exception:
        pass


def main() -> None:
    # kreiranje tcp soketa
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # povezivanje na server
    sock.connect((SERVER_HOST, SERVER_PORT))

    reader = sock.makefile("r", encoding="utf-8", newline="\n")
    writer = sock.makefile("w", encoding="utf-8", newline="\n")

    #  join handshake
    while True:
        username = input("Vnesi uporabnisko ime: ").strip()
        # slanje join poruke serveru
        send_line(writer, f"JOIN|{username}")

        resp = reader.readline()
        if not resp:
            print("[CLIENT] Server je prekinil povezavo.")
            return

        resp = resp.rstrip("\n")
        if resp == "JOIN_OK":
            print(f"[CLIENT] Prijavljen kot: {username}")
            break
        elif resp == "JOIN_TAKEN":
            print("[CLIENT] To uporabnisko ime je ze zasedeno. Poskusi znova.")
        else:
            print("[CLIENT] Neveljaven odgovor od serverja:", resp)

    # start receiver thread
    t = threading.Thread(target=receiver_loop, args=(reader,), daemon=True)
    t.start()

    print("Pisi sporocila. Izhod: /quit")
    try:
        while True:
            msg = input("> ")
            if msg.strip() == "/quit":
                break
            send_line(writer, f"MSG|{msg}")
    except KeyboardInterrupt:
        pass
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