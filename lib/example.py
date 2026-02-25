"""
Minimal end-to-end demo of dummymsg_async.

Registers a handler, sends two messages, then waits long enough for both
async ACKs to arrive (worst-case delay is 20 s, so we wait 25 s).
Run with:  python example.py
"""
import time
import dummymsg_async as dm


def on_response(response: str) -> None:
    """Print each inbound response with a timestamp.
    Acts as the handler registered with handle_response() below."""
    print(f"[{time.strftime('%H:%M:%S')}] ← {response}")


def main() -> None:
    """Wire up the handler, send a couple of test messages, then block until
    all responses have had time to arrive."""
    dm.handle_response(on_response)

    for message in ("hello", "world"):
        dm.send(message)
        print(f"[{time.strftime('%H:%M:%S')}] → sent: {message!r}")

    print("Waiting up to 25 s for async responses…")
    time.sleep(25)
    print("done.")


if __name__ == "__main__":
    main()