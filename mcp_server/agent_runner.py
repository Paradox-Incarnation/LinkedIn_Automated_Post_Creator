from mcp_server.tools.linkedin_poster import post_to_linkedin


def run_agent(prompt: str) -> str:
    return post_to_linkedin(prompt)


