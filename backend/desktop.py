"""Run the backend for the desktop app (`frontend/src-tauri/`).

The app starts this as its child and talks to it over HTTP on a port
that only this computer reaches. HTTP rather than the pipe itself,
because chat replies arrive in pieces and a run or an eval can take
minutes while the pages keep asking for other things.

The two sides agree through the child's own input and output:

- The first line written to standard output is `{"port": 12345}`.
  Everything else that would be printed goes to standard error.
- The backend stops when its standard input closes. That also happens
  when the app is killed, so a backend is never left behind.

The app passes the key every request must carry in `API_KEY`.
"""

import json
import os
import socket
import sys
import threading
import time

import uvicorn

#: Seconds an ending backend gets to finish cleanly.
_GRACE = 3


def _stop_when_input_closes(server: uvicorn.Server) -> None:
    """Block until standard input ends, then stop `server`.

    A call to a model can hold a thread for minutes, and Python waits
    for its threads before it exits, so the process is ended by force
    when asking is not enough.

    :param server: The running server.
    """
    while sys.stdin.buffer.read(4096):
        pass
    server.force_exit = True
    server.should_exit = True
    time.sleep(_GRACE)
    os._exit(0)


def main() -> None:
    """Serve the backend on a free port until standard input closes.

    :raises SystemExit: If no `API_KEY` was given. Without one, any
        program on this computer could call the backend.
    """
    if not os.getenv("API_KEY"):
        sys.exit("The desktop backend needs an API_KEY.")

    # Kept for the port line alone: a stray print would break it.
    answers = sys.stdout
    sys.stdout = sys.stderr

    # Imported before the port is announced, so that a backend that
    # cannot start ends without announcing one.
    from main import app
    from routers import phone

    app.include_router(phone.router)

    listener = socket.create_server(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, access_log=False))
    threading.Thread(
        target=_stop_when_input_closes, args=(server,), daemon=True
    ).start()
    print(
        json.dumps({"port": listener.getsockname()[1]}),
        file=answers,
        flush=True,
    )
    server.run(sockets=[listener])


if __name__ == "__main__":
    main()
