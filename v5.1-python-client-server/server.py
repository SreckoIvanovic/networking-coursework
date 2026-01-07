import socket
import threading
from typing import Dict, Tuple, Optional

HOST = "0.0.0.0"
PORT = 5000

# clients: username
clients: Dict[str, Tuple[socket.socket, any]] = {}
clients_lock = threading.Lock()


def send_line(writer, line: str) -> None:
    writer.write(line + "\n")
    writer.flush()


def broadcast(from_user: str, line: str) -> None:
    # salje svima osim posiljaoca
    with clients_lock:
        targets = [(u, w) for (u, (_, w)) in clients.items() if u != from_user]

    for u, w in targets:
        try:
            send_line(w, line)
        except Exception:
            pass


def remove_client(username: str) -> None:
    with clients_lock:
        entry = clients.pop(username, None)

    if entry is not None:
        conn, writer = entry
        try:
            writer.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass


def handle_client(conn: socket.socket, addr) -> None:
    reader = conn.makefile("r", encoding="utf-8", newline="\n")
    writer = conn.makefile("w", encoding="utf-8", newline="\n")

    username: Optional[str] = None

    try:
        # join handshake
        while True:
            line = reader.readline()
            if not line:
                return  # klijent odustao pre join-a

            line = line.rstrip("\n")
            if not line.startswith("JOIN|"):
                send_line(writer, "SYS|Najpre posalji JOIN|username")
                continue

            proposed = line.split("|", 1)[1].strip()
            if not proposed:
                send_line(writer, "JOIN_TAKEN")
                continue

            with clients_lock:
                if proposed in clients:
                    send_line(writer, "JOIN_TAKEN")
                    continue
                # ime je slobodno
                username = proposed
                clients[username] = (conn, writer)
                send_line(writer, "JOIN_OK")

            # obavesti ostale
            broadcast(username, f"SYS|Uporabnik {username} se je pridruzil klepetu.")
            break
        # glavna petlja za primanje poruka
        while True:
            line = reader.readline()
            if not line:
                break  # disconnect

            line = line.rstrip("\n")
            if line.startswith("MSG|"):
                # broadcast poruke ostalim klijentima
                text = line.split("|", 1)[1]
                broadcast(username, f"FROM|{username}|{text}")
            else:
                send_line(writer, "SYS|Neveljaven ukaz. Uporabi MSG|sporocilo")

    except Exception:
        pass
    finally:
        # ciscenje pri izlazu klijenta
        if username is not None:
            remove_client(username)
            broadcast(username, f"SYS|Uporabnik {username} je zapustil klepet.")
        try:
            reader.close()
        except Exception:
            pass
        try:
            writer.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass


def main() -> None:
    # kreiranje tcp server soketa
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind((HOST, PORT))
    server_sock.listen(50)

    print(f"[SERVER] Poslusam na {HOST}:{PORT}")

    try:
        while True:
            # prihvatanje nove konekcije
            conn, addr = server_sock.accept()
            print(f"[SERVER] Povezava od {addr}")
            # svaki klijent ide u svoju nit
            t = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
            t.start()
    except KeyboardInterrupt:
        print("\n[SERVER] Ugasam...")
    finally:
        try:
            server_sock.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()