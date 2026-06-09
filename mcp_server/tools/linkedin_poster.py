import os

import requests
from dotenv import load_dotenv

from mcp_server.agents.post_writer_agent import run_post_writer


def get_linkedin_profile_url(access_token: str) -> str:
    headers = {
        "Authorization": f"Bearer {access_token.strip()}",
        "LinkedIn-Version": "202605",
    }

    endpoints = [
        "https://api.linkedin.com/v2/me?projection=(id,vanityName)",
        "https://api.linkedin.com/v2/me",
    ]
    for endpoint in endpoints:
        try:
            response = requests.get(endpoint, headers=headers, timeout=15)
            if response.status_code != 200:
                continue
            payload = response.json()
            vanity_name = (payload.get("vanityName") or "").strip()
            if vanity_name:
                return f"https://www.linkedin.com/in/{vanity_name}/"
        except Exception:
            continue
    return ""


def publish_to_linkedin(
    post_text: str,
    access_token: str,
    urn: str,
    profile_url: str = "",
) -> str:
    if not access_token or not urn:
        return "Error: LinkedIn credentials are missing."

    author_urn = urn.strip()
    if not author_urn.startswith("urn:li:"):
        author_urn = f"urn:li:person:{author_urn}"

    payload = {
        "author": author_urn,
        "commentary": post_text,
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    headers = {
        "Authorization": f"Bearer {access_token.strip()}",
        "LinkedIn-Version": "202605",
        "Content-Type": "application/json",
    }

    response = requests.post(
        "https://api.linkedin.com/rest/posts",
        json=payload,
        headers=headers,
        timeout=30,
    )
    if response.status_code == 201:
        clean_profile_url = profile_url.strip() or get_linkedin_profile_url(access_token)
        if clean_profile_url:
            return f"Post published successfully: {clean_profile_url}"
        return "Post published successfully. LinkedIn did not expose a profile URL for this token."
    return f"Failed to publish: {response.text}"


def post_to_linkedin(prompt: str) -> str:
    try:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        env_path = os.path.abspath(os.path.join(base_dir, "..", "..", ".env"))
        load_dotenv(env_path, override=True)

        access_token = os.getenv("LINKEDIN_ACCESS_TOKEN", "").strip()
        urn = os.getenv("LINKEDIN_URN", "").strip()
        profile_url = os.getenv("LINKEDIN_PROFILE_URL", "").strip()
        if not access_token or not urn:
            return "Error: LinkedIn credentials are missing. Please configure LINKEDIN_ACCESS_TOKEN and LINKEDIN_URN."

        final_post = run_post_writer(prompt)
        return publish_to_linkedin(final_post, access_token, urn, profile_url)
    except Exception as exc:
        return f"Error: {exc}"
