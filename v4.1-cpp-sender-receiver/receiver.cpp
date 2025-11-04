#include <iostream>
#include <string>
#include <vector>
#include <map>
#include <cstdlib>
#include <cstring>
#include <unistd.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>

// struktura za shranjevanje casov enega kolesarja
struct RiderTimes {
    std::string firstName;
    std::string lastName;
    std::string team;
    // -1 pomeni, da cas za ta sektor se ni bil prejet
    double s1 = -1;
    double s2 = -1;
    double s3 = -1;
};

// funkcija za razbitje stringa po dolocenem znaku
std::vector<std::string> split(const std::string &s, char delim) {
    std::vector<std::string> parts;
    std::string current;
    for (char c : s) {
        if (c == delim) {
            parts.push_back(current);
            current.clear();
        } else {
            current.push_back(c);
        }
    }
    parts.push_back(current);
    return parts;
}

// izpis tabele casov za vse kolesarje
void printTable(const std::map<int, RiderTimes> &riders) {
    // pocistimo terminal, da se vedno vidi samo zadnja tabela
    system("clear");

    std::cout << "ID   Ime       Priimek    Ekipa       S1      S2      S3      Skupaj\n";
    std::cout << "----------------------------------------------------------------------------\n";

    for (const auto &p : riders) {
        int id = p.first;
        const RiderTimes &rt = p.second;

        // ce imamo vse tri sektorje, izracunamo skupni cas
        double total = -1;
        if (rt.s1 >= 0 && rt.s2 >= 0 && rt.s3 >= 0) {
            total = rt.s1 + rt.s2 + rt.s3;
        }

        std::cout << id << "   "
                  << rt.firstName << "   "
                  << rt.lastName  << "   "
                  << rt.team      << "   ";

        auto printTime = [](double t) {
            // ce cas se ni znan, izpisemo '-'
            if (t < 0) std::cout << "-       ";
            else       std::cout << t << "   ";
        };

        printTime(rt.s1);
        printTime(rt.s2);
        printTime(rt.s3);

        if (total < 0) std::cout << "-";
        else           std::cout << total;

        std::cout << "\n";
    }
}

int main(int argc, char* argv[]) {
    // program pricakuje:
    if (argc != 2) {
        std::cerr << "Upotreba: " << argv[0] << " <listen_port>" << std::endl;
        return 1;
    }

    int listenPort = std::atoi(argv[1]);

    // ustvarimo UDP socket (AF_INET + SOCK_DGRAM)
    int sock = socket(AF_INET, SOCK_DGRAM, 0);
    if (sock < 0) {
        std::perror("socket");
        return 1;
    }

    // nastavimo lokalni naslov, na katerem bo prejemnik poslusal
    sockaddr_in addr;
    std::memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = INADDR_ANY;  // sprejema na vseh vmesnikih
    addr.sin_port = htons(listenPort);

    // povezemo socket z lokalnim naslovom (bind)
    if (bind(sock, (sockaddr*)&addr, sizeof(addr)) < 0) {
        std::perror("bind");
        close(sock);
        return 1;
    }

    std::cout << "[RECEIVER] Poslusam na portu " << listenPort << " ..." << std::endl;

    // mapa: ID kolesarja -> njegovi casovni podatki
    std::map<int, RiderTimes> riders;

    while (true) {
        char buffer[1024];
        sockaddr_in srcAddr;
        socklen_t addrLen = sizeof(srcAddr);

        // prejmemo en UDP datagram
        ssize_t len = recvfrom(
            sock,
            buffer,
            sizeof(buffer) - 1,
            0,
            (sockaddr*)&srcAddr,
            &addrLen
        );

        if (len <= 0) {
            continue;
        }

        buffer[len] = '\0';
        std::string msg(buffer);

        std::cout << "[RECEIVER] Prejeto: " << msg << std::endl;

        // razbijemo sporocilo po ';' in preverimo format
        auto parts = split(msg, ';');
        if (parts.size() != 6) {
            std::cerr << "Napaka: neveljavno sporocilo." << std::endl;
            continue;
        }

        int racerId       = std::stoi(parts[0]);
        std::string fname = parts[1];
        std::string lname = parts[2];
        std::string team  = parts[3];
        int sectorNumber  = std::stoi(parts[4]);
        double sectorTime = std::stod(parts[5]);

        // pridobimo (ali ustvarimo) zapis za tega kolesarja
        RiderTimes &rt = riders[racerId];
        rt.firstName = fname;
        rt.lastName  = lname;
        rt.team      = team;

        // posodobimo cas za pravi sektor
        if (sectorNumber == 1)      rt.s1 = sectorTime;
        else if (sectorNumber == 2) rt.s2 = sectorTime;
        else if (sectorNumber == 3) rt.s3 = sectorTime;

        // po vsakem sprejetem sporocilu osvezimo tabelo
        printTable(riders);
    }

    close(sock);
    return 0;
}
