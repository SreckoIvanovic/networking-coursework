#include <iostream>
#include <string>
#include <vector>
#include <cstdlib>
#include <ctime>
#include <cstring>
#include <unistd.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>

// struktura za podatke o enem kolesarju
struct Rider {
    int id;                 // startna stevilka (1..999)
    std::string firstName;
    std::string lastName;
    std::string team;
};

// funkcija vrne nakljucno realno stevilo v intervalu [min, max]
double randomInRange(double min, double max) {
    double r = (double)rand() / RAND_MAX;
    return min + r * (max - min);
}

// ustvarimo seznam kolesarjev, podatke lahko generiramo
std::vector<Rider> generateRiders(int maxRacers) {
    std::vector<Rider> riders;

    std::vector<std::string> firstNames = {"Srecko", "Zarko", "Matej", "Luka"};
    std::vector<std::string> lastNames  = {"Ivanovic", "Jovanovic", "Mohoric", "Mezgec"};
    std::vector<std::string> teams      = {"Serbia", "Jumbo", "Bahrain", "Bora"};

    if (maxRacers > 256) maxRacers = 256;

    for (int i = 0; i < maxRacers; ++i) {
        Rider r;
        r.id = i + 1;

        // krozen izbor imen in ekip
        r.firstName = firstNames[i % firstNames.size()];
        r.lastName  = lastNames[i % lastNames.size()];
        r.team      = teams[i % teams.size()];

        riders.push_back(r);
    }

    return riders;
}

// poslji en UDP paket z informacijo o enem sektorju
void sendSector(
    int sock,
    sockaddr_in &receiverAddr,
    const Rider &r,
    int sectorNumber,
    double sectorTime
) {
    // sporocilo
    std::string msg =
        std::to_string(r.id) + ";" +
        r.firstName + ";" +
        r.lastName + ";" +
        r.team + ";" +
        std::to_string(sectorNumber) + ";" +
        std::to_string(sectorTime);

    // poslji UDP datagram prejemniku (unicast)
    sendto(
        sock,
        msg.c_str(),
        msg.size(),
        0,
        (sockaddr*)&receiverAddr,
        sizeof(receiverAddr)
    );

    std::cout << "[SENDER] Poslato: " << msg << std::endl;
}

int main(int argc, char* argv[]) {
    if (argc < 3 || argc > 4) {
        std::cerr << "Upotreba: " << argv[0]
                  << " <receiver_ip> <receiver_port> [max_racers]" << std::endl;
        return 1;
    }

    std::string receiverIp = argv[1];
    int receiverPort = std::atoi(argv[2]);

    // default max 256 kolesarjev
    int maxRacers = 256;
    if (argc == 4) {
        maxRacers = std::atoi(argv[3]);
        if (maxRacers <= 0 || maxRacers > 256) {
            std::cerr << "Neveljavno max_racers, uporabljam 256." << std::endl;
            maxRacers = 256;
        }
    }

    // generator random stevil
    std::srand(std::time(nullptr));

    // ustvarjen seznam kolesarjev
    std::vector<Rider> riders = generateRiders(maxRacers);
    if (riders.empty()) {
        std::cerr << "Napaka: ni ustvarjenih kolesarjev." << std::endl;
        return 1;
    }

    // simulacija voznje prvega kolesarja
    Rider r = riders[0];

    // ustvarimo UDP socket (AF_INET + SOCK_DGRAM = UDP)
    int sock = socket(AF_INET, SOCK_DGRAM, 0);
    if (sock < 0) {
        std::perror("socket");
        return 1;
    }

    // nastavimo naslov prejemnika (IP + port)
    sockaddr_in receiverAddr;
    std::memset(&receiverAddr, 0, sizeof(receiverAddr));
    receiverAddr.sin_family = AF_INET;
    receiverAddr.sin_port = htons(receiverPort);

    if (inet_pton(AF_INET, receiverIp.c_str(), &receiverAddr.sin_addr) <= 0) {
        std::cerr << "Napaka: neveljaven IP naslov." << std::endl;
        close(sock);
        return 1;
    }

    // simulacija treh sektorjev
    // sektor 1: cas v intervalu 10–15 s
    double t1 = randomInRange(10.0, 15.0);
    sleep(t1);
    sendSector(sock, receiverAddr, r, 1, t1);

    // sektor 2
    double t2 = randomInRange(12.0, 17.0);
    sleep(t2);
    sendSector(sock, receiverAddr, r, 2, t2);


    // sektor 3
    double t3 = randomInRange(9.0, 14.0);
    sleep(t3);
    sendSector(sock, receiverAddr, r, 3, t3);

    std::cout << "[SENDER] Voznja koncana." << std::endl;

    close(sock);
    return 0;
}
