// Fixed precision long-only spot account. All output arrays are caller owned.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
extern "C" int simulate(const double *bars, const double *weights, const double *flows,
                        int start, int end, double fee, double minimum, double participation,
                        double *output) {
    constexpr double scale = 1e8;
    const auto lot = static_cast<int64_t>(std::llround(minimum * scale));
    int64_t held = 0;
    double cash = 10000.0, units = 10000.0, last_target = -1.0;
    bool pending = false;
    for (int i = start; i < end; ++i) {
        const double *b = bars + 6*i;
        const double open = b[1], high = b[2], low = b[3], close = b[4];
        const double prev_nav = cash + held/scale * open * (1-fee);
        const double flow = flows[i-start];
        units += flow/(prev_nav/units);
        cash += flow;
        const double target = weights[i];
        const double capacity = i > 0 ? participation * bars[6*(i-1)+5] : 0.;
        int64_t fill = 0;
        bool clipped = false;
        if (target != last_target || flow > 0 || pending) {
            const double qty = held/scale;
            const double imbalance = target*(cash+qty*open) - qty*open;
            const double desired = imbalance/(open*(1+(imbalance<0?-1:1)*target*fee));
            int64_t requested = static_cast<int64_t>(std::floor(std::abs(desired)*scale + 1e-8));
            if (desired<0) requested = target==0 ? held : std::min(requested,held);
            const auto cap = static_cast<int64_t>(std::floor(capacity*scale + 1e-8));
            clipped = requested>=lot && cap<requested;
            auto allowed = std::min(requested,cap);
            if (desired<0 && target==0 && allowed<held && held-allowed<lot)
                allowed = std::max<int64_t>(0,held-lot);
            if (allowed>=lot) fill = desired<0?-allowed:allowed;
            pending = clipped;
        }
        const double quantity = fill/scale;
        const double charge = std::abs(quantity)*open*fee;
        cash -= quantity*open + charge;
        held += fill;
        if (cash < -1e-5 || held<0 || !std::isfinite(cash)) return i+1;
        last_target=target;
        const double q=held/scale;
        const auto index = [&](double p){ return (cash+q*p*(1-fee))/units; };
        double *r=output+12*(i-start);
        r[0]=index(close);
        // Same unit price before and after the contribution at pre-trade open.
        r[1]=(prev_nav+flow)/units;
        r[2]=index(open); r[3]=index(low); r[4]=index(high);
        r[5]=cash; r[6]=q; r[7]=quantity; r[8]=charge; r[9]=clipped;
        r[10]=q*close/(cash+q*close); r[11]=units;
    }
    return 0;
}
