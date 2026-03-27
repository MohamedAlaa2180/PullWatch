import httpx


async def fetch_pull_request(
    client: httpx.AsyncClient,
    api_base: str,
    token: str,
    owner: str,
    repo: str,
    number: int,
) -> dict:
    url = f"{api_base}/repos/{owner}/{repo}/pulls/{number}"
    resp = await client.get(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        timeout=30.0,
    )
    resp.raise_for_status()
    return resp.json()


async def create_issue_comment(
    client: httpx.AsyncClient,
    api_base: str,
    token: str,
    owner: str,
    repo: str,
    issue_number: int,
    body: str,
) -> None:
    url = f"{api_base}/repos/{owner}/{repo}/issues/{issue_number}/comments"
    resp = await client.post(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        json={"body": body},
        timeout=30.0,
    )
    resp.raise_for_status()
