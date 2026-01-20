import socket
import threading
from dataclasses import dataclass
from typing import Dict, Optional

HOST = "0.0.0.0"
PORT = 5000

MAX_LINE_LEN = 4096  # zastita od predugackih poruka


@dataclass
class ClientInfo:
    conn: socket.socket
    reader: any
    writer: any
    send_lock: threading.Lock


clients: Dict[str, ClientInfo] = {}
clients_lock = threading.Lock()


def safe_send_line(client: ClientInfo, line: str) -> bool:
    
    # thread-safe slanje jedne linije jednom klijentu
    # vraca False ako slanje nije uspelo (klijent mrtav)
    
    if len(line) > MAX_LINE_LEN:
        line = line[:MAX_LINE_LEN]

    try:
        with client.send_lock:
            client.writer.write(line + "\n")
            client.writer.flush()
        return True
    except Exception:
        return False


def broadcast(from_user: Optional[str], line: str) -> None:
    with clients_lock:
        snapshot = [(u, info) for u, info in clients.items()
                    if from_user is None or u != from_user]

    dead_users = []
    for u, info in snapshot:
        ok = safe_send_line(info, line)
        if not ok:
            dead_users.append(u)

    for u in dead_users:
        remove_client(u, notify=False)


def remove_client(username: str, notify: bool = True) -> None:
   # uklanja klijenta iz liste i zatvara resurse
    info = None
    with clients_lock:
        info = clients.pop(username, None)

    if info is None:
        return

    # zatvaranje resursa
    try:
        info.writer.close()
    except Exception:
        pass
    try:
        info.reader.close()
    except Exception:
        pass
    try:
        info.conn.close()
    except Exception:
        pass

    if notify:
        broadcast(None, f"SYS|Uporabnik {username} je zapustil klepet.")


def read_line_limited(reader) -> Optional[str]:
    line = reader.readline()
    if not line:
        return None
    line = line.rstrip("\n")
    if len(line) > MAX_LINE_LEN:
        line = line[:MAX_LINE_LEN]
    return line


def handle_client(conn: socket.socket, addr) -> None:
    try:
        conn.settimeout(60)
    except Exception:
        pass

    reader = conn.makefile("r", encoding="utf-8", newline="\n", errors="replace")
    writer = conn.makefile("w", encoding="utf-8", newline="\n")

    username: Optional[str] = None
    try:
        # join handshake
        while True:
            line = read_line_limited(reader)
            if line is None:
                return

            if not line.startswith("JOIN|"):
                # ocekujemo join prvo
                try:
                    writer.write("SYS|Najpre posalji JOIN|username\n")
                    writer.flush()
                except Exception:
                    return
                continue

            proposed = line.split("|", 1)[1].strip()

            # validacija imena
            if not proposed or "|" in proposed or len(proposed) > 32:
                try:
                    writer.write("JOIN_TAKEN\n")
                    writer.flush()
                except Exception:
                    return
                continue

            with clients_lock:
                if proposed in clients:
                    try:
                        writer.write("JOIN_TAKEN\n")
                        writer.flush()
                    except Exception:
                        return
                    continue

                username = proposed
                clients[username] = ClientInfo(
                    conn=conn,
                    reader=reader,
                    writer=writer,
                    send_lock=threading.Lock()
                )
                try:
                    writer.write("JOIN_OK\n")
                    writer.flush()
                except Exception:
                    clients.pop(username, None)
                    return

            broadcast(username, f"SYS|Uporabnik {username} se je pridruzil klepetu.")
            break

        # message loop
        while True:
            line = read_line_limited(reader)
            if line is None:
                break

            if line == "QUIT":
                break

            if line.startswith("MSG|"):
                text = line.split("|", 1)[1]
                if not text.strip():
                    # ignorisi prazne poruke
                    continue
                broadcast(username, f"FROM|{username}|{text}")
            else:
                # nepoznata komanda
                with clients_lock:
                    me = clients.get(username)
                if me:
                    safe_send_line(me, "SYS|Neveljaven ukaz. Uporabi MSG|sporocilo ali QUIT")

    except socket.timeout:
        # idle timeout kao disconnect
        pass
    except ConnectionResetError:
        pass
    except Exception:
        pass
    finally:
        if username is not None:
            remove_client(username, notify=True)
        else:
            # ako nije nikad usao u clients
            try:
                writer.close()
            except Exception:
                pass
            try:
                reader.close()
            except Exception:
                pass
            try:
                conn.close()
            except Exception:
                pass


def main() -> None:
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind((HOST, PORT))
    server_sock.listen(50)

    print(f"[SERVER] Poslusam na {HOST}:{PORT}")

    try:
        while True:
            try:
                conn, addr = server_sock.accept()
                print(f"[SERVER] Povezava od {addr}")
                t = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
                t.start()
            except KeyboardInterrupt:
                break
            except Exception:
                # accept greska, nastavi dalje
                continue
    finally:
        # ugasi sve klijente
        with clients_lock:
            names = list(clients.keys())
        for n in names:
            remove_client(n, notify=False)

        try:
            server_sock.close()
        except Exception:
            pass
        print("[SERVER] Ugasen.")


if __name__ == "__main__":
    main()