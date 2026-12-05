"""Run with: python -m lms  (NFR-07: one command starts the system)."""

import os

import uvicorn


def main() -> None:
    uvicorn.run("lms.main:create_app", factory=True,
                host=os.getenv("LMS_HOST", "127.0.0.1"), port=int(os.getenv("LMS_PORT", "8000")))


if __name__ == "__main__":
    main()
