import os
import sys

import httpx


def main() -> None:
    token = os.getenv("NOTION_TOKEN")
    parent_id = os.getenv("NOTION_PARENT_PAGE_ID")
    if not token or not parent_id:
        raise SystemExit("Set NOTION_TOKEN and NOTION_PARENT_PAGE_ID")

    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": "2022-06-28",
        "Content-Type": "application/json",
    }
    properties = {
        "Name": {"title": {}},
        "Competitor": {"select": {}},
        "Category": {"select": {}},
        "Impact": {"number": {"format": "number"}},
        "Summary": {"rich_text": {}},
        "Why it matters": {"rich_text": {}},
        "Recommended action": {"rich_text": {}},
        "Price changes": {"rich_text": {}},
        "Source": {"url": {}},
        "Detected": {"date": {}},
        "Change ID": {"rich_text": {}},
    }
    response = httpx.post(
        "https://api.notion.com/v1/databases",
        headers=headers,
        json={
            "parent": {"type": "page_id", "page_id": parent_id},
            "title": [{"type": "text", "text": {"content": "Competitor Radar Changes"}}],
            "properties": properties,
        },
        timeout=30,
    )
    response.raise_for_status()
    database_id = response.json()["id"]
    print(database_id)


if __name__ == "__main__":
    main()
