"""Prospect surfacing — enrichment pipeline and /prospects command logic."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor

import db
import claude_client
import cards
from connectors import get_prospect_source, get_enrichers


def surface_prospects(user_id: str, limit: int = 5, sf_user_id: str = "") -> list[dict]:
    """Run the full enrichment pipeline and return prospect dicts.

    Pipeline:
      1. Salesforce  → territory accounts ranked by intent (primary source)
      2. Outreach    → sequence state enrichment
      3. Glean       → internal intel
      4. ZoomInfo    → fill missing fields
      5. Claude      → generate suggested outreach angle
    """
    # 1. Primary source — Salesforce territory accounts
    source = get_prospect_source()
    raw_prospects = source.get_prospects(limit=limit, sdr_user_id=sf_user_id)

    # 2-4. Enrich in parallel (each enricher is independent)
    enrichers = get_enrichers()
    enriched: list[dict] = []

    for prospect in raw_prospects:
        # Skip if we already surfaced this contact to the user
        if db.prospect_exists(user_id, prospect.get("name", ""), prospect.get("company", "")):
            continue

        with ThreadPoolExecutor(max_workers=len(enrichers)) as pool:
            futures = {pool.submit(e.enrich, dict(prospect)): e.name for e in enrichers}
            for future in futures:
                try:
                    result = future.result(timeout=15)
                    # Merge enriched fields back (don't overwrite non-empty values)
                    for k, v in result.items():
                        if v and not prospect.get(k):
                            prospect[k] = v
                except Exception as exc:
                    print(f"[enrichment] {futures[future]} failed: {exc}")

        # 5. Generate outreach angle with Claude
        try:
            prospect["suggested_angle"] = claude_client.generate_angle(prospect)
        except Exception as exc:
            print(f"[enrichment] angle generation failed: {exc}")
            prospect["suggested_angle"] = ""

        # Build intent_signals summary from enrichment data
        signals = []
        if prospect.get("internal_intel"):
            signals.append(prospect["internal_intel"])
        if prospect.get("opp_stage"):
            signals.append(f"Opp stage: {prospect['opp_stage']}")
        if prospect.get("account_industry"):
            signals.append(f"Industry: {prospect['account_industry']}")
        prospect["intent_signals"] = " | ".join(signals) if signals else ""

        enriched.append(prospect)

    return enriched[:limit]


def persist_and_build_blocks(user_id: str, prospects: list[dict]) -> tuple[list[dict], list[int]]:
    """Insert prospects into DB and return (blocks, prospect_ids) for Slack posting."""
    blocks = cards.prospect_batch_header(len(prospects))
    prospect_ids: list[int] = []

    for p in prospects:
        # Build location string from available geo fields
        loc_parts = [p.get("city", ""), p.get("state", "")]
        location = ", ".join(x for x in loc_parts if x) or p.get("geo", "") or p.get("country", "")

        pid = db.insert_prospect(
            user_id=user_id,
            contact_name=p.get("name", ""),
            title=p.get("title", ""),
            company=p.get("company", ""),
            email=p.get("email", ""),
            linkedin_url=p.get("linkedin_url", ""),
            city=p.get("city", ""),
            state=p.get("state", ""),
            country=p.get("country", ""),
            geo=p.get("geo", ""),
            intent_signals=p.get("intent_signals", ""),
            suggested_angle=p.get("suggested_angle", ""),
            source=p.get("source", ""),
            raw_data=p,
        )
        prospect_ids.append(pid)

        blocks.extend(cards.prospect_card(
            prospect_id=pid,
            contact_name=p.get("name", ""),
            title=p.get("title", ""),
            company=p.get("company", ""),
            intent_signals=p.get("intent_signals", ""),
            suggested_angle=p.get("suggested_angle", ""),
            last_activity=p.get("last_contacted", ""),
            linkedin_url=p.get("linkedin_url", ""),
            location=location,
        ))

    return blocks, prospect_ids


def rebuild_message_blocks(message_ts: str, channel_id: str) -> list[dict]:
    """Rebuild all cards in a message — resolved cards lose buttons, pending keep them."""
    all_prospects = db.get_prospects_by_message(message_ts, channel_id)
    if not all_prospects:
        return []

    blocks = cards.prospect_batch_header(len(all_prospects))
    for p in all_prospects:
        if p["status"] == "pending":
            loc_parts = [p.get("city", ""), p.get("state", "")]
            location = ", ".join(x for x in loc_parts if x) or p.get("geo", "") or p.get("country", "")
            blocks.extend(cards.prospect_card(
                prospect_id=p["id"],
                contact_name=p["contact_name"],
                title=p["title"],
                company=p["company"],
                intent_signals=p["intent_signals"],
                suggested_angle=p["suggested_angle"],
                last_activity="",
                linkedin_url=p.get("linkedin_url", ""),
                location=location,
            ))
        else:
            blocks.extend(cards.resolved_card(
                contact_name=p["contact_name"],
                title=p["title"],
                company=p["company"],
                status=p["status"],
            ))

    return blocks
