#!/bin/sh
cd "$(dirname "$0")/backend" && python3 server.py --host 0.0.0.0
