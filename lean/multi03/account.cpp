// Daily USD long/cash account. Prices and weights are populated on their own
// calendars in Python. The initial mark includes a hypothetical closing fee.
#include <algorithm>
#include <cmath>
#include <limits>
extern "C" int replay(int n, const double* prices, const double* target,
                      const unsigned char* quote, const unsigned char* month,
                      double fee, double flat, double apr, double deposit,
                      double* wealth, double* twr, double* costs) {
    double cash = 10000, units = 0, previous_nav = cash, index = 1;
    double requested_before = -1, total_fees = 0, carry = 0, exposed = 0, turnover = 0;
    int orders = 0;
    bool needs_order = true;
    for (int i = 0; i < n; ++i) {
        double price = prices[i];
        double flow = (i && month[i]) ? deposit : 0;
        cash += flow;
        if (flow) needs_order = true;
        if (apr && units) {
            double charge_units = units * apr / 365.25;
            // Every restarted book begins flat. Use yesterday's mark for custody.
            carry += charge_units * prices[i - 1];
            units -= charge_units;
        }
        double marked = units * price, nav = cash + marked;
        if (quote[i] && (needs_order || target[i] != requested_before)) {
            double weight = target[i];
            if (!(weight >= 0 && weight <= 1)) return -1;
            if (nav > flat) {
                double difference = weight * (nav - flat) - marked;
                double side = difference > 0 ? 1 : -1;
                double amount = std::abs(difference / (1 + side * weight * fee));
                amount = std::min(amount, side > 0 ? std::max(0., cash-flat)/(1+fee) : marked);
                if (amount > std::max(1e-7, flat)) {
                    double commission = flat + fee * amount;
                    cash -= side * amount + commission;
                    if (side < 0 && amount == marked) units = 0;
                    else units += side * amount / price;
                    const double tolerance = std::max(1e-7, 8 * std::numeric_limits<double>::epsilon() * nav);
                    if (cash < -tolerance || units * price < -tolerance) return -2;
                    cash = std::max(0.,cash);
                    units = std::max(0.,units);
                    if (units * price < 1e-9) units = 0;
                    ++orders;
                    total_fees += commission;
                    turnover += amount;
                }
            }
            requested_before = weight;
            needs_order = false;
        }
        marked = units * price;
        wealth[i] = cash + std::max(0., marked * (1-fee) - flat);
        if (!(wealth[i] > 0)) return -3;
        exposed += marked / (cash + marked);
        index *= wealth[i] / (previous_nav + flow);
        twr[i] = index;
        previous_nav = wealth[i];
    }
    costs[0] = orders;
    costs[1] = total_fees;
    costs[2] = carry;
    costs[3] = exposed / n;
    costs[4] = turnover;
    costs[5] = cash + units * prices[n-1] - wealth[n-1];
    return 0;
}
