"""Map Slack users to Salesforce SDR user IDs.

Flow:
  1. SDR types /prospects in Slack
  2. We get their Slack user_id
  3. Look up their email via Slack API
  4. Query Salesforce for a User with that email
  5. Cache the mapping so we only do this once per user

When Salesforce isn't configured, falls back to the default
SDR user ID from config (Philip's ID for dev/testing).
"""
import logging
import config
import cache


def get_sf_user_id(slack_client, slack_user_id: str) -> str:
    """Resolve a Slack user to their Salesforce User ID.

    Returns the cached SF user ID, or looks it up by email match.
    Falls back to config.SALESFORCE_SDR_USER_ID if SF isn't configured
    or the user can't be found.
    """
    # Check cache first
    cached = cache.get(cache.user_map_key(slack_user_id))
    if cached:
        return cached

    sf_user_id = config.SALESFORCE_SDR_USER_ID  # default fallback

    try:
        # 1. Get the user's email from Slack
        slack_info = slack_client.users_info(user=slack_user_id)
        email = slack_info["user"]["profile"].get("email", "")

        if not email:
            logging.warning(f"[user_mapping] No email for Slack user {slack_user_id}")
            cache.set(cache.user_map_key(slack_user_id), sf_user_id, cache.TTL_USER_MAPPING)
            return sf_user_id

        # 2. If Salesforce is configured, look up by email
        if config.SALESFORCE_ACCESS_TOKEN and config.SALESFORCE_INSTANCE_URL:
            import requests
            resp = requests.get(
                f"{config.SALESFORCE_INSTANCE_URL}/services/data/v59.0/query",
                headers={
                    "Authorization": f"Bearer {config.SALESFORCE_ACCESS_TOKEN}",
                    "Content-Type": "application/json",
                },
                params={"q": f"SELECT Id FROM User WHERE Email = '{email}' AND IsActive = true LIMIT 1"},
                timeout=10,
            )
            resp.raise_for_status()
            records = resp.json().get("records", [])
            if records:
                sf_user_id = records[0]["Id"]
                logging.info(f"[user_mapping] {email} → SF User {sf_user_id}")
            else:
                logging.warning(f"[user_mapping] No SF User found for {email}")
        else:
            logging.info(f"[user_mapping] SF not configured, using default for {email}")

    except Exception as exc:
        logging.warning(f"[user_mapping] Lookup failed for {slack_user_id}: {exc}")

    cache.set(cache.user_map_key(slack_user_id), sf_user_id, cache.TTL_USER_MAPPING)
    return sf_user_id


def clear_cache():
    """Clear the mapping cache (e.g. if SF users change)."""
    _cache.clear()
