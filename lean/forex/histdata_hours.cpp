// Reduce one official HistData UTC-5 Generic ASCII tick ZIP member streamed
// on stdin. Fixed UTC-5 has no DST ambiguity. Convert to UTC in fxdata.py.
#include <algorithm>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

struct Bar {
    int first = -1;
    int last = -1;
    long ticks = 0;
    double bo{}, bh{}, bl{}, bc{}, ao{}, ah{}, al{}, ac{};
    bool rejected = false;

    void merge(const Bar& other) {
        if (!ticks) {
            *this = other;
            return;
        }
        if (other.first < first) {
            first = other.first;
            bo = other.bo;
            ao = other.ao;
        }
        if (other.last >= last) {
            last = other.last;
            bc = other.bc;
            ac = other.ac;
        }
        ticks += other.ticks;
        bh = std::max(bh, other.bh);
        ah = std::max(ah, other.ah);
        bl = std::min(bl, other.bl);
        al = std::min(al, other.al);
    }
};

int digits(std::string_view s) {
    int n = 0;
    for (char c : s) {
        if (c < '0' || c > '9') throw std::runtime_error("invalid timestamp digit");
        n = n * 10 + (c - '0');
    }
    return n;
}

double price(std::string_view v) {
    // Some March 2004 official CSV fields are space-padded.
    const auto left = v.find_first_not_of(" \t");
    if (left == v.npos) throw std::runtime_error("empty price field");
    v = v.substr(left, v.find_last_not_of(" \t") - left + 1);
    double value{};
    const auto result = std::from_chars(v.data(), v.data() + v.size(), value);
    if (result.ec != std::errc{} || result.ptr != v.data() + v.size())
        throw std::runtime_error("invalid price field");
    return value;
}

int main(int argc, char** argv) {
    if (argc != 3) return 2;
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    const std::string_view expected_month(argv[1]);
    const int days = std::stoi(argv[2]);
    std::vector<Bar> minutes(days * 24 * 60);
    std::string line;
    // Milliseconds-of-month need 64 bits for 31 days. Bar timestamps are
    // milliseconds inside an hour and always fit in int.
    std::int64_t newest = -1, previous_stamp = -1;
    long rows = 0, inversions = 0, stale = 0, invalid = 0, same_stamp = 0, repeated = 0;
    double previous_bid = 0, previous_ask = 0;
    while (std::getline(std::cin, line)) {
        std::string_view s(line);
        if (s.size() < 23 || s.substr(0,6) != expected_month || s[8] != ' ' || s[18] != ',')
            throw std::runtime_error("bad timestamp or wrong archive month");
        const int day = digits(s.substr(6,2)), h = digits(s.substr(9,2));
        const int m = digits(s.substr(11,2)), sec = digits(s.substr(13,2));
        const int milli = digits(s.substr(15,3));
        if (day < 1 || day > days || h > 23 || m > 59 || sec > 59)
            throw std::runtime_error("invalid time of day");
        const int minute = ((day - 1) * 24 + h) * 60 + m;
        const std::int64_t stamp = std::int64_t(minute) * 60000 + sec * 1000 + milli;
        auto& b = minutes[minute];
        const auto sep = s.find(',',19), end = (sep == s.npos ? s.npos : s.find(',',sep+1));
        if (sep == s.npos || end == s.npos) throw std::runtime_error("bad tick fields");
        const double bid = price(s.substr(19,sep-19));
        const double ask = price(s.substr(sep+1,end-sep-1));
        ++rows;
        if (stamp == previous_stamp) {
            ++same_stamp;
            if (bid == previous_bid && ask == previous_ask) ++repeated;
        }
        previous_stamp = stamp;
        previous_bid = bid;
        previous_ask = ask;
        if (stamp < newest) ++inversions;
        if (newest - stamp > 1000) {
            b.rejected = true;
            ++stale;
        }
        newest = std::max(newest,stamp);
        if (!std::isfinite(bid) || !std::isfinite(ask) || bid <= 0 || ask < bid) {
            b.rejected = true;
            ++invalid;
        }
        if (b.rejected) continue;
        const int within_hour = m*60000 + sec*1000 + milli;
        const Bar tick{within_hour,within_hour,1,bid,bid,bid,bid,ask,ask,ask,ask};
        b.merge(tick);
    }
    if (!std::cin.eof() || rows == 0) throw std::runtime_error("empty or unreadable stream");
    long rejected = 0;
    std::cout << std::setprecision(12);
    for (int hour = 0; hour < days * 24; ++hour) {
        Bar bar;
        int rejected_mins = 0, present = 0;
        for (int m = 0; m < 60; ++m) {
            const auto& minute = minutes[60*hour+m];
            if (minute.rejected) { ++rejected_mins; continue; }
            if (minute.ticks) { ++present; bar.merge(minute); }
        }
        rejected += rejected_mins;
        if (!bar.ticks) continue;
        std::cout << hour << ',' << bar.bo << ',' << bar.bh << ',' << bar.bl << ',' << bar.bc
                  << ',' << bar.ao << ',' << bar.ah << ',' << bar.al << ',' << bar.ac
                  << ',' << bar.first << ',' << bar.last << ',' << bar.ticks
                  << ',' << present << ',' << rejected_mins << '\n';
    }
    std::cerr << rows << ' ' << inversions << ' ' << stale << ' ' << invalid << ' '
              << same_stamp << ' ' << repeated << ' ' << rejected << '\n';
}
