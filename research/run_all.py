"""
run_all.py — Orquestrador completo do Research Quantitativo (Wood Capital)

Executa teoria_1..5 sobre o snapshot local em research/data/ e gera
research/research_results.json como fonte única de verdade para research.html.
"""

import json
import os
from datetime import datetime
import teoria_1
import teoria_2
import teoria_3
import teoria_4
import teoria_5
from metrics_utils import BASE_DIR, DATA_DIR


def main():
    meta_path = os.path.join(DATA_DIR, "metadata.json")
    with open(meta_path, "r", encoding="utf-8") as f:
        data_meta = json.load(f)

    r1 = teoria_1.run()
    r2a = teoria_2.run()
    r2b = teoria_3.run()
    r3 = teoria_4.run()
    pesos_is = (
        r3["melhor_icir"]["w3"],
        r3["melhor_icir"]["w6"],
        r3["melhor_icir"]["w12"],
        r3["melhor_icir"]["w24"],
    )
    r4 = teoria_5.run(pesos_exp3_is=pesos_is)

    out = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "data_snapshot": data_meta,
        "exp1_ccf": r1,
        "exp2a_horizons": r2a,
        "exp2b_setores": r2b,
        "exp3_compostos": r3,
        "exp4_walkforward": r4,
    }

    out_path = os.path.join(BASE_DIR, "research_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print(f"\n✓ Todos os experimentos concluídos e salvos em {out_path}")


if __name__ == "__main__":
    main()
