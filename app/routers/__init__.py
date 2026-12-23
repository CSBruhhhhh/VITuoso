"""The web layer: each router fetches data, runs a part, and returns the result."""

from app.parts import build_kernel

# One kernel shared by every router. It holds no data, so sharing it is safe.
kernel = build_kernel()
