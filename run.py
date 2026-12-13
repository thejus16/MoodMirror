"""Start the local MoodMirror app: python run.py [--port 8000]."""
import argparse

import uvicorn

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="MoodMirror local journal")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run("moodmirror.web:app", host="127.0.0.1", port=args.port)
