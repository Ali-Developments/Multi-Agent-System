import argparse
import asyncio
import os
from uuid import uuid4
import httpx


async def main(args):
    async with httpx.AsyncClient(base_url=args.url, timeout=180,
                                 headers={"Authorization": "Bearer " + os.environ["WORKPLACE_TOKEN"]}) as client:
        response = await client.post(f"/agents/{args.role}/chat", json={
            "session_id": args.session, "conversation_id": args.conversation,
            "message": args.message, "request_id": str(uuid4())})
        response.raise_for_status()
        print(response.json())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("role", choices=["client", "pm", "senior", "qa"])
    parser.add_argument("session")
    parser.add_argument("conversation")
    parser.add_argument("message")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    asyncio.run(main(parser.parse_args()))
