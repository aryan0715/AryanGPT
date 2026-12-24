"""Isolated sampler for Aryan's character-level checkpoint."""

import sys
from pathlib import Path

import torch

from backend.mini import MiniGPT

torch.set_num_threads(2)
state = torch.load(Path(sys.argv[1]), map_location="cpu", weights_only=True)
chars = state["chars"]
model = MiniGPT(len(chars), **state["config"])
model.load_state_dict(state["model_state"])
model.eval()
ids = {c: i for i, c in enumerate(chars)}
tokens = torch.tensor(
    [[ids.get(c, ids.get(" ", 0)) for c in sys.stdin.read()[-model.block_size :]]]
)
with torch.inference_mode():
    for _ in range(300):
        tokens = model.generate(tokens, 1)
        print(chars[tokens[0, -1].item()], end="", flush=True)
