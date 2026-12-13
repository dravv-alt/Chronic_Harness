import argparse
import asyncio
from . import serve_mcp

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--device-fixture", choices=["samsung", "google", "apple"])
    asyncio.run(serve_mcp(parser.parse_args().device_fixture))
