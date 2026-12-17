"""Synthetic B2B SaaS data generator with intentional real-world data quality quirks.

Generates 18 months (2025-01 to 2026-06) of realistic SaaS operational data:
  - accounts.csv        : B2B customer accounts (with whitespace/casing noise & duplicates)
  - subscriptions.csv   : Plan lifecycles with upgrades, downgrades, churn & reactivations
  - invoices.csv        : Monthly billing records (paid, open, refunded, void)
  - product_events.jsonl: Product usage telemetry in JSON Lines format
"""

from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

PLANS = {
    "Starter": 4900,
    "Growth": 14900,
    "Business": 39900,
    "Enterprise": 99900,
}
PLAN_ORDER = ["Starter", "Growth", "Business", "Enterprise"]

INDUSTRIES = ["FinTech", "E-Commerce", "Healthcare", "Logistics", "EdTech", "Media"]
CHANNELS = ["Organic", "Paid Search", "Referral", "Outbound", "Partner"]
REGIONS = ["APAC", "North America", "Europe"]
SEGMENTS = ["SMB", "Mid-Market", "Enterprise"]
EVENT_TYPES = [
    "login",
    "dashboard_created",
    "report_exported",
    "api_call",
    "invite_teammate",
]

COMPANY_PREFIXES = [
    "Nusantara", "Apex", "Veloce", "Lumina", "Kinetix", "Arka", "Sinar",
    "Helios", "Cakra", "Vertex", "Orbit", "Meridian", "Tera", "Quantum",
    "Karya", "Bintang", "Pulse", "Nova", "Atlas", "Stratos",
]
COMPANY_SUFFIXES = [
    "Labs", "Digital", "Systems", "Cloud", "Analytics", "Tech", "Works",
    "Solutions", "Data", "Dynamics", "Group", "Ventures",
]


def _month_starts(start_year: int, start_month: int, count: int) -> list[date]:
    months: list[date] = []
    y, m = start_year, start_month
    for _ in range(count):
        months.append(date(y, m, 1))
        m += 1
        if m > 12:
            m = 1
            y += 1
    return months


def _next_month(d: date) -> date:
    if d.month == 12:
        return date(d.year + 1, 1, 1)
    return date(d.year, d.month + 1, 1)


def _messy_text(value: str, rng: random.Random) -> str:
    """Inject realistic casing and whitespace inconsistencies."""
    roll = rng.random()
    if roll < 0.08:
        return f"  {value.lower()} "
    if roll < 0.14:
        return value.upper()
    return value


def generate_saas_dataset(
    output_dir: str | Path = "data/raw",
    seed: int = 42,
    num_accounts: int = 220,
) -> dict[str, int]:
    """Generate raw SaaS operational files into `output_dir`."""
    rng = random.Random(seed)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    months = _month_starts(2025, 1, 18)  # 2025-01 through 2026-06
    last_month = months[-1]

    accounts_rows: list[dict] = []
    subscriptions_rows: list[dict] = []
    invoices_rows: list[dict] = []
    events_rows: list[dict] = []

    sub_counter = 1
    inv_counter = 1
    evt_counter = 1

    # Weight signups slightly upward over time to simulate healthy SaaS growth
    month_weights = [1.0 + 0.08 * i for i in range(len(months))]

    for acc_idx in range(1, num_accounts + 1):
        account_id = f"ACC-{acc_idx:04d}"
        signup_month = rng.choices(months, weights=month_weights, k=1)[0]
        signup_day = rng.randint(1, 25)
        created_at = signup_month + timedelta(days=signup_day - 1)

        segment = rng.choices(SEGMENTS, weights=[0.55, 0.30, 0.15], k=1)[0]
        company_name = f"{rng.choice(COMPANY_PREFIXES)} {rng.choice(COMPANY_SUFFIXES)} #{acc_idx}"
        industry = rng.choice(INDUSTRIES)
        channel = rng.choice(CHANNELS)
        region = rng.choices(REGIONS, weights=[0.45, 0.35, 0.20], k=1)[0]

        accounts_rows.append(
            {
                "account_id": account_id,
                "company_name": company_name,
                "segment": _messy_text(segment, rng),
                "industry": _messy_text(industry, rng),
                "acquisition_channel": _messy_text(channel, rng),
                "region": region,
                "created_at": created_at.isoformat(),
                "updated_at": (created_at + timedelta(days=rng.randint(0, 15))).isoformat(),
            }
        )

        # Pick initial plan based on segment
        if segment == "SMB":
            plan_idx = rng.choices([0, 1], weights=[0.70, 0.30], k=1)[0]
            base_churn = 0.065
        elif segment == "Mid-Market":
            plan_idx = rng.choices([1, 2], weights=[0.55, 0.45], k=1)[0]
            base_churn = 0.04
        else:
            plan_idx = rng.choices([2, 3], weights=[0.40, 0.60], k=1)[0]
            base_churn = 0.025

        # Walk month by month from signup_month to last_month
        start_pos = months.index(signup_month)
        current_start = signup_month
        is_active = True
        churned_once = False
        sub_id = f"SUB-{sub_counter:05d}"
        sub_counter += 1

        # Track active segments (start_month, end_month_or_None, plan_name, sub_id)
        for pos in range(start_pos, len(months)):
            m = months[pos]
            is_last = pos == len(months) - 1

            if not is_active:
                # 6% chance of reactivation per inactive month
                if not churned_once or rng.random() < 0.06:
                    if rng.random() < 0.06:
                        is_active = True
                        current_start = m
                        sub_id = f"SUB-{sub_counter:05d}"
                        sub_counter += 1
                continue

            # Emit monthly invoice for active month
            plan_name = PLAN_ORDER[plan_idx]
            amount_cents = PLANS[plan_name]
            inv_status = rng.choices(
                ["paid", "open", "refunded", "void"],
                weights=[0.93, 0.03, 0.02, 0.02],
                k=1,
            )[0]
            invoices_rows.append(
                {
                    "invoice_id": f"INV-{inv_counter:06d}",
                    "account_id": account_id,
                    "subscription_id": sub_id,
                    "invoice_date": (m + timedelta(days=rng.randint(0, 4))).isoformat(),
                    "amount_cents": amount_cents,
                    "currency": rng.choice(["USD", "usd", " USD "]),
                    "status": _messy_text(inv_status, rng),
                }
            )
            inv_counter += 1

            # Emit product usage events (higher plan -> more engagement; churning accounts dip)
            will_churn_next = (not is_last) and (rng.random() < base_churn)
            event_count = rng.randint(1, 3) if will_churn_next else rng.randint(3, 8 + plan_idx * 3)
            for _ in range(event_count):
                evt_day = m + timedelta(days=rng.randint(0, 27))
                events_rows.append(
                    {
                        "event_id": f"EVT-{evt_counter:07d}",
                        "account_id": account_id,
                        "event_type": rng.choice(EVENT_TYPES),
                        "event_timestamp": f"{evt_day.isoformat()}T{rng.randint(0,23):02d}:{rng.randint(0,59):02d}:00Z",
                    }
                )
                evt_counter += 1

            if is_last:
                # Close out currently active subscription as open-ended
                subscriptions_rows.append(
                    {
                        "subscription_id": sub_id,
                        "account_id": account_id,
                        "plan_name": _messy_text(plan_name, rng),
                        "mrr_cents": amount_cents,
                        "start_date": current_start.isoformat(),
                        "end_date": None,
                        "status": _messy_text("active", rng),
                    }
                )
                break

            # Transition to next month: churn, upgrade, downgrade, or stay
            if will_churn_next:
                subscriptions_rows.append(
                    {
                        "subscription_id": sub_id,
                        "account_id": account_id,
                        "plan_name": _messy_text(plan_name, rng),
                        "mrr_cents": amount_cents,
                        "start_date": current_start.isoformat(),
                        "end_date": _next_month(m).isoformat(),
                        "status": _messy_text("canceled", rng),
                    }
                )
                is_active = False
                churned_once = True
                continue

            roll = rng.random()
            if roll < 0.055 and plan_idx < len(PLAN_ORDER) - 1:
                # Upgrade (Expansion)
                subscriptions_rows.append(
                    {
                        "subscription_id": sub_id,
                        "account_id": account_id,
                        "plan_name": _messy_text(plan_name, rng),
                        "mrr_cents": amount_cents,
                        "start_date": current_start.isoformat(),
                        "end_date": _next_month(m).isoformat(),
                        "status": _messy_text("upgraded", rng),
                    }
                )
                plan_idx += 1
                current_start = _next_month(m)
                sub_id = f"SUB-{sub_counter:05d}"
                sub_counter += 1
            elif roll < 0.080 and plan_idx > 0:
                # Downgrade (Contraction)
                subscriptions_rows.append(
                    {
                        "subscription_id": sub_id,
                        "account_id": account_id,
                        "plan_name": _messy_text(plan_name, rng),
                        "mrr_cents": amount_cents,
                        "start_date": current_start.isoformat(),
                        "end_date": _next_month(m).isoformat(),
                        "status": _messy_text("downgraded", rng),
                    }
                )
                plan_idx -= 1
                current_start = _next_month(m)
                sub_id = f"SUB-{sub_counter:05d}"
                sub_counter += 1

    # Inject intentional duplicate rows (~2%) to test Bronze/Silver deduplication
    dup_accounts = accounts_rows[:5]
    dup_subs = subscriptions_rows[:6]
    dup_invs = invoices_rows[:10]

    df_accounts = pd.DataFrame(accounts_rows + dup_accounts)
    df_subs = pd.DataFrame(subscriptions_rows + dup_subs)
    df_invs = pd.DataFrame(invoices_rows + dup_invs)

    df_accounts.to_csv(out / "accounts.csv", index=False)
    df_subs.to_csv(out / "subscriptions.csv", index=False)
    df_invs.to_csv(out / "invoices.csv", index=False)

    events_path = out / "product_events.jsonl"
    with events_path.open("w", encoding="utf-8") as f:
        for row in events_rows + events_rows[:15]:
            f.write(json.dumps(row) + "\n")

    return {
        "accounts": len(df_accounts),
        "subscriptions": len(df_subs),
        "invoices": len(df_invs),
        "product_events": len(events_rows) + 15,
    }


if __name__ == "__main__":
    counts = generate_saas_dataset()
    print("Generated raw SaaS dataset:", counts)
