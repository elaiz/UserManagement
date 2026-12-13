import os

import uvicorn


def run() -> None:
    uvicorn.run(
        "user_admin_service.api.app:app",
        host="127.0.0.1",
        port=int(os.getenv("API_PORT", "8100")),
    )


if __name__ == "__main__":
    run()
