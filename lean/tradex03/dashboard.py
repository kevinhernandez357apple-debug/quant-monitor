"""Build the offline TradeX dashboard from both frozen sets of public aggregates."""
import json
from pathlib import Path

PUBLIC = Path(__file__).resolve().parents[2] / "risultati" / "TRADEX-03"
BOOKS = ("TITAN", "AURUM", "SNIPER", "APEX", "NINJA", "shared1000", "shared5000")
CLOCKS = {
    "legacy4": "4 ore complessive da quando i livelli sono disponibili",
    "e4h4": "4 ore per entrare, 4 ore dal primo ingresso",
    "e4h24": "4 ore per entrare, 24 ore dal primo ingresso",
    "e1h24": "1 ora per entrare, 24 ore dal primo ingresso",
    "e24h24": "24 ore per entrare, 24 ore dal primo ingresso",
    "e4h_open": "4 ore per entrare, senza scadenza dopo l’ingresso",
}
POLICIES = {
    "managed": "gestione dai messaggi collegati",
    "static": "uscita integrale a TP1",
    "no_widen": "gestione che ignora gli allargamenti dello stop",
    "cap500": "gestione con leva massima ipotetica 1:500 su oro e Forex",
    "swap_zero": "gestione con finanziamento azzerato",
}


def scenario_data():
    data = {}
    labels = {}
    for variant, directory in (("corrected", PUBLIC / "parser-corretto"), ("previous", PUBLIC)):
        cases = {}
        for clock, label in CLOCKS.items():
            for policy, detail in POLICIES.items():
                case = clock + "-" + policy
                path = directory / (case + ".json")
                if not path.exists():
                    continue
                labels[case] = label + " · " + detail
                books = json.loads(path.read_text())
                cases[case] = {"source": path.relative_to(PUBLIC).as_posix(), "rows": []}
                for book in BOOKS:
                    record = books[book]
                    stats = record["summary"]
                    rows = cases[case]["rows"]
                    rows.append([book, stats["initial_usd"], stats["final_equity_usd"],
                                 record["tick_risk"]["max_tick_drawdown"], stats["closed"],
                                 stats["profitable"], stats["open_positions"], stats["unrealized_usd"],
                                 stats["profit_factor"]])
        data[variant] = cases
    if any(len(cases) != 15 for cases in data.values()):
        raise ValueError("Occorrono tutti i 15 scenari precedenti e corretti.")
    return {"labels": labels, "data": data}


def main():
    template = Path(__file__).with_name("dashboard-template.html").read_text()
    payload = json.dumps(scenario_data(), allow_nan=False, ensure_ascii=False, separators=(",", ":"))
    (PUBLIC / "dashboard.html").write_text(template.replace("{{payload}}", payload))


if __name__ == "__main__":
    main()
