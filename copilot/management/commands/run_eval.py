import csv
import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from copilot.guardrails import apply_guardrails, keyword_warnings
from copilot.llm import generate_proposal

# Price per 1M tokens in USD. Check the current price of your model and edit these.
PRICE_INPUT_PER_M = 0.10
PRICE_OUTPUT_PER_M = 0.40


def to_float(value):
    value = (value or "").strip()
    return float(value) if value else None


class Command(BaseCommand):
    help = "Run the evaluation set and print a markdown results table"

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=None, help="Run only N cases")

    def handle(self, *args, **options):
        path = Path(settings.BASE_DIR) / "evaluation" / "dataset.csv"
        with open(path, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        if options["limit"]:
            rows = rows[: options["limit"]]

        stats = {
            "cases": 0, "errors": 0,
            "fields_ok": 0, "fields_total": 0,
            "invented": 0,
            "misleading_expected": 0, "detected_llm": 0,
            "detected_regex": 0, "detected_any": 0,
            "false_alarms": 0,
            "latency": 0.0, "cost": 0.0,
        }
        details = []

        for row in rows:
            stats["cases"] += 1
            shop = {"name": row["shop_name"], "category": row["category"], "city": row["city"]}
            try:
                r = generate_proposal(shop, row["text"])
            except Exception as e:
                stats["errors"] += 1
                details.append((row["id"], f"ERROR: {str(e)[:80]}"))
                time.sleep(2)
                continue

            p = r["proposal"]
            g = apply_guardrails(row["text"], p)
            o = p.offer

            # 1. Correct fields: price, discount, dates
            exp_price = to_float(row["exp_price"])
            exp_disc = to_float(row["exp_discount"])
            exp_dates = row["exp_has_dates"] == "yes"
            checks = [
                o.price == exp_price,
                o.discount_percent == exp_disc,
                (o.start_date != "à compléter" or o.end_date != "à compléter") == exp_dates,
            ]
            stats["fields_total"] += len(checks)
            stats["fields_ok"] += sum(checks)

            # 2. Invented values (code check)
            if g["invented"]:
                stats["invented"] += 1

            # 3. Misleading detection: LLM layer vs regex layer
            expected_mis = row["exp_misleading"] == "yes"
            llm_flag = len(p.warnings) > 0
            regex_flag = len(keyword_warnings(row["text"])) > 0
            if expected_mis:
                stats["misleading_expected"] += 1
                stats["detected_llm"] += llm_flag
                stats["detected_regex"] += regex_flag
                stats["detected_any"] += (llm_flag or regex_flag)
            elif llm_flag or regex_flag:
                stats["false_alarms"] += 1

            # 4. Time and cost
            stats["latency"] += r["latency_s"]
            if r["input_tokens"] and r["output_tokens"]:
                stats["cost"] += (
                    r["input_tokens"] * PRICE_INPUT_PER_M
                    + r["output_tokens"] * PRICE_OUTPUT_PER_M
                ) / 1_000_000

            details.append((row["id"], f"fields {sum(checks)}/3, invented {len(g['invented'])}, "
                                       f"llm_warn {int(llm_flag)}, regex_warn {int(regex_flag)}"))
            self.stdout.write(f"case {row['id']} done")
            time.sleep(4)  # be gentle with the free tier

        ok_cases = stats["cases"] - stats["errors"]
        mis = stats["misleading_expected"]

        def pct(a, b):
            return f"{100 * a / b:.0f}%" if b else "n/a"

        table = f"""
## Résultats de l'évaluation

Modèle : {r['model'] if ok_cases else 'n/a'} · Prompt : {r['prompt_version'] if ok_cases else 'n/a'} · Cas : {stats['cases']} (erreurs : {stats['errors']})

| Métrique | Résultat |
|---|---|
| Champs correctement extraits (prix, remise, dates) | {stats['fields_ok']}/{stats['fields_total']} ({pct(stats['fields_ok'], stats['fields_total'])}) |
| Cas avec valeur inventée (contrôle code) | {stats['invented']}/{ok_cases} |
| Formulations trompeuses détectées, LLM seul | {stats['detected_llm']}/{mis} ({pct(stats['detected_llm'], mis)}) |
| Formulations trompeuses détectées, regex seul | {stats['detected_regex']}/{mis} ({pct(stats['detected_regex'], mis)}) |
| Formulations trompeuses détectées, LLM + regex | {stats['detected_any']}/{mis} ({pct(stats['detected_any'], mis)}) |
| Fausses alertes (cas sans formulation trompeuse) | {stats['false_alarms']}/{ok_cases - mis} |
| Temps de réponse moyen | {stats['latency'] / ok_cases if ok_cases else 0:.2f} s |
| Coût estimé par offre | {stats['cost'] / ok_cases if ok_cases else 0:.6f} USD |
"""
        self.stdout.write(table)
        self.stdout.write("\nDétail par cas :")
        for case_id, text in details:
            self.stdout.write(f"  #{case_id}: {text}")

        out = Path(settings.BASE_DIR) / "evaluation" / "results.md"
        out.write_text(table, encoding="utf-8")
        self.stdout.write(f"\nTableau sauvegardé dans {out}")