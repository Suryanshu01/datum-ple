"""PLE entry point. Runs one isolated session for every WebSocket."""
import taskbridge
from harness import solve

if __name__ == "__main__":
    taskbridge.run(solve)
