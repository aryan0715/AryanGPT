"""A small GPT-style language model trained entirely from scratch."""

import torch
from torch import nn
from torch.nn import functional as F


class CausalSelfAttention(nn.Module):
    def __init__(self, embed_size, num_heads, block_size):
        super().__init__()
        assert embed_size % num_heads == 0
        self.num_heads = num_heads
        self.head_size = embed_size // num_heads
        self.qkv = nn.Linear(embed_size, 3 * embed_size)
        self.projection = nn.Linear(embed_size, embed_size)
        # Ones below the diagonal: tokens may look backward, not forward.
        self.register_buffer("mask", torch.tril(torch.ones(block_size, block_size)))

    def forward(self, x):
        batch, time, channels = x.shape
        query, key, value = self.qkv(x).chunk(3, dim=-1)

        def into_heads(tensor):
            return tensor.view(batch, time, self.num_heads, self.head_size).transpose(
                1, 2
            )

        query = into_heads(query)
        key = into_heads(key)
        value = into_heads(value)
        scores = query @ key.transpose(-2, -1) / (self.head_size**0.5)
        scores = scores.masked_fill(self.mask[:time, :time] == 0, float("-inf"))
        weights = F.softmax(scores, dim=-1)
        output = weights @ value
        output = output.transpose(1, 2).contiguous().view(batch, time, channels)
        return self.projection(output)


class TransformerBlock(nn.Module):
    def __init__(self, embed_size, num_heads, block_size):
        super().__init__()
        self.norm1 = nn.LayerNorm(embed_size)
        self.attention = CausalSelfAttention(embed_size, num_heads, block_size)
        self.norm2 = nn.LayerNorm(embed_size)
        self.feed_forward = nn.Sequential(
            nn.Linear(embed_size, 4 * embed_size),
            nn.GELU(),
            nn.Linear(4 * embed_size, embed_size),
        )

    def forward(self, x):
        x = x + self.attention(self.norm1(x))
        x = x + self.feed_forward(self.norm2(x))
        return x


class MiniGPT(nn.Module):
    def __init__(self, vocabulary_size, embed_size, num_heads, num_layers, block_size):
        super().__init__()
        self.block_size = block_size
        self.token_embedding = nn.Embedding(vocabulary_size, embed_size)
        self.position_embedding = nn.Embedding(block_size, embed_size)
        self.blocks = nn.Sequential(
            *[
                TransformerBlock(embed_size, num_heads, block_size)
                for _ in range(num_layers)
            ]
        )
        self.norm = nn.LayerNorm(embed_size)
        self.output = nn.Linear(embed_size, vocabulary_size)

    def forward(self, tokens, targets=None):
        _, sequence_length = tokens.shape
        positions = torch.arange(sequence_length, device=tokens.device)
        x = self.token_embedding(tokens) + self.position_embedding(positions)
        x = self.norm(self.blocks(x))
        logits = self.output(x)
        loss = None
        if targets is not None:
            loss = F.cross_entropy(
                logits.reshape(-1, logits.size(-1)), targets.reshape(-1)
            )
        return logits, loss

    @torch.no_grad()
    def generate(self, tokens, count=300):
        self.eval()
        for _ in range(count):
            context = tokens[:, -self.block_size :]
            logits, _ = self(context)
            next_logits = logits[:, -1, :] / 0.8  # Temperature
            probabilities = F.softmax(next_logits, dim=-1)
            next_token = torch.multinomial(probabilities, num_samples=1)
            tokens = torch.cat([tokens, next_token], dim=1)
        return tokens
