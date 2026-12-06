import asyncio
import json

from app.core.database import SessionFactory
from app.services.digest import send_digest


async def main() -> None:
    async with SessionFactory() as session:
        print(json.dumps(await send_digest(session), sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
